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



def classify_dv_resfile(filename: str | None) -> str:
    """Classify the product type named by Exo.MAST's RESFILE field.

    RESFILE is not guaranteed to name a DVR XML file; some responses point to
    DVT FITS products. Comparing those filenames directly with a DVR XML
    product manifest is a product-type mismatch, not a failed XML resolution.
    """
    if not isinstance(filename, str) or not filename.strip():
        return "missing"
    normalized = filename.strip().lower()
    if normalized.endswith(("_dvt.fits", "_dvt.fits.gz")):
        return "dvt_fits"
    if normalized.endswith(("_dvr.xml", "_dvr.xml.gz")):
        return "dvr_xml"
    return "unknown"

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


def select_dvr_product_for_obs_id(
    products, obs_id: str, preferred_filename: str | None = None
) -> dict:
    """Select a DVR XML product whose exact filename is tied to one DVT observation ID."""
    if not isinstance(obs_id, str) or not obs_id.strip():
        raise ValueError("obs_id must be a non-empty exact MAST observation identifier.")
    expected = {f"{obs_id}_dvr.xml", f"{obs_id}_dvr.xml.gz"}
    columns = set(getattr(products, "colnames", []) or [])
    matches = []
    for row in products:
        filename = _value(row["productFilename"]) if "productFilename" in columns else None
        if filename not in expected:
            continue
        record = {
            field: _value(row[field]) if field in columns else None
            for field in PRODUCT_FIELDS
        }
        matches.append(record)
    if not matches:
        return {
            "status": "dvr_product_not_found_for_obs_id",
            "obs_id": obs_id,
            "expected_filenames": sorted(expected),
            "preferred_filename": preferred_filename,
            "preferred_filename_matches": False,
            "matching_product_count": 0,
            "product": None,
        }
    unique = {}
    for item in matches:
        data_uri = item.get("dataURI")
        filename = item.get("productFilename")
        if not isinstance(data_uri, str) or not data_uri.startswith("mast:TESS/product/"):
            raise ValueError("DVR product row did not provide a valid mast:TESS/product dataURI.")
        if data_uri.rsplit("/", 1)[-1] != filename:
            raise ValueError("MAST dataURI filename does not match its productFilename field.")
        unique[data_uri] = item
    if len(unique) != 1:
        raise ValueError(
            f"Observation ID resolves to {len(unique)} distinct DVR XML dataURIs; refusing to choose."
        )
    product = next(iter(unique.values()))
    return {
        "status": "product_resolved_by_obs_id",
        "obs_id": obs_id,
        "expected_filenames": sorted(expected),
        "preferred_filename": preferred_filename,
        "preferred_filename_matches": product["productFilename"] == preferred_filename,
        "matching_product_count": len(matches),
        "product": product,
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
    query_specs = []
    if obs_id:
        query_specs.append(("exact_obs_id", {"obs_id": obs_id}))
    query_specs.extend([
        ("exact_tic_in_tess_collection", {
            "obs_collection": "TESS",
            "target_name": [tic],
        }),
        ("exact_tic_name", {"target_name": [f"TIC {tic}"]}),
    ])
    product_table_summaries = []
    for method, criteria in query_specs:
        query_record = {"method": method, "criteria": criteria}
        try:
            observations = Observations.query_criteria(**criteria)
            observation_count = int(len(observations))
            query_record["observation_count"] = observation_count
            if observation_count:
                products = Observations.get_product_list(observations)
                product_count = int(len(products))
                query_record["product_count"] = product_count
                product_names = []
                columns = set(getattr(products, "colnames", []) or [])
                if "productFilename" in columns:
                    for row in products:
                        filename = _value(row["productFilename"])
                        if isinstance(filename, str) and (
                            filename.endswith(("_dvr.xml", "_dvr.xml.gz"))
                            or tic in filename
                        ):
                            product_names.append(filename)
                product_table_summaries.append({
                    "method": method,
                    "product_count": product_count,
                    "candidate_product_filenames": sorted(set(product_names))[:100],
                })
                product_tables.append(products)
            else:
                query_record["product_count"] = 0
        except Exception as exc:
            query_record["error"] = f"{type(exc).__name__}: {exc}"
            query_record["observation_count"] = 0
            query_record["product_count"] = 0
        queries.append(query_record)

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
            "resolution_method": "exact_RESFILE_filename",
            "expected_filename": expected_filename,
            "preferred_filename_matches": True,
            "matching_product_count": sum(item["matching_product_count"] for item in resolved),
            "product": next(iter(unique_products.values())),
        }
    elif obs_id:
        obs_id_resolutions = [
            select_dvr_product_for_obs_id(table, obs_id, expected_filename)
            for table in product_tables
        ]
        linked = [
            item for item in obs_id_resolutions
            if item["status"] == "product_resolved_by_obs_id"
        ]
        unique_linked = {
            item["product"]["dataURI"]: item
            for item in linked
        }
        if len(unique_linked) > 1:
            raise ValueError(
                "Observation ID resolves to multiple distinct DVR XML dataURIs across query routes."
            )
        if unique_linked:
            selected = next(iter(unique_linked.values()))
            selection = {
                **selected,
                "resolution_method": "DVT_observation_id_plus_DVR_XML_product_suffix",
                "expected_filename": expected_filename,
            }
        else:
            selection = {
                "status": "exact_product_not_found",
                "resolution_method": "exact_filename_and_observation_id_attempted",
                "expected_filename": expected_filename,
                "matching_product_count": 0,
                "product": None,
            }
    else:
        selection = {
            "status": "exact_product_not_found",
            "resolution_method": "exact_filename_only",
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
        "product_table_summaries": product_table_summaries,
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
        "queries": result["queries"],
        "product_table_summaries": result["product_table_summaries"],
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
