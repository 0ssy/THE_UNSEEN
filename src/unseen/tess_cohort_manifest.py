"""Validate a frozen, source-backed TESS comparison-cohort manifest.

This validator checks provenance and label-scope invariants. It does not select
targets, query catalogues, infer astrophysical truth, or certify archive products.
"""
from __future__ import annotations

import argparse
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re
from typing import Any

ALLOWED_STRATA = {
    "documented_planet_host",
    "candidate_only_toi_tce",
    "explicit_false_positive_or_nonplanetary",
    "catalogue_quiet_comparison",
    "unresolved_or_ambiguous",
}
TIC_RE = re.compile(r"^TIC\\s+[0-9]{1,16}$", re.IGNORECASE)
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def _is_timestamp(value: Any) -> bool:
    if not isinstance(value, str) or not value.strip():
        return False
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return False
    return parsed.tzinfo is not None


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def validate_manifest(manifest: dict) -> list[str]:
    """Return all validation errors; an empty list means structurally valid."""
    errors: list[str] = []
    if not isinstance(manifest, dict):
        return ["manifest must be a JSON object"]

    for field in ("schema_version", "cohort_id", "protocol_version"):
        if not _nonempty(manifest.get(field)):
            errors.append(f"manifest.{field} must be a non-empty string")

    frozen_at = manifest.get("frozen_at_utc")
    if not _is_timestamp(frozen_at):
        errors.append("manifest.frozen_at_utc must be an offset-aware ISO-8601 timestamp")

    targets = manifest.get("targets")
    if not isinstance(targets, list) or not targets:
        errors.append("manifest.targets must be a non-empty list")
        return errors

    seen: set[str] = set()
    for index, target in enumerate(targets):
        prefix = f"targets[{index}]"
        if not isinstance(target, dict):
            errors.append(f"{prefix} must be an object")
            continue

        tic = target.get("target_id")
        if not isinstance(tic, str) or not TIC_RE.fullmatch(tic.strip()):
            errors.append(f"{prefix}.target_id must look like 'TIC 123456'")
        else:
            canonical = " ".join(tic.upper().split())
            if canonical in seen:
                errors.append(f"{prefix}.target_id duplicates {canonical}")
            seen.add(canonical)

        stratum = target.get("stratum")
        if stratum not in ALLOWED_STRATA:
            errors.append(f"{prefix}.stratum must be one of the preregistered strata")

        for field in ("selection_rationale", "selected_by", "label_scope"):
            if not _nonempty(target.get(field)):
                errors.append(f"{prefix}.{field} must be a non-empty string")

        if not _is_timestamp(target.get("selected_at_utc")):
            errors.append(f"{prefix}.selected_at_utc must be offset-aware ISO-8601")

        sectors = target.get("sector_ids")
        if not isinstance(sectors, list) or not sectors:
            errors.append(f"{prefix}.sector_ids must be a non-empty list")
        elif any(type(s) is not int or s < 1 for s in sectors) or len(set(sectors)) != len(sectors):
            errors.append(f"{prefix}.sector_ids must contain unique positive integers")

        sources = target.get("source_refs")
        if not isinstance(sources, list) or not sources:
            errors.append(f"{prefix}.source_refs must contain at least one source")
        else:
            for source_index, source in enumerate(sources):
                sp = f"{prefix}.source_refs[{source_index}]"
                if not isinstance(source, dict):
                    errors.append(f"{sp} must be an object")
                    continue
                for field in ("source_type", "title", "url"):
                    if not _nonempty(source.get(field)):
                        errors.append(f"{sp}.{field} must be a non-empty string")
                if _nonempty(source.get("url")) and not source["url"].startswith(("https://", "http://")):
                    errors.append(f"{sp}.url must be an http(s) URL")

        snapshots = target.get("catalogue_snapshots")
        if not isinstance(snapshots, list) or not snapshots:
            errors.append(f"{prefix}.catalogue_snapshots must document at least one searched catalogue")
        else:
            for snapshot_index, snapshot in enumerate(snapshots):
                cp = f"{prefix}.catalogue_snapshots[{snapshot_index}]"
                if not isinstance(snapshot, dict):
                    errors.append(f"{cp} must be an object")
                    continue
                for field in ("catalogue", "release_or_vintage", "query_description"):
                    if not _nonempty(snapshot.get(field)):
                        errors.append(f"{cp}.{field} must be a non-empty string")
                if not _is_timestamp(snapshot.get("queried_at_utc")):
                    errors.append(f"{cp}.queried_at_utc must be offset-aware ISO-8601")
                digest = snapshot.get("snapshot_sha256")
                if not isinstance(digest, str) or not SHA256_RE.fullmatch(digest):
                    errors.append(f"{cp}.snapshot_sha256 must be a 64-character lowercase SHA-256")

        matched_ids = target.get("matched_catalogue_ids")
        if not isinstance(matched_ids, list) or any(not _nonempty(item) for item in matched_ids):
            errors.append(f"{prefix}.matched_catalogue_ids must be a list of non-empty identifiers")

        disposition = target.get("disposition_status")
        if not _nonempty(disposition):
            errors.append(f"{prefix}.disposition_status must be a non-empty string")

        if stratum == "catalogue_quiet_comparison":
            if matched_ids:
                errors.append(f"{prefix}: catalogue_quiet_comparison cannot contain matched catalogue IDs")
            if target.get("label_scope") != "catalogue_quiet_only":
                errors.append(f"{prefix}: catalogue-quiet targets must use label_scope='catalogue_quiet_only'")
            if disposition not in ("no_matching_entry_in_frozen_catalogues", "unresolved"):
                errors.append(f"{prefix}: catalogue-quiet disposition must describe catalogue matching only")

        if stratum == "explicit_false_positive_or_nonplanetary":
            if not matched_ids:
                errors.append(f"{prefix}: explicit false-positive cases require a source catalogue identifier")
            if not any("false" in source.get("source_type", "").lower() or
                       "disposition" in source.get("source_type", "").lower()
                       for source in (sources if isinstance(sources, list) else []) if isinstance(source, dict)):
                errors.append(f"{prefix}: explicit false-positive cases require a disposition source")

    return errors


def manifest_digest(manifest: dict) -> str:
    payload = json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, help="Frozen JSON cohort manifest")
    parser.add_argument("--output", help="Optional JSON validation report path")
    args = parser.parse_args()

    manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
    errors = validate_manifest(manifest)
    report = {
        "validator": "tess-cohort-manifest-validator-0.1.0",
        "manifest_sha256": manifest_digest(manifest),
        "target_count": len(manifest.get("targets", [])) if isinstance(manifest, dict) and isinstance(manifest.get("targets"), list) else 0,
        "valid": not errors,
        "errors": errors,
        "scientific_scope": "Structural provenance validation only; no target truth or archive availability is inferred.",
    }
    rendered = json.dumps(report, indent=2, sort_keys=True)
    if args.output:
        Path(args.output).write_text(rendered + "\\n", encoding="utf-8")
    print(rendered)
    if errors:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
