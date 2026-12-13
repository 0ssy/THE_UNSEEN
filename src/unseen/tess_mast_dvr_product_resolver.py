"""Resolve an exact TESS DV XML filename to a MAST dataURI via product metadata."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any


RESOLVER_VERSION = "tess-mast-dvr-product-resolver-0.1.0"
PRODUCT_FIELDS = (
    "obs_id", "obs_collection", "dataURI", "productFilename", "productType",
    "productGroupDescription", "productSubGroupDescription", "description",
    "size", "dataRights",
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


def resolve_tess_dvr_product(
    tic_id: str, expected_filename: str, *, obs_id: str | None = None
) -> dict:
    """Resolve one exact DV XML filename using the Exo.MAST-linked MAST observation ID."""
    tic = str(tic_id).strip()
    if not tic.isdigit() or len(tic) > 16:
        raise ValueError("tic_id must contain 1 to 16 decimal digits.")
    if not isinstance(expected_filename, str) or not expected_filename.strip():
        raise ValueError("expected_filename must be a non-empty exact filename.")
    if not expected_filename.endswith(("_dvr.xml", "_dvr.xml.gz")):
        raise ValueError("expected_filename must be an exact TESS DV XML filename.")
    if obs_id is not None and (
        not isinstance(obs_id, str)
        or not obs_id.strip()
        or "/" in obs_id
        or "\\\\" in obs_id
    ):
        raise ValueError("obs_id must be a non-empty MAST observation identifier, not a path.")
    from astroquery.mast import Observations

    queries = []
    product_tables = []
    if obs_id:
        observations_by_id = Observations.query_criteria(obs_id=obs_id)
        queries.append({"method": "exact_obs_id", "obs_id": obs_id, "observation_count": int(len(observations_by_id))})
        product_tables.append(Observations.get_product_list(observations_by_id))
    observations_by_target = Observations.query_criteria(
        obs_collection="TESS",
        target_name=[tic],
    )
    queries.append({
        "method": "exact_tic_target",
        "obs_collection": "TESS",
        "target_name": [tic],
        "observation_count": int(len(observations_by_target)),
    })
    product_tables.append(Observations.get_product_list(observations_by_target))

    selections = [
        select_exact_dvr_product(table, expected_filename)
        for table in product_tables
    ]
    resolved = [
        item for item in selections
        if item["status"] == "exact_product_resolved"
    ]
    unique_products = {
        item["product"]["dataURI"]: item["product"]
        for item in resolved
    }
    if len(unique_products) > 1:
        raise ValueError(
            "Exact product filename resolved to multiple distinct MAST dataURIs across query routes."
        )
    if unique_products:
        selection = {
            "status": "exact_product_resolved",
            "expected_filename": expected_filename,
            "matching_product_count": sum(item["matching_product_count"] for item in resolved),
            "product": next(iter(unique_products.values())),
        }
    else:
        selection = {
            "status": "exact_product_not_found",
            "expected_filename": expected_filename,
            "matching_product_count": 0,
            "product": None,
        }
    return {
        "resolver_version": RESOLVER_VERSION,
        "queried_at_utc": datetime.now(timezone.utc).isoformat(),
        "archive": "MAST",
        "queries": queries,
        "exact_product_filename": expected_filename,
        "observation_count": sum(item["observation_count"] for item in queries),
        **selection,
        "interpretation_limits": [
            "The exact filename was selected from live MAST product manifests; no filename or dataURI was guessed.",
            "An observation ID is used only when supplied from the Exo.MAST DV product metadata.",
            "Product availability in the current MAST query does not establish first public availability.",
            "The selected DV XML product is upstream pipeline evidence, not independent astrophysical validation.",
        ],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tic-id", required=True)
    parser.add_argument("--expected-filename", required=True)
    parser.add_argument("--obs-id", help="Exact MAST observation ID from the Exo.MAST dvFileName metadata.")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = resolve_tess_dvr_product(args.tic_id, args.expected_filename, obs_id=args.obs_id)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + chr(10),
        encoding="utf-8",
    )
    print(json.dumps({
        "output": str(args.output),
        "tic_id": args.tic_id,
        "expected_filename": args.expected_filename,
        "obs_id": args.obs_id,
        "status": result["status"],
        "data_uri": result["product"]["dataURI"] if result.get("product") else None,
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
