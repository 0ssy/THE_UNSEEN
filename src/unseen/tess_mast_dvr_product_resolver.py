"""Resolve an exact TESS DV XML filename to a MAST dataURI via product metadata."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any


RESOLVER_VERSION = "tess-mast-dvr-product-resolver-0.1.0"
PRODUCT_FIELDS = (
    "obs_id",
    "obs_collection",
    "dataURI",
    "productFilename",
    "productType",
    "productGroupDescription",
    "productSubGroupDescription",
    "description",
    "size",
    "dataRights",
)


def _value(value: Any) -> Any:
    if value is None:
        return None
    if hasattr(value, "mask") and getattr(value, "mask", False):
        return None
    if hasattr(value, "item"):
        try:
            value = value.item()
        except (ValueError, TypeError):
            pass
    if isinstance(value, bytes):
        return value.decode("utf-8", errors="replace")
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def select_exact_dvr_product(products, expected_filename: str) -> dict:
    """Select by exact productFilename and require one unique MAST dataURI."""
    if not isinstance(expected_filename, str) or not expected_filename.strip():
        raise ValueError("expected_filename must be a non-empty exact filename.")
    columns = set(getattr(products, "colnames", []) or [])
    matches = []
    for row in products:
        filename = _value(row["productFilename"]) if "productFilename" in columns else None
        if filename != expected_filename:
            continue
        record = {
            field: _value(row[field]) if field in columns else None
            for field in PRODUCT_FIELDS
        }
        matches.append(record)
    if not matches:
        return {
            "status": "exact_product_not_found",
            "expected_filename": expected_filename,
            "matching_product_count": 0,
            "product": None,
        }

    unique = {}
    for item in matches:
        data_uri = item.get("dataURI")
        if not isinstance(data_uri, str) or not data_uri.startswith("mast:TESS/product/"):
            raise ValueError(
                "Exact filename match did not provide a valid mast:TESS/product dataURI."
            )
        if data_uri.rsplit("/", 1)[-1] != expected_filename:
            raise ValueError("MAST dataURI filename does not match the requested exact filename.")
        unique[data_uri] = item
    if len(unique) != 1:
        raise ValueError(
            f"Exact product filename resolves to {len(unique)} distinct MAST dataURIs; refusing to choose."
        )
    return {
        "status": "exact_product_resolved",
        "expected_filename": expected_filename,
        "matching_product_count": len(matches),
        "product": next(iter(unique.values())),
    }


def resolve_tess_dvr_product(tic_id: str, expected_filename: str) -> dict:
    """Query MAST by exact TIC target, then resolve one exact DV XML product filename."""
    tic = str(tic_id).strip()
    if not tic.isdigit() or len(tic) > 16:
        raise ValueError("tic_id must contain 1 to 16 decimal digits.")
    if not isinstance(expected_filename, str) or not expected_filename.strip():
        raise ValueError("expected_filename must be a non-empty exact filename.")
    if not expected_filename.endswith(("_dvr.xml", "_dvr.xml.gz")):
        raise ValueError("expected_filename must be an exact TESS DV XML filename.")
    from astroquery.mast import Observations

    observations = Observations.query_criteria(
        obs_collection="TESS",
        target_name=[tic],
    )
    products = Observations.get_product_list(observations)
    selection = select_exact_dvr_product(products, expected_filename)
    return {
        "resolver_version": RESOLVER_VERSION,
        "queried_at_utc": datetime.now(timezone.utc).isoformat(),
        "archive": "MAST",
        "query": {
            "obs_collection": "TESS",
            "target_name": [tic],
            "exact_product_filename": expected_filename,
        },
        "observation_count": int(len(observations)),
        **selection,
        "interpretation_limits": [
            "The exact filename was selected from a live MAST product manifest; no filename or dataURI was guessed.",
            "Product availability in the current MAST query does not establish first public availability.",
            "The selected DV XML product is upstream pipeline evidence, not independent astrophysical validation.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tic-id", required=True)
    parser.add_argument("--expected-filename", required=True)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = resolve_tess_dvr_product(args.tic_id, args.expected_filename)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + chr(10),
        encoding="utf-8",
    )
    print(json.dumps({
        "output": str(args.output),
        "tic_id": args.tic_id,
        "expected_filename": args.expected_filename,
        "status": result["status"],
        "data_uri": (
            result["product"]["dataURI"] if result.get("product") else None
        ),
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
