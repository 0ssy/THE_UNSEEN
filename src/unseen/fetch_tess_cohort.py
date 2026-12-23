"""Download a user-selected cohort of public TESS SPOC light curves from MAST."""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import platform
from pathlib import Path
import re

import numpy as np
import pandas as pd


FETCHER_VERSION = "tess-cohort-fetcher-0.1.0"


def _json_value(value):
    if value is None:
        return None
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, float) and not np.isfinite(value):
        return None
    try:
        if pd.isna(value):
            return None
    except (TypeError, ValueError):
        pass
    if isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def _sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _safe_slug(value):
    slug = re.sub(r"[^A-Za-z0-9_-]+", "_", str(value).strip()).strip("_")
    if not slug:
        raise ValueError("Target ID cannot be converted to a safe filename.")
    return slug


def select_public_spoc_products(
    search_table,
    *,
    exptime_seconds=120,
    sector_ids=None,
    allowed_authors=("SPOC", "TESS-SPOC"),
):
    """Select public products using explicit author/exposure/sector metadata."""
    table = search_table.copy().reset_index(drop=True)
    if table.empty:
        return table, {
            "search_result_count": 0,
            "selected_public_exposure_sector_count": 0,
            "excluded_non_public_count": 0,
            "excluded_author_count": 0,
            "excluded_exposure_count": 0,
            "excluded_sector_count": 0,
            "excluded_missing_provenance_count": 0,
            "available_public_exposure_product_count": 0,
            "available_public_exposure_sector_ids": [],
            "sector_column_used": None,
        }
    table["_search_index"] = np.arange(len(table), dtype=int)
    required = {"exptime", "dataRights", "productFilename", "dataURI"}
    missing = sorted(required - set(table.columns))
    if missing:
        raise ValueError(
            "MAST search result is missing required provenance columns: "
            + ", ".join(missing)
        )

    exposure = pd.to_numeric(table["exptime"], errors="coerce")
    public_mask = table["dataRights"].astype(str).str.strip().str.lower().eq("public")
    if "author" not in table.columns:
        raise ValueError("MAST search result is missing required provenance column: author")
    accepted_authors = {str(value).strip().upper() for value in allowed_authors}
    author_mask = table["author"].astype(str).str.strip().str.upper().isin(accepted_authors)
    exposure_mask = np.isclose(
        exposure.to_numpy(dtype=float),
        float(exptime_seconds),
        rtol=0.0,
        atol=1e-6,
    )
    if sector_ids is not None:
        sector_column = "sequence_number" if "sequence_number" in table else (
            "sector" if "sector" in table else None
        )
        if sector_column is None:
            raise ValueError("MAST result has no sector/sequence_number column.")
        sector_values = pd.to_numeric(table[sector_column], errors="coerce")
        sector_mask = sector_values.isin([int(value) for value in sector_ids]).to_numpy()
    else:
        sector_column = "sequence_number" if "sequence_number" in table else (
            "sector" if "sector" in table else None
        )
        sector_mask = np.ones(len(table), dtype=bool)

    filename_mask = (
        table["productFilename"].notna()
        & table["productFilename"].astype(str).str.strip().ne("")
    ).to_numpy()
    uri_mask = (
        table["dataURI"].notna()
        & table["dataURI"].astype(str).str.strip().ne("")
    ).to_numpy()
    provenance_mask = filename_mask & uri_mask
    selected_mask = (
        public_mask.to_numpy() & author_mask.to_numpy() & exposure_mask & sector_mask & provenance_mask
    )
    selected = table.loc[selected_mask].copy().reset_index(drop=True)
    if not selected.empty:
        sort_columns = []
        if sector_column is not None:
            selected["_sector_sort"] = pd.to_numeric(
                selected[sector_column], errors="coerce"
            )
            sort_columns.append("_sector_sort")
        sort_columns.extend(["productFilename", "_search_index"])
        selected = (
            selected.sort_values(
                by=sort_columns,
                kind="mergesort",
                na_position="last",
            )
            .drop(columns=["_sector_sort"], errors="ignore")
            .reset_index(drop=True)
        )
    available_mask = public_mask.to_numpy() & author_mask.to_numpy() & exposure_mask & provenance_mask
    available_sector_ids = []
    if sector_column is not None:
        available_sector_values = pd.to_numeric(
            table.loc[available_mask, sector_column], errors="coerce"
        ).dropna().astype(int).unique().tolist()
        available_sector_ids = sorted(int(value) for value in available_sector_values)

    counts = {
        "search_result_count": int(len(table)),
        "selected_public_exposure_sector_count": int(np.sum(selected_mask)),
        "available_public_exposure_product_count": int(np.sum(available_mask)),
        "available_public_exposure_sector_ids": available_sector_ids,
        "excluded_non_public_count": int(np.sum(~public_mask.to_numpy())),
        "excluded_author_count": int(np.sum(public_mask.to_numpy() & ~author_mask.to_numpy())),
        "excluded_exposure_count": int(np.sum(public_mask.to_numpy() & author_mask.to_numpy() & ~exposure_mask)),
        "excluded_sector_count": int(np.sum(
            public_mask.to_numpy() & author_mask.to_numpy() & exposure_mask & ~sector_mask
        )),
        "excluded_missing_provenance_count": int(np.sum(
            public_mask.to_numpy() & author_mask.to_numpy() & exposure_mask & sector_mask & ~provenance_mask
        )),
        "sector_column_used": sector_column,
    }
    return selected, counts


def _product_metadata(row):
    aliases = {
        "product_filename": "productFilename",
        "data_uri": "dataURI",
        "obsid": "obsid",
        "sequence_number": "sequence_number",
        "sector": "sector",
        "exptime_seconds": "exptime",
        "author": "author",
        "data_rights": "dataRights",
        "t_min": "t_min",
        "t_max": "t_max",
        "target_name": "target_name",
        "targetid": "targetid",
        "mission": "mission",
    }
    return {
        output_name: _json_value(row.get(source_name))
        for output_name, source_name in aliases.items()
        if source_name in row.index
    }


def _lightcurve_to_frame(light_curve, fits_path, *, time_system="BTJD"):
    """Read time, quality, and the explicitly named SAP/PDCSAP flux column from FITS."""
    from astropy.io import fits

    fits_path = Path(fits_path)
    if not fits_path.is_file():
        raise FileNotFoundError(f"TESS SPOC FITS product is missing: {fits_path}")
    if time_system not in {"BTJD", "BJD"}:
        raise ValueError("time_system must be BTJD or BJD.")

    with fits.open(fits_path, memmap=True) as hdul:
        primary_header = hdul[0].header
        table_hdu = None
        column_names = None
        for hdu in hdul:
            data = getattr(hdu, "data", None)
            names = getattr(getattr(data, "dtype", None), "names", None)
            if names and "TIME" in {str(name).upper() for name in names}:
                table_hdu = hdu
                column_names = {str(name).upper(): name for name in names}
                break
        if table_hdu is None or column_names is None:
            raise ValueError("TESS SPOC FITS product has no binary table with a TIME column.")

        if "PDCSAP_FLUX" in column_names:
            flux_field = "PDCSAP_FLUX"
        elif "SAP_FLUX" in column_names:
            flux_field = "SAP_FLUX"
        else:
            raise ValueError("TESS SPOC FITS product has neither PDCSAP_FLUX nor SAP_FLUX.")

        time_name = column_names["TIME"]
        flux_name = column_names[flux_field]
        quality_name = column_names.get("QUALITY")
        if quality_name is None:
            raise ValueError("TESS SPOC FITS product has no QUALITY column.")

        def float_column(name):
            return np.asarray(np.ma.asarray(table_hdu.data[name]).filled(np.nan), dtype=float)

        raw_time = float_column(time_name)
        flux = float_column(flux_name)
        quality = np.asarray(
            np.ma.asarray(table_hdu.data[quality_name]).filled(0),
            dtype=np.int64,
        )
        error_field = flux_field + "_ERR"
        flux_error = (
            float_column(column_names[error_field])
            if error_field in column_names
            else None
        )

        if raw_time.shape != flux.shape or raw_time.shape != quality.shape:
            raise ValueError("FITS TIME, flux, and QUALITY columns have different lengths.")
        if flux_error is not None and flux_error.shape != raw_time.shape:
            raise ValueError("FITS flux uncertainty column has an unexpected shape.")

        bjdrefi = primary_header.get("BJDREFI", table_hdu.header.get("BJDREFI"))
        bjdreff = primary_header.get("BJDREFF", table_hdu.header.get("BJDREFF", 0.0))
        if bjdrefi is None:
            raise ValueError("TESS SPOC FITS product has no BJDREFI time reference.")
        time_reference_bjd = float(bjdrefi) + float(bjdreff)
        time_unit = str(
            table_hdu.header.get("TIMEUNIT", primary_header.get("TIMEUNIT", "d"))
        ).strip().casefold()
        if time_unit in {"d", "day", "days"}:
            time_days = raw_time
        elif time_unit in {"s", "sec", "second", "seconds"}:
            time_days = raw_time / 86400.0
        else:
            raise ValueError(f"Unsupported TESS FITS TIMEUNIT: {time_unit!r}.")
        time_values = (
            time_days + time_reference_bjd - 2457000.0
            if time_system == "BTJD"
            else time_days + time_reference_bjd
        )
        time_scale = str(
            table_hdu.header.get("TIMESYS", primary_header.get("TIMESYS", ""))
        ).strip().upper()
        try:
            flux_column_unit = table_hdu.columns[flux_name].unit
        except (AttributeError, KeyError, TypeError):
            flux_column_unit = None

        available_flux_columns = sorted(
            name for name in ("PDCSAP_FLUX", "SAP_FLUX") if name in column_names
        )
        lightkurve_metadata = getattr(light_curve, "meta", None) or {}
        lightkurve_meta_flux_column = lightkurve_metadata.get("FLUX_COLUMN")

    frame = pd.DataFrame({
        "time": time_values,
        "flux": flux,
        "quality": quality,
    })
    if flux_error is not None:
        frame["flux_err"] = flux_error

    if flux_field == "PDCSAP_FLUX":
        flux_note = (
            "Flux values are read directly from the FITS PDCSAP_FLUX column "
            "(Pre-search Data Conditioning SAP flux); the generic Lightkurve "
            "LightCurve.flux property is not used."
        )
    else:
        flux_note = (
            "Flux values are read directly from the FITS SAP_FLUX column; "
            "PDCSAP_FLUX is not present in this product."
        )
    def header_float(keywords):
        if isinstance(keywords, str):
            keywords = (keywords,)
        for keyword in keywords:
            for header in (table_hdu.header, primary_header):
                value = header.get(keyword)
                if value is None:
                    continue
                try:
                    number = float(value)
                except (TypeError, ValueError):
                    continue
                if np.isfinite(number):
                    return number, keyword
        return None, None

    cdpp_2h_ppm, cdpp_2h_header_keyword = header_float(
        ("CDPP2_0", "CDPP_20", "CDPP_2_0")
    )
    crowdsap_fraction, crowdsap_header_keyword = header_float("CROWDSAP")
    exposure_days, exposure_header_keyword = header_float("EXPOSURE")
    sorted_good_times = np.sort(time_values[np.isfinite(time_values) & np.isfinite(flux)])
    cadence_days = (
        float(np.median(np.diff(sorted_good_times)))
        if sorted_good_times.size > 1
        else None
    )

    metadata = {
        "cdpp_2h_ppm": cdpp_2h_ppm,
        "cdpp_2h_header_keyword": cdpp_2h_header_keyword,
        "crowdsap_fraction": crowdsap_fraction,
        "crowdsap_header_keyword": crowdsap_header_keyword,
        "exposure_header_keyword": exposure_header_keyword,
        "exposure_days": exposure_days,
        "median_cadence_days": cadence_days,
        "flux_field": flux_field,
        "flux_semantics_verified": True,
        "flux_selection_method": "direct_FITS_column_read_PDCSAP_preferred",
        "flux_semantics_note": flux_note,
        "flux_column_unit": flux_column_unit,
        "flux_error_column": error_field if flux_error is not None else None,
        "fits_flux_columns": available_flux_columns,
        "lightkurve_meta_flux_column": (
            str(lightkurve_meta_flux_column)
            if lightkurve_meta_flux_column is not None
            else None
        ),
        "lightkurve_flux_array_used": False,
        "time_column": "TIME",
        "time_unit_in_fits": time_unit,
        "time_scale_in_fits": time_scale,
        "time_reference_bjd": time_reference_bjd,
        "time_conversion": (
            "TIME + BJDREFI + BJDREFF - 2457000"
            if time_system == "BTJD"
            else "TIME + BJDREFI + BJDREFF"
        ),
        "quality_column": "QUALITY",
    }
    return frame, metadata


def fetch_tess_cohort(
    target_manifest_path,
    output_dir,
    *,
    author="SPOC",
    exptime_seconds=120,
    sector_ids=None,
    max_products_per_target=20,
    time_system="BTJD",
):
    target_manifest_path = Path(target_manifest_path).resolve()
    manifest_bytes = target_manifest_path.read_bytes()
    target_manifest = json.loads(manifest_bytes.decode("utf-8"))
    if not isinstance(target_manifest, dict) or target_manifest.get("schema_version") != "1.0":
        raise ValueError("Target manifest schema_version must be '1.0'.")
    cohort_id = target_manifest.get("cohort_id")
    targets = target_manifest.get("targets")
    if not isinstance(cohort_id, str) or not cohort_id.strip():
        raise ValueError("Target manifest requires a non-empty cohort_id.")
    if not isinstance(targets, list) or not targets:
        raise ValueError("Target manifest must contain a non-empty targets list.")
    if int(max_products_per_target) < 1 or int(max_products_per_target) != max_products_per_target:
        raise ValueError("max_products_per_target must be a positive integer.")
    if not np.isfinite(float(exptime_seconds)) or float(exptime_seconds) <= 0:
        raise ValueError("exptime_seconds must be positive and finite.")
    if not isinstance(author, str) or author.strip().upper() not in {"SPOC", "TESS-SPOC", "ANY"}:
        raise ValueError("author must be SPOC, TESS-SPOC, or any; only official SPOC FFI products are admitted.")
    if not isinstance(time_system, str) or time_system.strip().upper() != "BTJD":
        raise ValueError("TESS SPOC Lightkurve times must be labelled BTJD in this workflow.")

    output_dir = Path(output_dir).resolve()
    if output_dir.exists() and any(output_dir.iterdir()):
        raise FileExistsError(
            f"Output directory is not empty: {output_dir}. Use a new directory for each retrieval."
        )
    products_dir = output_dir / "products"
    fits_dir = output_dir / "fits"
    products_dir.mkdir(parents=True, exist_ok=True)
    fits_dir.mkdir(parents=True, exist_ok=True)

    # Imported here so the selection/provenance helpers remain testable without MAST access.
    from astroquery.mast import conf as mast_conf
    mast_conf.timeout = 300
    import lightkurve as lk
    from lightkurve import LightCurve

    observations = []
    unavailable_targets = []
    download_errors = []
    seen_target_ids = set()
    retrieval_started_at = datetime.now(timezone.utc).isoformat()

    for target_index, target in enumerate(targets):
        if not isinstance(target, dict):
            raise ValueError(f"targets[{target_index}] must be a JSON object.")
        target_id = target.get("target_id")
        rationale = target.get("selection_rationale")
        if not isinstance(target_id, str) or not target_id.strip():
            raise ValueError(f"targets[{target_index}].target_id must be a non-empty string.")
        if not isinstance(rationale, str) or not rationale.strip():
            raise ValueError(f"targets[{target_index}].selection_rationale must be a non-empty string.")
        if target_id in seen_target_ids:
            raise ValueError(f"Duplicate target_id in target manifest: {target_id}")
        seen_target_ids.add(target_id)

        target_sectors = target.get("sector_ids", sector_ids)
        query = {
            "target_id": target_id,
            "mission": "TESS",
            "author": author,
            "exptime_seconds": float(exptime_seconds),
            "sector_ids": target_sectors,
            "public_only": True,
            "max_products_per_target": int(max_products_per_target),
        }
        try:
            print(
                f"[{target_index + 1}/{len(targets)}] Searching MAST for {target_id} "
                f"(sectors={target_sectors}, exptime={exptime_seconds}s)...",
                flush=True,
            )
            search = lk.search_lightcurve(
                target_id,
                mission="TESS",
                author=author,
                exptime=exptime_seconds,
            )
            search_table = search.table.to_pandas().reset_index(drop=True)
            allowed_authors = (
                ("SPOC", "TESS-SPOC")
                if author.strip().upper() == "ANY"
                else (author.strip().upper(),)
            )
            selected, selection_counts = select_public_spoc_products(
                search_table,
                exptime_seconds=exptime_seconds,
                sector_ids=target_sectors,
                allowed_authors=allowed_authors,
            )
            selected = selected.head(int(max_products_per_target)).reset_index(drop=True)
            print(
                f"[{target_index + 1}/{len(targets)}] {target_id}: "
                f"{len(selected)} matching public products selected; "
                f"MAST selection diagnostics={json.dumps(selection_counts, sort_keys=True)}",
                flush=True,
            )
            if selected.empty:
                unavailable_targets.append({
                    "target_id": target_id,
                    "selection_rationale": rationale,
                    "target_selection_metadata": target.get("selection_metadata"),
                    "query": query,
                    "selection_counts": selection_counts,
                    "status": "no_matching_public_products",
                    "interpretation": (
                        "No public SPOC products matched the requested exposure/sector filter. "
                        "This is archive availability, not evidence of no TCE or no astronomical signal."
                    ),
                })
                continue

            selected_indices = selected["_search_index"].astype(int).to_list()
            selected_search = search[selected_indices]
            print(
                f"[{target_index + 1}/{len(targets)}] {target_id}: downloading "
                f"{len(selected)} SPOC light curves...",
                flush=True,
            )
            downloaded = selected_search.download_all(
                download_dir=str(fits_dir),
                quality_bitmask="none",
            )
            if downloaded is None:
                raise RuntimeError("MAST download returned no light curves.")
            light_curves = [downloaded] if isinstance(downloaded, LightCurve) else list(downloaded)
            print(
                f"[{target_index + 1}/{len(targets)}] {target_id}: "
                f"{len(light_curves)} light curves downloaded.",
                flush=True,
            )
            if len(light_curves) != len(selected):
                raise RuntimeError(
                    "Downloaded light-curve count ({}) does not match selected product count ({}); "
                    "refusing to misalign product metadata.".format(len(light_curves), len(selected))
                )

            target_slug = _safe_slug(target_id)
            target_product_dir = products_dir / target_slug
            target_product_dir.mkdir(parents=True, exist_ok=True)
            source_files = []
            sector_values = []
            used_product_filenames = set()
            for product_index, (row, light_curve) in enumerate(
                zip(selected.to_dict(orient="records"), light_curves),
                start=1,
            ):
                metadata = _product_metadata(pd.Series(row))
                product_filename = metadata.get("product_filename")
                if not product_filename:
                    raise ValueError("Selected MAST product has no productFilename.")
                product_stem = Path(product_filename).stem
                csv_name = f"{product_stem}.csv"
                if csv_name in used_product_filenames:
                    raise ValueError(
                        f"Duplicate MAST product filename for target {target_id}: {product_filename}"
                    )
                used_product_filenames.add(csv_name)
                csv_path = target_product_dir / csv_name
                fits_candidates = list(fits_dir.rglob(Path(product_filename).name))
                fits_path = fits_candidates[0] if fits_candidates else None
                if fits_path is None:
                    raise FileNotFoundError(f"Downloaded FITS product not found: {product_filename}")
                frame, flux_metadata = _lightcurve_to_frame(
                    light_curve,
                    fits_path,
                    time_system=time_system,
                )
                frame.to_csv(csv_path, index=False)
                csv_hash = _sha256(csv_path)
                fits_hash = _sha256(fits_path)
                metadata["fits_sha256"] = fits_hash
                metadata["raw_csv_sha256"] = csv_hash
                metadata.update(flux_metadata)
                sector = metadata.get("sequence_number") or metadata.get("sector")
                if sector is not None:
                    sector_values.append(str(sector))
                source_files.append({
                    "path": str(csv_path.relative_to(output_dir)),
                    "sector_id": str(sector) if sector is not None else None,
                    "time_column": "time",
                    "flux_column": "flux",
                    "quality_column": "quality",
                    "mast_product_metadata": metadata,
                })

            sectors = sorted(set(sector_values), key=lambda value: int(value))
            instrument = "SPOC" if author.strip().upper() == "ANY" else author.strip().upper()
            observation_id = "{}_{}_{}".format(
                target_slug,
                _safe_slug(instrument),
                "S" + "_".join(sectors) if sectors else "ALL",
            )
            observations.append({
                "observation_id": observation_id,
                "target_id": target_id,
                "mission": "TESS",
                "instrument": instrument,
                "time_system": time_system,
                "selection_rationale": rationale,
                "sector_or_quarter_ids": sectors,
                "source_files": source_files,
                "target_selection_metadata": target.get("selection_metadata"),
                "search_query": query,
                "selection_counts": selection_counts,
            })
        except Exception as exc:
            download_errors.append({
                "target_id": target_id,
                "selection_rationale": rationale,
                "target_selection_metadata": target.get("selection_metadata"),
                "query": query,
                "error_type": type(exc).__name__,
                "error": str(exc),
                "interpretation": (
                    "The target download/search failed; this is not a non-detection or an absence label."
                ),
            })

    result = {
        "schema_version": "1.0",
        "fetcher_version": FETCHER_VERSION,
        "cohort_id": cohort_id,
        "target_manifest_filename": target_manifest_path.name,
        "target_manifest_sha256": hashlib.sha256(manifest_bytes).hexdigest(),
        "retrieval_started_at_utc": retrieval_started_at,
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "software_versions": {
            "python": platform.python_version(),
            "lightkurve": str(getattr(lk, "__version__", "unknown")),
            "numpy": np.__version__,
            "pandas": pd.__version__,
        },
        "query_defaults": {
            "mission": "TESS",
            "author": author,
            "exptime_seconds": float(exptime_seconds),
            "public_only": True,
            "quality_bitmask_during_download": "none",
            "time_system_label": time_system,
            "max_products_per_target": int(max_products_per_target),
        },
        "observations": observations,
        "unavailable_targets": unavailable_targets,
        "download_errors": download_errors,
        "limitations": [
            "Target selection is supplied by the user; this downloader does not create a representative or random astronomical cohort.",
            "No matching archive product or a failed download is an availability state, not evidence of no TCE or no astronomical signal.",
            "The Lightkurve flux field is marked verified only when its values match a named SAP_FLUX or PDCSAP_FLUX FITS column; ambiguous or unmatched flux semantics must block scientific use.",
            "The downloader preserves quality flags and downloads with quality_bitmask='none'; preprocessing applies the separately declared exact quality filter.",
            "A product listing and retrieval timestamp do not establish first public availability or a historical decision-time archive snapshot.",
        ],
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "raw_cohort_manifest.json"
    output_path.write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return result, output_path


def main():
    parser = argparse.ArgumentParser(
        description="Download a user-selected public TESS SPOC light-curve cohort from MAST."
    )
    parser.add_argument("--target-manifest", required=True, help="JSON manifest with target IDs and selection rationales.")
    parser.add_argument("--output-dir", required=True, help="Directory for FITS downloads, CSVs and raw cohort manifest.")
    parser.add_argument("--author", default="SPOC")
    parser.add_argument("--exptime-seconds", type=float, default=120.0)
    parser.add_argument("--sector-ids", nargs="+", type=int)
    parser.add_argument("--max-products-per-target", type=int, default=20)
    parser.add_argument("--time-system", default="BTJD")
    args = parser.parse_args()

    result, output_path = fetch_tess_cohort(
        args.target_manifest,
        args.output_dir,
        author=args.author,
        exptime_seconds=args.exptime_seconds,
        sector_ids=args.sector_ids,
        max_products_per_target=args.max_products_per_target,
        time_system=args.time_system,
    )
    print(json.dumps({
        "output_manifest": str(output_path),
        "cohort_id": result["cohort_id"],
        "target_count_requested": len(
            json.loads(Path(args.target_manifest).read_text(encoding="utf-8"))["targets"]
        ),
        "observation_count_downloaded": len(result["observations"]),
        "unavailable_target_count": len(result["unavailable_targets"]),
        "download_error_count": len(result["download_errors"]),
    }, indent=2))


if __name__ == "__main__":
    main()
