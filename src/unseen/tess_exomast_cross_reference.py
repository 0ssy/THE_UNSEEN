"""Audit an exact TESS TCE/sector reference against Exo.MAST metadata.

This is an archive cross-reference, not a candidate classifier or a guarantee
that records from different pipeline runs represent the same astrophysical event.
"""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import re
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen


BASE_URL = "https://exo.mast.stsci.edu/api/v0.1/dvdata/tess"
AUDIT_VERSION = "tess-exomast-cross-reference-0.1.0"
MAX_RESPONSE_BYTES = 5 * 1024 * 1024


def _validate_inputs(tic_id: str, tce_number: int, sector: str) -> tuple[str, int, str]:
    tic = str(tic_id).strip()
    if not re.fullmatch(r"[0-9]{1,16}", tic):
        raise ValueError("tic_id must contain 1 to 16 decimal digits.")
    if isinstance(tce_number, bool) or int(tce_number) != tce_number or int(tce_number) < 1:
        raise ValueError("tce_number must be a positive integer.")
    normalized_sector = str(sector).strip().lower()
    if not re.fullmatch(r"s[0-9]{4}-s[0-9]{4}", normalized_sector):
        raise ValueError("sector must use the exact sNNNN-sNNNN form.")
    return tic, int(tce_number), normalized_sector


def _request_json(url: str, timeout: float) -> dict:
    request = Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "THE_UNSEEN-research-prototype/0.1",
        },
    )
    with urlopen(request, timeout=timeout) as response:
        status = int(response.status)
        payload = response.read(MAX_RESPONSE_BYTES + 1)
    if len(payload) > MAX_RESPONSE_BYTES:
        raise ValueError("Exo.MAST response exceeds the 5 MiB safety limit.")
    try:
        data = json.loads(payload.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"Exo.MAST returned invalid JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("Exo.MAST JSON response must be an object.")
    return {
        "http_status": status,
        "response_sha256": hashlib.sha256(payload).hexdigest(),
        "response": data,
    }


def _response_target_ids(info: dict) -> list[str]:
    found = set()
    for key in ("DV Data Header", "DV Primary Header"):
        header = info.get(key)
        if not isinstance(header, dict):
            continue
        for field in ("TICID", "TESSID"):
            value = header.get(field)
            if value is not None and str(value).strip().isdigit():
                found.add(str(int(str(value).strip())))
        object_name = header.get("OBJECT")
        if isinstance(object_name, str):
            match = re.fullmatch(r"\s*TIC\s+([0-9]+)\s*", object_name, re.I)
            if match:
                found.add(str(int(match.group(1))))
    return sorted(found, key=int)


def query_exomast_tce_reference(
    tic_id: str,
    tce_number: int,
    sector: str,
    *,
    timeout: float = 30.0,
) -> dict:
    """Check whether Exo.MAST lists an exact TIC/sector/TCE tuple and audit metadata."""
    tic, number, sector_range = _validate_inputs(tic_id, tce_number, sector)
    if not isinstance(timeout, (int, float)) or timeout <= 0:
        raise ValueError("timeout must be positive.")
    started = datetime.now(timezone.utc).isoformat()
    listing_url = f"{BASE_URL}/{quote(tic, safe='')}/tces/"
    info_url = (
        f"{BASE_URL}/{quote(tic, safe='')}/info/"
        f"?tce={number}&sector={quote(sector_range, safe='')}"
    )
    expected_entry = f"{sector_range}:TCE_{number}"

    result = {
        "audit_version": AUDIT_VERSION,
        "queried_at_utc": started,
        "archive": "Exo.MAST TESS DV data service",
        "request": {
            "tic_id": tic,
            "tce_number": number,
            "sector_range": sector_range,
            "expected_listing_entry": expected_entry,
        },
        "listing_query": {"url": listing_url},
        "metadata_query": {"url": info_url},
        "archive_query_status": "not_queried",
        "archive_target_identity_verified": False,
        "returned_target_ids": [],
        "tce_metadata": None,
        "interpretation_limits": [
            "This audit checks a current Exo.MAST target/sector/TCE listing; it does not establish historical public availability.",
            "TCE numbers are scoped to their DV search context and may change between pipeline runs.",
            "A listed target/sector/TCE tuple is an archive cross-reference, not proof of candidate identity across distinct CSV/XML pipeline products.",
            "No astrophysical disposition, planet confirmation, independent validation, or non-detection label is inferred.",
        ],
    }

    try:
        listing = _request_json(listing_url, float(timeout))
    except (HTTPError, URLError, TimeoutError, OSError, ValueError) as exc:
        result["archive_query_status"] = "listing_unavailable_or_invalid"
        result["listing_query"]["error"] = f"{type(exc).__name__}: {exc}"
        return result

    result["listing_query"].update({
        "http_status": listing["http_status"],
        "response_sha256": listing["response_sha256"],
    })
    entries = listing["response"].get("TCE")
    if not isinstance(entries, list) or any(not isinstance(item, str) for item in entries):
        result["archive_query_status"] = "listing_response_unrecognized"
        result["listing_query"]["error"] = "Expected a JSON object with a string-list field named TCE."
        return result
    result["listing_query"]["returned_tce_entries"] = entries
    result["listing_query"]["matching_entry"] = expected_entry if expected_entry in entries else None
    if expected_entry not in entries:
        result["archive_query_status"] = "exact_tce_not_listed"
        return result

    try:
        metadata = _request_json(info_url, float(timeout))
    except (HTTPError, URLError, TimeoutError, OSError, ValueError) as exc:
        result["archive_query_status"] = "listed_metadata_unavailable"
        result["metadata_query"]["error"] = f"{type(exc).__name__}: {exc}"
        return result

    result["metadata_query"].update({
        "http_status": metadata["http_status"],
        "response_sha256": metadata["response_sha256"],
    })
    info = metadata["response"]
    result["tce_metadata"] = info
    target_ids = _response_target_ids(info)
    result["returned_target_ids"] = target_ids
    result["archive_target_identity_verified"] = target_ids == [tic]
    if not target_ids:
        result["archive_query_status"] = "listed_metadata_identity_unverified"
    elif target_ids != [tic]:
        result["archive_query_status"] = "listed_metadata_identity_mismatch"
    else:
        result["archive_query_status"] = "listed_metadata_retrieved"
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tic-id", required=True)
    parser.add_argument("--tce-number", required=True, type=int)
    parser.add_argument("--sector", required=True, help="Exact DV sector range, e.g. s0001-s0001.")
    parser.add_argument("--timeout", type=float, default=30.0)
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    result = query_exomast_tce_reference(
        args.tic_id, args.tce_number, args.sector, timeout=args.timeout
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(
        json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + chr(10),
        encoding="utf-8",
    )
    print(json.dumps({
        "output": str(args.output),
        "tic_id": result["request"]["tic_id"],
        "expected_listing_entry": result["request"]["expected_listing_entry"],
        "archive_query_status": result["archive_query_status"],
        "archive_target_identity_verified": result["archive_target_identity_verified"],
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
