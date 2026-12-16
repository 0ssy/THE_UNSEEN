"""Cross-match a TIC candidate frame against the AAVSO VSX variable-star index."""
from __future__ import annotations

import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import re
from typing import Any

VSX_CATALOGUE_ID = "B/vsx/vsx"
VSX_CATALOGUE_PAGE = "https://vsx.aavso.org/"
VSX_TABLE_PAGE = "https://vizier.cfa.harvard.edu/viz-bin/VizieR-3?-source=B/vsx/vsx"
VIZIER_MIRRORS = [
    "vizier.cfa.harvard.edu",
    "vizier.idia.ac.za",
    "vizier.nao.ac.jp",
]


def normalize_tic(value: object) -> str:
    match = re.fullmatch(
        r"(?:TIC\s*)?([0-9]{1,16})(?:\.0+)?",
        str(value or "").strip(),
        re.IGNORECASE,
    )
    if not match:
        raise ValueError(f"Invalid TIC identifier: {value!r}")
    return str(int(match.group(1)))


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _clean(value: Any) -> Any:
    if value is None:
        return None
    if hasattr(value, "mask") and getattr(value, "mask", False):
        return None
    if hasattr(value, "item"):
        try:
            value = value.item()
        except (TypeError, ValueError):
            pass
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def read_candidate_frame(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            raise ValueError("Candidate frame is missing its CSV header.")
        fields = {name.casefold(): name for name in reader.fieldnames}
        tic_column = next((fields[x] for x in ("tic_id", "id", "tic", "ticid") if x in fields), None)
        ra_column = next((fields[x] for x in ("ra", "ra_deg", "raj2000") if x in fields), None)
        dec_column = next((fields[x] for x in ("dec", "dec_deg", "dej2000") if x in fields), None)
        if not tic_column or not ra_column or not dec_column:
            raise ValueError("Candidate frame requires TIC ID, RA, and Dec columns.")
        candidates = []
        seen = set()
        for row in reader:
            tic = normalize_tic(row.get(tic_column))
            if tic in seen:
                raise ValueError(f"Candidate frame contains duplicate TIC {tic}.")
            seen.add(tic)
            try:
                ra = float(row[ra_column])
                dec = float(row[dec_column])
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Candidate TIC {tic} has invalid coordinates.") from exc
            if not math.isfinite(ra) or not math.isfinite(dec) or not 0 <= ra < 360 or not -90 <= dec <= 90:
                raise ValueError(f"Candidate TIC {tic} has out-of-range coordinates.")
            candidates.append({"tic_id": tic, "ra_deg": ra, "dec_deg": dec})
    if not candidates:
        raise ValueError("Candidate frame contains no TIC rows.")
    return sorted(candidates, key=lambda item: int(item["tic_id"]))


def _table_column(table, aliases: tuple[str, ...]) -> str:
    normalized = {re.sub(r"[^a-z0-9]", "", name.casefold()): name for name in table.colnames}
    for alias in aliases:
        key = re.sub(r"[^a-z0-9]", "", alias.casefold())
        if key in normalized:
            return normalized[key]
    raise ValueError(f"VSX result table is missing required columns {aliases}.")


def query_vsx_membership(
    candidate: dict[str, Any],
    *,
    radius_arcsec: float = 5.0,
    vizier_factory=None,
) -> dict[str, Any]:
    """Query one TIC coordinate; positional matches are review flags, not identity proof."""
    from astropy.coordinates import SkyCoord
    import astropy.units as u

    if vizier_factory is None:
        from astroquery.vizier import Vizier
        vizier_factory = Vizier

    coordinate = SkyCoord(
        ra=float(candidate["ra_deg"]) * u.deg,
        dec=float(candidate["dec_deg"]) * u.deg,
        frame="icrs",
    )
    failures = []
    for mirror in VIZIER_MIRRORS:
        try:
            client = vizier_factory(
                columns=["**"],
                row_limit=-1,
                timeout=120,
                vizier_server=mirror,
            )
            tables = client.query_region(
                coordinate,
                radius=float(radius_arcsec) * u.arcsec,
                catalog=VSX_CATALOGUE_ID,
            )
            if not tables:
                return {
                    "tic_id": candidate["tic_id"],
                    "membership_status": "no_vsx_entry_within_query_radius",
                    "match_count": 0,
                    "matches": [],
                    "vizier_server": mirror,
                    "permitted_interpretation": (
                        f"No VSX row was returned within {radius_arcsec:g} arcsec of the TIC coordinate. "
                        "This is not evidence that the star is non-variable."
                    ),
                }
            if len(tables) != 1:
                raise RuntimeError(
                    f"VizieR returned {len(tables)} tables for {VSX_CATALOGUE_ID}; refusing implicit table selection."
                )
            table = tables[0]
            ra_col = _table_column(table, ("RAJ2000",))
            dec_col = _table_column(table, ("DEJ2000",))
            matches = []
            for row in table:
                source_coord = SkyCoord(
                    ra=float(row[ra_col]) * u.deg,
                    dec=float(row[dec_col]) * u.deg,
                    frame="icrs",
                )
                separation = float(coordinate.separation(source_coord).arcsec)
                if separation > radius_arcsec + 1e-9:
                    continue
                record = {str(name): _clean(row[name]) for name in table.colnames}
                record["angular_separation_arcsec"] = separation
                matches.append(record)
            matches.sort(
                key=lambda item: (
                    float(item["angular_separation_arcsec"]),
                    str(item.get("Name") or ""),
                    str(item.get("OID") or ""),
                )
            )
            return {
                "tic_id": candidate["tic_id"],
                "membership_status": (
                    "positional_vsx_match_within_query_radius"
                    if matches else "no_vsx_entry_within_query_radius"
                ),
                "match_count": len(matches),
                "matches": matches,
                "vizier_server": mirror,
                "permitted_interpretation": (
                    f"{len(matches)} VSX record(s) were positionally returned within {radius_arcsec:g} arcsec. "
                    "This is a variable-star review flag; positional proximity alone does not prove that the catalogue entry and TIC are the same astrophysical source."
                    if matches else
                    f"No VSX row was returned within {radius_arcsec:g} arcsec of the TIC coordinate. This is not evidence that the star is non-variable."
                ),
            }
        except Exception as exc:
            failures.append({
                "mirror": mirror,
                "error_type": type(exc).__name__,
                "error": str(exc),
            })
    raise RuntimeError(
        "All configured VizieR mirrors failed for the AAVSO VSX query: "
        + json.dumps(failures, sort_keys=True)
    )


def build_vsx_audit(
    candidate_frame: Path,
    candidates: list[dict[str, Any]],
    target_results: list[dict[str, Any]],
    *,
    radius_arcsec: float,
    retrieved_at_utc: str,
) -> dict[str, Any]:
    expected = {item["tic_id"] for item in candidates}
    returned = [item["tic_id"] for item in target_results]
    if len(returned) != len(set(returned)) or set(returned) != expected:
        raise ValueError("VSX target results do not exactly match the candidate-frame TIC set.")
    by_tic = {item["tic_id"]: item for item in target_results}
    ordered = [by_tic[item["tic_id"]] for item in candidates]
    response_sha = hashlib.sha256(
        json.dumps(ordered, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    ).hexdigest()
    return {
        "schema_version": "1.0",
        "audit_status": "completed",
        "candidate_frame": {
            "path": str(candidate_frame),
            "sha256": _sha256(candidate_frame),
            "candidate_count": len(candidates),
            "tic_ids": [item["tic_id"] for item in candidates],
        },
        "source": {
            "catalogue": "AAVSO International Variable Star Index (VSX)",
            "catalogue_id": VSX_CATALOGUE_ID,
            "catalogue_page": VSX_CATALOGUE_PAGE,
            "table_page": VSX_TABLE_PAGE,
            "catalogue_release": "VizieR B/vsx/vsx page reported Version 2026-10-18 when inspected 2026-12-16",
            "retrieval_method": "Astroquery VizieR positional cone queries",
            "mirror_order": VIZIER_MIRRORS,
            "retrieved_at_utc": retrieved_at_utc,
            "positional_match_radius_arcsec": radius_arcsec,
            "query_response_sha256": response_sha,
        },
        "summary": {
            "candidate_count": len(candidates),
            "targets_with_positional_vsx_matches": sum(
                item["match_count"] > 0 for item in ordered
            ),
            "total_positional_vsx_records": sum(item["match_count"] for item in ordered),
        },
        "targets": [
            {
                "target_id": f"TIC {item['tic_id']}",
                "membership_status": item["membership_status"],
                "match_count": item["match_count"],
                "matches": item["matches"],
                "vizier_server": item["vizier_server"],
                "permitted_interpretation": item["permitted_interpretation"],
            }
            for item in ordered
        ],
        "interpretation_limits": [
            "VSX matches are positional cross-identifications within the explicitly recorded angular radius; they are not exact TIC-ID matches.",
            "A positional match is a variable-star review flag, not proof that the VSX source caused a particular TESS signal.",
            "A non-match is limited to the queried VSX snapshot and positional radius; it is not evidence that the star is non-variable.",
            "The VSX catalogue is not a complete census of all variable stars.",
            "This audit does not establish transit presence, transit absence, quiet-star status, or eclipsing-binary-free status.",
        ],
    }


def run_audit(candidate_frame: Path, output_dir: Path, *, radius_arcsec: float = 5.0, vizier_factory=None) -> dict[str, Any]:
    if not math.isfinite(radius_arcsec) or radius_arcsec <= 0 or radius_arcsec > 60:
        raise ValueError("radius_arcsec must be greater than 0 and no more than 60.")
    candidates = read_candidate_frame(candidate_frame)
    target_results = [
        query_vsx_membership(item, radius_arcsec=radius_arcsec, vizier_factory=vizier_factory)
        for item in candidates
    ]
    report = build_vsx_audit(
        candidate_frame,
        candidates,
        target_results,
        radius_arcsec=radius_arcsec,
        retrieved_at_utc=datetime.now(timezone.utc).isoformat(),
    )
    output_dir.mkdir(parents=True, exist_ok=True)
    output = output_dir / "tess_vsx_membership_audit.json"
    output.write_text(json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n", encoding="utf-8")
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--candidate-frame", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    parser.add_argument("--radius-arcsec", type=float, default=5.0)
    args = parser.parse_args()
    try:
        report = run_audit(
            args.candidate_frame,
            args.output_dir,
            radius_arcsec=args.radius_arcsec,
        )
    except Exception as exc:
        args.output_dir.mkdir(parents=True, exist_ok=True)
        error_report = {
            "schema_version": "1.0",
            "audit_status": "source_query_or_download_failed",
            "error_type": type(exc).__name__,
            "error": str(exc),
            "candidate_frame_sha256": _sha256(args.candidate_frame),
            "catalogue_id": VSX_CATALOGUE_ID,
            "catalogue_page": VSX_CATALOGUE_PAGE,
            "positional_match_radius_arcsec": args.radius_arcsec,
            "interpretation": "No VSX membership result is available; no target is classified as non-variable.",
        }
        (args.output_dir / "tess_vsx_membership_audit.json").write_text(
            json.dumps(error_report, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        print(json.dumps(error_report, indent=2))
        raise SystemExit(1)
    print(json.dumps({
        "output": str(args.output_dir / "tess_vsx_membership_audit.json"),
        "summary": report["summary"],
        "candidate_frame_sha256": report["candidate_frame"]["sha256"],
    }, indent=2))


if __name__ == "__main__":
    main()
