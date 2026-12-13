"""Retrieve one Gaia DR3 RR Lyrae G-band epoch-photometry series from Gaia@AIP."""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import time
from datetime import datetime, timezone
from pathlib import Path

import numpy as np


TAP_URL = "https://gea.esac.esa.int/tap-server/tap"
EPOCH_TABLE = "gaiadr3.epoch_photometry"
REFERENCE_TABLE = "gaiadr3.vari_rrlyrae"
TABLE_DOI = "10.17876/gaia/dr.3/55"
REFERENCE_TABLE_DOI = "10.17876/gaia/dr.3/90"
TABLE_LICENSE = "CC BY-NC 3.0 IGO"
DATA_ACKNOWLEDGEMENT = (
    "This work has made use of data from the European Space Agency (ESA) mission Gaia, "
    "processed by the Gaia Data Processing and Analysis Consortium (DPAC)."
)
PROVIDER_ACKNOWLEDGEMENT = "Data retrieved from the ESA Gaia Archive TAP service."

_G_TRANSIT_ARRAYS = (
    "transit_id",
    "g_transit_time",
    "g_transit_flux",
    "g_transit_flux_error",
    "g_transit_flux_over_error",
    "g_transit_mag",
    "g_transit_n_obs",
    "photometry_flag_noisy_data",
    "photometry_flag_sm_unavailable",
    "photometry_flag_af1_unavailable",
    "photometry_flag_af2_unavailable",
    "photometry_flag_af3_unavailable",
    "photometry_flag_af4_unavailable",
    "photometry_flag_af5_unavailable",
    "photometry_flag_af6_unavailable",
    "photometry_flag_af7_unavailable",
    "photometry_flag_af8_unavailable",
    "photometry_flag_af9_unavailable",
    "photometry_flag_sm_reject",
    "photometry_flag_af1_reject",
    "photometry_flag_af2_reject",
    "photometry_flag_af3_reject",
    "photometry_flag_af4_reject",
    "photometry_flag_af5_reject",
    "photometry_flag_af6_reject",
    "photometry_flag_af7_reject",
    "photometry_flag_af8_reject",
    "photometry_flag_af9_reject",
    "variability_flag_g_reject",
)

_BOOL_FIELDS = {
    name for name in _G_TRANSIT_ARRAYS
    if name.startswith("photometry_flag_") or name == "variability_flag_g_reject"
}
_INT_FIELDS = {"transit_id", "g_transit_n_obs"}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _row_value(row, name, default=None):
    try:
        return row[name]
    except (KeyError, IndexError, TypeError):
        return default


def _array_value(value, *, field_name: str):
    if value is None or np.ma.is_masked(value):
        raise ValueError(f"Gaia TAP result is missing required array {field_name!r}.")
    if field_name in _BOOL_FIELDS:
        dtype = bool
        fill_value = True if field_name in {"photometry_flag_noisy_data", "variability_flag_g_reject"} else False
    elif field_name in _INT_FIELDS:
        dtype, fill_value = np.int64, -1
    else:
        dtype, fill_value = float, np.nan
    try:
        array = np.ma.asarray(value).filled(fill_value)
        return np.asarray(array, dtype=dtype).reshape(-1)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Could not decode Gaia array field {field_name!r}.") from exc


def build_source_query(min_transits: int = 50) -> str:
    """Return a deterministic one-source query for a well-sampled DR3 RR Lyrae."""
    if min_transits < 2:
        raise ValueError("min_transits must be at least 2.")
    selected = [
        "e.source_id",
        "e.solution_id",
        "e.n_transits",
        *[f"e.{name}" for name in _G_TRANSIT_ARRAYS],
        "v.pf",
        "v.pf_error",
        "v.best_classification",
        "v.peak_to_peak_g",
        "v.num_clean_epochs_g",
    ]
    return (
        "SELECT TOP 1 " + ", ".join(selected) + "\n"
        f"FROM {EPOCH_TABLE} AS e\n"
        f"JOIN {REFERENCE_TABLE} AS v ON e.source_id = v.source_id\n"
        f"WHERE e.n_transits >= {int(min_transits)} "
        f"AND v.num_clean_epochs_g >= {int(min_transits)}\n"
        "ORDER BY e.n_transits DESC, e.source_id ASC"
    )


def _write_long_form_csv(row, output_csv: Path) -> dict:
    source_id = str(int(_row_value(row, "source_id")))
    solution_id = str(int(_row_value(row, "solution_id")))
    n_transits = int(_row_value(row, "n_transits"))

    arrays = {
        name: _array_value(_row_value(row, name), field_name=name)
        for name in _G_TRANSIT_ARRAYS
    }
    lengths = {name: len(values) for name, values in arrays.items()}
    if len(set(lengths.values())) != 1:
        raise ValueError(f"Gaia per-transit arrays have inconsistent lengths: {lengths}")
    if lengths["g_transit_time"] != n_transits:
        raise ValueError(
            "Gaia n_transits does not match the G-band transit-time array length: "
            f"{n_transits} versus {lengths['g_transit_time']}."
        )

    fieldnames = [
        "source_id",
        "solution_id",
        "band",
        "transit_id",
        "time",
        "flux",
        "flux_error",
        "flux_over_error",
        "magnitude",
        "n_obs",
        "rejected_by_photometry",
        "rejected_by_variability",
        *[name for name in _G_TRANSIT_ARRAYS if name not in {
            "transit_id", "g_transit_time", "g_transit_flux",
            "g_transit_flux_error", "g_transit_flux_over_error",
            "g_transit_mag", "g_transit_n_obs", "variability_flag_g_reject",
        }],
    ]
    output_csv.parent.mkdir(parents=True, exist_ok=True)
    with output_csv.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        for index in range(n_transits):
            record = {
                "source_id": source_id,
                "solution_id": solution_id,
                "band": "G",
                "transit_id": int(arrays["transit_id"][index]),
                "time": float(arrays["g_transit_time"][index]),
                "flux": float(arrays["g_transit_flux"][index]),
                "flux_error": float(arrays["g_transit_flux_error"][index]),
                "flux_over_error": float(arrays["g_transit_flux_over_error"][index]),
                "magnitude": float(arrays["g_transit_mag"][index]),
                "n_obs": int(arrays["g_transit_n_obs"][index]),
                # The DR3 table has no whole-transit photometry-rejection field.
                # Keep all finite rows and preserve the noisy-data flag separately.
                "rejected_by_photometry": False,
                "rejected_by_variability": bool(arrays["variability_flag_g_reject"][index]),
                "photometry_flag_noisy_data": bool(arrays["photometry_flag_noisy_data"][index]),
            }
            for name in _G_TRANSIT_ARRAYS:
                if name in record or name in {
                    "transit_id", "g_transit_time", "g_transit_flux",
                    "g_transit_flux_error", "g_transit_flux_over_error",
                    "g_transit_mag", "g_transit_n_obs", "variability_flag_g_reject",
                }:
                    continue
                record[name] = bool(arrays[name][index])
            writer.writerow(record)

    period = _row_value(row, "pf")
    period_error = _row_value(row, "pf_error")
    peak_to_peak = _row_value(row, "peak_to_peak_g")
    return {
        "source_id": source_id,
        "solution_id": solution_id,
        "n_transits": n_transits,
        "num_clean_epochs_g": int(_row_value(row, "num_clean_epochs_g")),
        "reference_period_days": float(period) if period is not None else None,
        "reference_period_error_days": float(period_error) if period_error is not None else None,
        "reference_classification": str(_row_value(row, "best_classification", "")),
        "reference_peak_to_peak_g_mag": float(peak_to_peak) if peak_to_peak is not None else None,
        "rows_flagged_noisy_by_photometry": int(np.count_nonzero(arrays["photometry_flag_noisy_data"])),
        "rows_flagged_by_variability_processing": int(np.count_nonzero(arrays["variability_flag_g_reject"])),
        "raw_csv_sha256": _sha256(output_csv),
        "raw_csv_filename": output_csv.name,
    }


def _run_tap_get(query: str, tap_url: str, timeout_seconds: int):
    """Run an ESA Gaia synchronous TAP GET query and parse its VOTable."""
    import requests
    from astropy.table import Table

    endpoint = tap_url.rstrip("/") + "/sync"
    response = requests.get(
        endpoint,
        params={
            "REQUEST": "doQuery",
            "LANG": "ADQL",
            "FORMAT": "votable",
            "MAXREC": 1,
            "QUERY": query,
        },
        timeout=timeout_seconds,
    )
    response.raise_for_status()
    if not response.content.strip():
        raise RuntimeError("ESA Gaia TAP returned an empty VOTable response.")
    try:
        return Table.read(io.BytesIO(response.content), format="votable")
    except Exception as exc:
        preview = response.text[:400].replace("\n", " ")
        raise RuntimeError(
            "ESA Gaia TAP returned a non-VOTable response "
            f"(HTTP {response.status_code}, {response.headers.get('Content-Type')!r}): {preview}"
        ) from exc


def fetch_gaia_epoch_photometry(
    output_dir: str | Path,
    *,
    min_transits: int = 50,
    tap_url: str = TAP_URL,
    tap_service=None,
    tap_timeout_seconds: int = 180,
    max_retries: int = 3,
) -> dict:
    """Query Gaia@AIP TAP and write one RR Lyrae G-band epoch-photometry CSV."""
    query = build_source_query(min_transits)
    if tap_timeout_seconds < 1 or max_retries < 1:
        raise ValueError("TAP timeout and max_retries must be positive.")
    last_error = None
    table = None
    for attempt in range(max_retries):
        try:
            if tap_service is None:
                table = _run_tap_get(query, tap_url, tap_timeout_seconds)
            else:
                result = tap_service.run_sync(
                    query,
                    language="ADQL",
                    maxrec=1,
                    timeout=tap_timeout_seconds,
                )
                table = result.to_table()
            last_error = None
            break
        except Exception as exc:
            last_error = exc
            if attempt + 1 < max_retries:
                time.sleep(2 ** attempt)
    if last_error is not None:
        raise RuntimeError(
            f"ESA Gaia TAP query failed after {max_retries} attempts."
        ) from last_error
    if len(table) != 1:
        raise RuntimeError(
            f"ESA Gaia query expected exactly one RR Lyrae epoch-photometry row; received {len(table)}."
        )
    row = table[0]

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    csv_path = output_dir / "gaia_dr3_rrlyrae_epoch_photometry_G.csv"
    source_metadata = _write_long_form_csv(row, csv_path)

    manifest = {
        "dataset_type": "real_gaia_dr3_epoch_photometry",
        "data_release": "Gaia DR3",
        "data_provider": "ESA Gaia Archive",
        "tap_url": tap_url,
        "source_table": EPOCH_TABLE,
        "reference_table": REFERENCE_TABLE,
        "source_table_doi": TABLE_DOI,
        "reference_table_doi": REFERENCE_TABLE_DOI,
        "source_table_license": TABLE_LICENSE,
        "reference_table_license": TABLE_LICENSE,
        "data_acknowledgement": DATA_ACKNOWLEDGEMENT,
        "provider_acknowledgement": PROVIDER_ACKNOWLEDGEMENT,
        "source_selection_protocol": (
            "Join Gaia DR3 RR Lyrae catalogue to epoch_photometry; select the source with "
            "the largest n_transits among rows with n_transits and num_clean_epochs_g "
            f"both >= {min_transits}; ties resolved by ascending source_id."
        ),
        "source_query_adql": query,
        "source_query_sha256": hashlib.sha256(query.encode("utf-8")).hexdigest(),
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "photometric_band": "G",
        "flux_unit_in_source_product": "electron s-1",
        "time_axis": "Gaia DR3 BJD (TCB) days from 2010-01-01T00:00:00.",
        "quality_flag_mapping": {
            "rejected_by_photometry": "not available as a whole-transit flag in this table; set false so no transit is excluded on that basis",
            "photometry_flag_noisy_data": "retained as a separate G-band noisy-data quality flag; not treated as a rejection",
            "variability_flag_g_reject": "retained in CSV provenance; not used as a photometry exclusion",
            "individual_CCD_flags": "all G-band photometry unavailable/reject flags retained as per-transit columns; not collapsed into a whole-transit rejection",
        },
        "source_metadata": source_metadata,
        "csv_path": csv_path.name,
        "csv_sha256": source_metadata["raw_csv_sha256"],
    }
    manifest_path = output_dir / "gaia_dr3_epoch_photometry_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return {
        "source_id": source_metadata["source_id"],
        "csv_path": str(csv_path),
        "manifest_path": str(manifest_path),
        "manifest": manifest,
    }


def main():
    parser = argparse.ArgumentParser(
        description="Retrieve one Gaia DR3 RR Lyrae G-band epoch-photometry series from Gaia@AIP."
    )
    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--min-transits", type=int, default=50)
    parser.add_argument("--tap-url", default=TAP_URL)
    parser.add_argument("--tap-timeout-seconds", type=int, default=180)
    parser.add_argument("--max-retries", type=int, default=3)
    args = parser.parse_args()
    result = fetch_gaia_epoch_photometry(
        args.output_dir,
        min_transits=args.min_transits,
        tap_url=args.tap_url,
        tap_timeout_seconds=args.tap_timeout_seconds,
        max_retries=args.max_retries,
    )
    print(json.dumps({
        "source_id": result["source_id"],
        "csv_path": result["csv_path"],
        "manifest_path": result["manifest_path"],
        "n_transits": result["manifest"]["source_metadata"]["n_transits"],
        "raw_csv_sha256": result["manifest"]["csv_sha256"],
    }, indent=2))


if __name__ == "__main__":
    main()
