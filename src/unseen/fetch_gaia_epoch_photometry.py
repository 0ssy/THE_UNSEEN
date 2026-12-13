"""Retrieve one Gaia DR3 epoch-photometry DataLink product and flatten it for UERE.

Gaia DR3 epoch photometry is served by the ESA Archive DataLink/Massive Data
service, not the main TAP table interface. The fetcher deliberately preserves
all returned rows, including photometry-rejected rows, so the downstream
evidence adapter can apply and report its declared quality filter.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import os
from http.client import RemoteDisconnected
from pathlib import Path
import time

from requests.exceptions import RequestException
from typing import Any


FETCHER_VERSION = "gaia-dr3-epoch-photometry-fetcher-0.1.0"
_REQUIRED_COLUMNS = {
    "source_id",
    "band",
    "time",
    "flux",
    "flux_error",
    "rejected_by_photometry",
}


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _normalise_source_id(value: Any) -> str:
    if isinstance(value, bytes):
        value = value.decode("utf-8")
    try:
        return str(int(value))
    except (TypeError, ValueError, OverflowError):
        return str(value).strip()


def _select_epoch_table(datalink: dict, source_id: str):
    if not isinstance(datalink, dict) or not datalink:
        raise ValueError("Gaia DataLink returned no products.")
    matches = [
        (name, tables)
        for name, tables in datalink.items()
        if "epoch_photometry" in str(name).casefold()
    ]
    if len(matches) != 1:
        raise ValueError(
            "Expected exactly one EPOCH_PHOTOMETRY DataLink product; "
            f"found {[name for name, _ in matches]}."
        )
    name, tables = matches[0]
    if not isinstance(tables, (list, tuple)) or len(tables) != 1:
        raise ValueError(
            f"Expected one flat table in {name!r}; got "
            f"{len(tables) if isinstance(tables, (list, tuple)) else type(tables).__name__}."
        )
    table = tables[0]
    columns = set(getattr(table, "colnames", []) or [])
    missing = sorted(_REQUIRED_COLUMNS - columns)
    if missing:
        raise ValueError(
            "Gaia EPOCH_PHOTOMETRY table is missing required flattened columns: "
            + ", ".join(missing)
        )
    return name, table


def fetch_gaia_dr3_epoch_photometry(
    source_id: str | int,
    output_dir: str | Path,
    *,
    data_release: str = "Gaia DR3",
) -> dict:
    """Fetch one source's complete DR3 epoch-photometry product and write CSV."""
    source_id = _normalise_source_id(source_id)
    if not source_id.isdigit():
        raise ValueError("source_id must be a positive integer Gaia DR3 source identifier.")
    output_dir = Path(output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)

    try:
        from astroquery.gaia import Gaia
    except ImportError as exc:
        raise RuntimeError(
            "astroquery is required for Gaia DataLink retrieval; install the project dependencies."
        ) from exc

    original_cwd = Path.cwd()
    loaded = None
    attempts_used = 0
    retry_delays_seconds = [15, 30]
    try:
        # Astroquery's dump_to_file mode writes the DataLink ZIP in the current
        # directory. Scope the working-directory change to this synchronous call.
        os.chdir(output_dir)
        for attempt in range(1, len(retry_delays_seconds) + 2):
            attempts_used = attempt
            try:
                loaded = Gaia.load_data(
                    ids=[int(source_id)],
                    data_release=data_release,
                    data_structure="DATAMODEL_STANDARD",
                    retrieval_type="EPOCH_PHOTOMETRY",
                    linking_parameter="SOURCE_ID",
                    valid_data=False,
                    format="csv",
                    dump_to_file=True,
                    overwrite_output_file=True,
                    verbose=False,
                )
                break
            except (RequestException, RemoteDisconnected):
                if attempt > len(retry_delays_seconds):
                    raise
                time.sleep(retry_delays_seconds[attempt - 1])
    finally:
        os.chdir(original_cwd)

    if not isinstance(loaded, tuple) or len(loaded) != 2:
        raise ValueError("Gaia.load_data did not return the expected (tables, archive_path) pair.")
    datalink, archive_path_value = loaded
    archive_path = Path(archive_path_value).resolve()
    if not archive_path.is_file() or archive_path.stat().st_size == 0:
        raise FileNotFoundError("Gaia DataLink ZIP archive was not created or is empty.")

    product_name, table = _select_epoch_table(datalink, source_id)
    frame = table.to_pandas()
    if frame.empty:
        raise ValueError(f"Gaia returned an empty epoch-photometry table for source_id={source_id}.")
    frame["source_id"] = frame["source_id"].map(_normalise_source_id)
    returned_ids = sorted(set(frame["source_id"].astype(str)))
    if returned_ids != [source_id]:
        raise ValueError(
            f"DataLink product source IDs {returned_ids} do not exactly match requested {source_id}."
        )
    frame["band"] = frame["band"].astype(str).str.strip().str.upper()
    unexpected_bands = sorted(set(frame["band"]) - {"G", "BP", "RP"})
    if unexpected_bands:
        raise ValueError(f"Gaia product contains unexpected photometric bands: {unexpected_bands}")

    csv_path = output_dir / f"gaia_dr3_epoch_photometry_{source_id}.csv"
    frame.to_csv(csv_path, index=False, encoding="utf-8")
    metadata_path = output_dir / f"gaia_dr3_epoch_photometry_{source_id}_manifest.json"
    solution_ids = []
    if "solution_id" in frame.columns:
        solution_ids = sorted({str(value) for value in frame["solution_id"].dropna().tolist()})
    metadata = {
        "fetcher_version": FETCHER_VERSION,
        "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
        "data_release": data_release,
        "archive_service": "Gaia ESA Archive DataLink / Massive Data service",
        "main_tap_epoch_table_used": False,
        "retrieval_type": "EPOCH_PHOTOMETRY",
        "retrieval_attempts": attempts_used,
        "retry_delays_seconds": retry_delays_seconds[: max(0, attempts_used - 1)],
        "data_structure": "DATAMODEL_STANDARD",
        "format": "csv",
        "valid_data": False,
        "source_id": source_id,
        "datalink_product_name": str(product_name),
        "raw_archive_filename": archive_path.name,
        "raw_archive_size_bytes": archive_path.stat().st_size,
        "raw_archive_sha256": _sha256(archive_path),
        "flattened_csv_filename": csv_path.name,
        "flattened_csv_size_bytes": csv_path.stat().st_size,
        "flattened_csv_sha256": _sha256(csv_path),
        "row_count": int(len(frame)),
        "band_row_counts": dict(sorted(Counter(frame["band"].tolist()).items())),
        "solution_ids": solution_ids,
        "columns": [str(column) for column in frame.columns],
        "time_axis": "Gaia DR3 BJD in TCB minus 2455197.5 days (reference epoch 2010-01-01T00:00:00)",
        "quality_policy": (
            "All rows returned by DataLink are preserved, including rejected_by_photometry=true; "
            "the downstream UERE adapter filters photometry-rejected rows and records their count."
        ),
        "license": "Gaia DR3 data use is subject to the ESA/Gaia archive data license and acknowledgement requirements; this repository's software license does not relicense archive data.",
    }
    metadata_path.write_text(
        json.dumps(metadata, indent=2, sort_keys=True, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return {
        "metadata": metadata,
        "csv_path": str(csv_path),
        "metadata_path": str(metadata_path),
        "archive_path": str(archive_path),
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Fetch Gaia DR3 per-transit epoch photometry through the ESA DataLink service."
    )
    parser.add_argument("--source-id", required=True, help="Exact Gaia DR3 source_id.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data/raw/gaia_dr3_epoch_photometry"),
    )
    parser.add_argument("--data-release", default="Gaia DR3")
    args = parser.parse_args()
    result = fetch_gaia_dr3_epoch_photometry(
        args.source_id,
        args.output_dir,
        data_release=args.data_release,
    )
    print(json.dumps(result["metadata"], indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
