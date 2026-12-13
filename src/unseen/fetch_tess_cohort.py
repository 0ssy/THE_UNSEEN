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


def select_public_spoc_products(search_table, *, exptime_seconds=120, sector_ids=None):
    """Select public products using explicit author/exposure/sector metadata."""
    table = search_table.copy().reset_index(drop=True)
    if table.empty:
        return table, {
            "search_result_count": 0,
            "selected_public_exposure_sector_count": 0,
            "excluded_non_public_count": 0,
            "excluded_exposure_count": 0,
            "excluded_sector_count": 0,
            "excluded_missing_provenance_count": 0,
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
        public_mask.to_numpy() & exposure_mask & sector_mask & provenance_mask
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
    counts = {
        "search_result_count": int(len(table)),
        "selected_public_exposure_sector_count": int(np.sum(selected_mask)),
        "excluded_non_public_count": int(np.sum(~public_mask.to_numpy())),
        "excluded_exposure_count": int(np.sum(public_mask.to_numpy() & ~exposure_mask)),
        "excluded_sector_count": int(np.sum(
            public_mask.to_numpy() & exposure_mask & ~sector_mask
        )),
        "excluded_missing_provenance_count": int(np.sum(
            public_mask.to_numpy() & exposure_mask & sector_mask & ~provenance_mask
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


def _inspect_flux_semantics(light_curve, fits_path):
    """Verify which FITS flux column Lightkurve exposed as LightCurve.flux."""
    from astropy.io import fits

    fits_path = Path(fits_path) if fits_path is not None else None
    if fits_path is None or not fits_path.is_file():
        return {
            "flux_field": None,
            "flux_semantics_verified": False,
            "flux_field_matches": [],
            "fits_flux_columns": [],
            "fits_header_flux_column": None,
            "flux_column_unit": None,
            "flux_semantics_note": "FITS source file unavailable; Lightkurve flux semantics are unverified.",
        }

    light_curve_flux = np.asarray(light_curve.flux.value, dtype=float)
    light_curve_metadata = getattr(light_curve, "meta", None) or {}
    metadata_flux_column = light_curve_metadata.get("FLUX_COLUMN")
    header_flux_columns = []
    available_columns = []
    matches = []
    units = {}
    differences = {}

    with fits.open(fits_path, memmap=True) as hdul:
        for hdu in hdul:
            header_value = hdu.header.get("FLUX_COLUMN")
            if header_value:
                header_flux_columns.append(str(header_value).strip().upper())
            data = getattr(hdu, "data", None)
            names = getattr(getattr(data, "dtype", None), "names", None)
            if not names:
                continue
            normalized_names = {str(name).upper(): name for name in names}
            for candidate in ("PDCSAP_FLUX", "SAP_FLUX"):
                if candidate not in normalized_names:
                    continue
                original_name = normalized_names[candidate]
                available_columns.append(candidate)
                try:
                    fits_flux = np.asarray(data[original_name], dtype=float)
                except (TypeError, ValueError):
                    continue
                if fits_flux.shape != light_curve_flux.shape:
                    continue
                finite = np.isfinite(fits_flux) & np.isfinite(light_curve_flux)
                same_nan_mask = np.array_equal(np.isnan(fits_flux), np.isnan(light_curve_flux))
                if not np.any(finite) or not same_nan_mask:
                    continue
                absolute_difference = np.abs(fits_flux[finite] - light_curve_flux[finite])
                max_difference = float(np.max(absolute_difference))
                if np.allclose(
                    fits_flux[finite],
                    light_curve_flux[finite],
                    rtol=1e-10,
                    atol=1e-10,
                ):
                    matches.append(candidate)
                    differences[candidate] = max_difference
                    try:
                        units[candidate] = hdu.columns[original_name].unit
                    except (AttributeError, KeyError, TypeError):
                        units[candidate] = None

    unique_header_flux_columns = sorted(set(header_flux_columns))
    header_conflict = len(unique_header_flux_columns) > 1
    header_flux_column = (
        unique_header_flux_columns[0]
        if len(unique_header_flux_columns) == 1
        else None
    )
    metadata_flux_column = (
        str(metadata_flux_column).strip().upper()
        if metadata_flux_column is not None
        else None
    )
    selected_flux_column = None
    selection_source = None
    if header_flux_column in matches and (
        metadata_flux_column is None or metadata_flux_column == header_flux_column
    ):
        selected_flux_column = header_flux_column
        selection_source = "FITS FLUX_COLUMN header and numerical array match"
    elif metadata_flux_column in matches and header_flux_column is None:
        selected_flux_column = metadata_flux_column
        selection_source = "Lightkurve FLUX_COLUMN metadata and numerical array match"
    elif (
        header_flux_column is None
        and not header_conflict
        and metadata_flux_column is None
        and len(matches) == 1
    ):
        selected_flux_column = matches[0]
        selection_source = "unique numerical array match to FITS flux column"

    verified = selected_flux_column is not None
    if verified:
        note = (
            f"Lightkurve LightCurve.flux numerically matches FITS {selected_flux_column}; "
            f"selection source: {selection_source}."
        )
    else:
        note = (
            "Could not uniquely verify Lightkurve LightCurve.flux against SAP_FLUX or "
            "PDCSAP_FLUX in the downloaded FITS product; do not interpret this product "
            "as a calibrated SAP/PDCSAP light curve."
        )
    return {
        "flux_field": selected_flux_column,
        "flux_semantics_verified": verified,
        "flux_field_matches": sorted(set(matches)),
        "fits_flux_columns": sorted(set(available_columns)),
        "fits_header_flux_column": header_flux_column,
        "fits_header_flux_columns": unique_header_flux_columns,
        "fits_header_flux_column_conflict": header_conflict,
        "lightkurve_meta_flux_column": metadata_flux_column,
        "flux_column_unit": units.get(selected_flux_column),
        "flux_field_max_abs_difference": differences.get(selected_flux_column),
        "flux_semantics_note": note,
    }


def _lightcurve_to_frame(light_curve):
    time = np.asarray(light_curve.time.value, dtype=float)
    flux = np.asarray(light_curve.flux.value, dtype=float)
    quality = getattr(light_curve, "quality", None)
    if quality is None:
        raise ValueError("Downloaded SPOC light curve has no quality flags.")
    quality = np.asarray(quality)
    if time.shape != flux.shape or time.shape != quality.shape:
        raise ValueError("Downloaded time, flux and quality arrays have different lengths.")

    flux_error = getattr(light_curve, "flux_err", None)
    if flux_error is not None:
        flux_error = np.asarray(flux_error.value, dtype=float)
        if flux_error.shape != time.shape:
            raise ValueError("Downloaded flux_err array has an unexpected shape.")

    frame = pd.DataFrame({
        "time": time,
        "flux": flux,
        "quality": quality,
    })
    if flux_error is not None:
        frame["flux_err"] = flux_error
    return frame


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
    if not isinstance(author, str) or author.strip().upper() != "SPOC":
        raise ValueError("This cohort preprocessor currently supports TESS SPOC products only.")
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
            search = lk.search_lightcurve(
                target_id,
                mission="TESS",
                author=author,
            )
            search_table = search.table.to_pandas().reset_index(drop=True)
            selected, selection_counts = select_public_spoc_products(
                search_table,
                exptime_seconds=exptime_seconds,
                sector_ids=target_sectors,
            )
            selected = selected.head(int(max_products_per_target)).reset_index(drop=True)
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
            downloaded = selected_search.download_all(
                download_dir=str(fits_dir),
                quality_bitmask="none",
            )
            if downloaded is None:
                raise RuntimeError("MAST download returned no light curves.")
            light_curves = [downloaded] if isinstance(downloaded, LightCurve) else list(downloaded)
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
                frame = _lightcurve_to_frame(light_curve)
                frame.to_csv(csv_path, index=False)
                csv_hash = _sha256(csv_path)

                fits_candidates = list(fits_dir.rglob(Path(product_filename).name))
                fits_path = fits_candidates[0] if fits_candidates else None
                fits_hash = _sha256(fits_path) if fits_path is not None else None
                metadata["fits_sha256"] = fits_hash
                metadata["raw_csv_sha256"] = csv_hash
                metadata.update(_inspect_flux_semantics(light_curve, fits_path))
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
            observation_id = "{}_{}_{}".format(
                target_slug,
                _safe_slug(author),
                "S" + "_".join(sectors) if sectors else "ALL",
            )
            observations.append({
                "observation_id": observation_id,
                "target_id": target_id,
                "mission": "TESS",
                "instrument": author,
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
