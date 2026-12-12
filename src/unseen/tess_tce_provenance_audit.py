"""Build a TESS TCE schema registry and conservative availability audit.

This tool consumes metadata-only output from tess_tce_archive_inventory.
It never reads or stores TCE candidate rows. HTTP Last-Modified and product
Created Date are recorded as diagnostics, never treated as proof of first
public availability.
"""

import argparse
import hashlib
import json
import re
from collections import Counter, defaultdict
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urlparse


_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def _parse_iso_datetime(value, field_name):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"{field_name} must be a non-empty ISO-8601 timestamp.")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError(f"{field_name} is not a valid ISO-8601 timestamp: {value}") from exc
    if parsed.tzinfo is None:
        raise ValueError(f"{field_name} must include a timezone.")
    return parsed.astimezone(timezone.utc)


def _parse_http_datetime(value):
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = parsedate_to_datetime(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _parse_product_date(value):
    if not isinstance(value, str) or not value.strip():
        return None
    candidate = value.strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%Y%m%d"):
        try:
            return datetime.strptime(candidate, fmt).replace(tzinfo=timezone.utc)
        except ValueError:
            pass
    try:
        return _parse_iso_datetime(candidate, "product Created Date")
    except ValueError:
        return None


def _load_availability_ledger(path):
    if path is None:
        return {}
    document = json.loads(Path(path).read_text(encoding="utf-8"))
    entries = document.get("records") if isinstance(document, dict) else document
    if not isinstance(entries, list):
        raise ValueError("Availability ledger must be a list or an object with a records list.")
    by_url = defaultdict(list)
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise ValueError(f"Availability ledger record {index} must be an object.")
        url = entry.get("url")
        parsed_url = urlparse(url or "")
        if parsed_url.scheme != "https" or not parsed_url.netloc:
            raise ValueError(f"Availability ledger record {index} needs an absolute HTTPS url.")
        first_available = _parse_iso_datetime(
            entry.get("first_publicly_available_at"),
            f"availability ledger record {index} first_publicly_available_at",
        )
        evidence_source = entry.get("evidence_source")
        source_url = entry.get("source_url")
        if not isinstance(evidence_source, str) or not evidence_source.strip():
            raise ValueError(f"Availability ledger record {index} needs evidence_source.")
        source_parsed = urlparse(source_url or "")
        if source_parsed.scheme != "https" or not source_parsed.netloc:
            raise ValueError(f"Availability ledger record {index} needs an absolute HTTPS source_url.")
        by_url[url].append({
            "first_publicly_available_at": first_available.isoformat(),
            "evidence_source": evidence_source.strip(),
            "source_url": source_url,
        })
    return by_url


def _availability_decision(url, evidence, decision_time):
    if not evidence:
        return {
            "status": "availability_unproven",
            "first_publicly_available_at": None,
            "evidence": [],
            "reason": (
                "No explicit first-public-availability evidence was supplied. "
                "Product Created Date and HTTP Last-Modified are not substitutes."
            ),
        }
    times = {
        _parse_iso_datetime(item["first_publicly_available_at"], "ledger timestamp")
        for item in evidence
    }
    if len(times) != 1:
        return {
            "status": "conflicting_availability_evidence",
            "first_publicly_available_at": None,
            "evidence": evidence,
            "reason": "The ledger contains conflicting first-public-availability timestamps.",
        }
    first_available = next(iter(times))
    status = (
        "eligible_with_documented_availability"
        if first_available <= decision_time
        else "not_available_by_decision_time"
    )
    return {
        "status": status,
        "first_publicly_available_at": first_available.isoformat(),
        "evidence": evidence,
        "reason": (
            "Explicit first-public-availability evidence is on or before the decision time."
            if status == "eligible_with_documented_availability"
            else "Explicit first-public-availability evidence is after the decision time."
        ),
    }


def build_registry(inventory, *, decision_time, availability_ledger=None):
    if not isinstance(inventory, dict) or not isinstance(inventory.get("records"), list):
        raise ValueError("Inventory must be an object containing a records list.")
    if inventory.get("mission_rows_saved") is not False:
        raise ValueError("Input inventory must explicitly declare mission_rows_saved=false.")
    decision = _parse_iso_datetime(decision_time, "decision_time")
    ledger = availability_ledger or {}
    records = inventory["records"]

    schema_groups = {}
    filename_schemas = defaultdict(set)
    raw_hash_columns = {}
    audited_records = []
    availability_counts = Counter()

    for index, record in enumerate(records):
        if not isinstance(record, dict):
            raise ValueError(f"Inventory record {index} must be an object.")
        url = record.get("url")
        parsed_url = urlparse(url or "")
        if parsed_url.scheme != "https" or not parsed_url.netloc:
            raise ValueError(f"Inventory record {index} needs an absolute HTTPS url.")
        filename = record.get("filename")
        columns = record.get("columns")
        schema_hash = record.get("columns_sha256")
        if not isinstance(filename, str) or not filename:
            raise ValueError(f"Inventory record {index} is missing filename.")
        if not isinstance(columns, list) or not columns or any(not isinstance(col, str) or not col for col in columns):
            raise ValueError(f"Inventory record {index} needs a non-empty columns list.")
        if len(columns) != len(set(columns)):
            raise ValueError(f"Inventory record {index} has duplicate column names.")
        if not isinstance(schema_hash, str) or not _SHA256_RE.fullmatch(schema_hash):
            raise ValueError(f"Inventory record {index} has an invalid columns_sha256.")

        prior_columns = raw_hash_columns.setdefault(schema_hash, columns)
        if prior_columns != columns:
            raise ValueError(
                "The same raw header hash is associated with different parsed column lists."
            )
        layout_hash = hashlib.sha256(
            json.dumps(columns, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        ).hexdigest()
        area = record.get("archive_area", "unknown")
        if not isinstance(area, str) or not area:
            area = "unknown"
        schema = schema_groups.setdefault(layout_hash, {
            "schema_id": f"TCE-SCHEMA-{len(schema_groups) + 1:03d}",
            "column_layout_sha256": layout_hash,
            "column_count": len(columns),
            "columns": columns,
            "record_count": 0,
            "archive_area_counts": Counter(),
            "filenames": set(),
            "observed_header_hashes": set(),
        })
        schema["record_count"] += 1
        schema["archive_area_counts"][area] += 1
        schema["filenames"].add(filename)
        schema["observed_header_hashes"].add(schema_hash)
        filename_schemas[filename].add(layout_hash)

        preamble = record.get("product_preamble") or {}
        created_date = preamble.get("created_date") if isinstance(preamble, dict) else None
        last_modified = record.get("last_modified_http")
        created_parsed = _parse_product_date(created_date)
        modified_parsed = _parse_http_datetime(last_modified)
        availability = _availability_decision(url, ledger.get(url, []), decision)
        availability_counts[availability["status"]] += 1

        audited_records.append({
            "archive_area": area,
            "filename": filename,
            "url": url,
            "columns_sha256": schema_hash,
            "column_layout_sha256": layout_hash,
            "schema_id": schema["schema_id"],
            "product_created_date": created_date,
            "http_last_modified": last_modified,
            "product_created_date_parsed_utc": created_parsed.isoformat() if created_parsed else None,
            "http_last_modified_parsed_utc": modified_parsed.isoformat() if modified_parsed else None,
            "availability": availability,
        })

    schemas = []
    for schema in schema_groups.values():
        schemas.append({
            **schema,
            "archive_area_counts": dict(schema["archive_area_counts"]),
            "filenames": sorted(schema["filenames"]),
            "observed_header_hashes": sorted(schema["observed_header_hashes"]),
        })
    schemas.sort(key=lambda item: item["schema_id"])

    filename_schema_changes = [
        {
            "filename": filename,
            "column_layout_hashes": sorted(hashes),
            "schema_change_detected": len(hashes) > 1,
        }
        for filename, hashes in sorted(filename_schemas.items())
        if len(hashes) > 1
    ]

    return {
        "protocol": "metadata-only TESS TCE schema registry and point-in-time availability audit",
        "decision_time_utc": decision.isoformat(),
        "inventory_observed_at_utc": inventory.get("observed_at_utc"),
        "inventory_record_count": len(records),
        "schema_count": len(schemas),
        "schemas": schemas,
        "same_filename_schema_changes": filename_schema_changes,
        "availability_status_counts": dict(availability_counts),
        "records": audited_records,
        "mission_rows_saved": False,
        "availability_policy": (
            "Only an explicit first_publicly_available_at timestamp backed by a cited source URL "
            "can establish point-in-time eligibility. Product Created Date, HTTP Last-Modified, "
            "filename timestamps, and current directory presence are diagnostic metadata only."
        ),
        "limitations": [
            "This registry fingerprints observed column layouts; it does not assign scientific meanings or units to columns.",
            "A schema hash identifies a header layout, not a confirmed software or pipeline version.",
            "No record without explicit first-public-availability evidence is eligible for the primary time-aware cohort.",
            "The audit does not establish what a particular investigator actually accessed.",
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, required=True, help="Metadata-only archive_inventory.json")
    parser.add_argument("--decision-time", required=True, help="ISO-8601 timestamp with timezone")
    parser.add_argument("--availability-ledger", type=Path, help="Optional JSON ledger with explicit first-public-availability evidence")
    parser.add_argument("--output", type=Path, default=Path("data/raw/tess_tce_provenance_audit/audit.json"))
    args = parser.parse_args()

    inventory = json.loads(args.inventory.read_text(encoding="utf-8"))
    ledger = _load_availability_ledger(args.availability_ledger)
    result = build_registry(
        inventory,
        decision_time=args.decision_time,
        availability_ledger=ledger,
    )
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "output": str(args.output),
        "inventory_record_count": result["inventory_record_count"],
        "schema_count": result["schema_count"],
        "availability_status_counts": result["availability_status_counts"],
        "mission_rows_saved": result["mission_rows_saved"],
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
