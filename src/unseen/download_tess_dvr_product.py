"""Download one exact public TESS SPOC DV XML product from MAST and build a UERE card.

The caller must provide the exact MAST dataURI returned by the archive. This
module does not guess product names, choose a target's TCE, or infer availability.
"""

import argparse
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile
from urllib.parse import quote

from unseen.tess_dvr_xml_adapter import (
    ADAPTER_VERSION,
    build_tess_dvr_evidence_card,
    parse_tess_dvr_xml,
)


MAST_DOWNLOAD_BASE = "https://mast.stsci.edu/api/v0.1/Download/file"


def _validate_data_uri(data_uri):
    if not isinstance(data_uri, str) or not data_uri.startswith("mast:TESS/product/"):
        raise ValueError("data_uri must be an exact mast:TESS/product/ URI.")
    relative = data_uri.removeprefix("mast:TESS/product/")
    if not re.fullmatch(r"[A-Za-z0-9._-]+_dvr\.xml(?:\.gz)?", relative):
        raise ValueError(
            "Only a single safe TESS SPOC _dvr.xml or _dvr.xml.gz filename is accepted."
        )
    return relative


def _validate_distinct_output_paths(xml_output, card_output, manifest_output):
    resolved = [
        Path(value).expanduser().resolve()
        for value in (xml_output, card_output, manifest_output)
    ]
    if len(set(resolved)) != 3:
        raise ValueError("XML, evidence-card, and manifest output paths must be distinct.")


def download_tess_dvr_evidence_card(
    data_uri,
    xml_output,
    *,
    planet_number=None,
    overwrite=False,
):
    """Download, parse, and fingerprint one exact MAST TESS DVR product."""
    filename = _validate_data_uri(data_uri)
    output = Path(xml_output)
    expected_suffix = ".xml.gz" if filename.endswith(".xml.gz") else ".xml"
    if not str(output).lower().endswith(expected_suffix):
        raise ValueError(f"xml_output must end with {expected_suffix}.")
    if output.exists() and not overwrite:
        raise FileExistsError(
            f"{output} already exists; pass overwrite=True to replace it."
        )

    output.parent.mkdir(parents=True, exist_ok=True)
    request_url = MAST_DOWNLOAD_BASE + "?uri=" + quote(data_uri, safe=":/")
    temporary_path = None
    try:
        with tempfile.NamedTemporaryFile(
            prefix=".tess-dvr-",
            suffix=expected_suffix,
            dir=output.parent,
            delete=False,
        ) as handle:
            temporary_path = Path(handle.name)

        # Import only when downloading so the XML parser remains usable offline.
        from astroquery.mast import Observations

        status, message, _ = Observations.download_file(
            data_uri,
            local_path=str(temporary_path),
            cache=False,
            verbose=False,
        )
        if status != "COMPLETE":
            raise RuntimeError(
                "MAST download failed with status {!r}: {}".format(status, message)
            )
        if not temporary_path.is_file() or temporary_path.stat().st_size == 0:
            raise RuntimeError("MAST reported success but no non-empty product was written.")

        # Validate the downloaded bytes before replacing an existing output file.
        parse_tess_dvr_xml(
            temporary_path,
            planet_number=planet_number,
            source_url=request_url,
        )
        os.replace(temporary_path, output)
        temporary_path = None

        card = build_tess_dvr_evidence_card(
            output,
            planet_number=planet_number,
            source_url=request_url,
        )
        payload = output.read_bytes()
        manifest = {
            "mast_data_uri": data_uri,
            "mast_download_request_url": request_url,
            "retrieved_at_utc": datetime.now(timezone.utc).isoformat(),
            "local_path": str(output),
            "file_size_bytes": len(payload),
            "file_sha256": hashlib.sha256(payload).hexdigest(),
            "adapter_version": ADAPTER_VERSION,
            "availability_interpretation": (
                "retrieval timestamp only; not first public availability"
            ),
        }
        return card, manifest
    finally:
        if temporary_path is not None:
            temporary_path.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(
        description="Download one exact MAST TESS SPOC DV XML product and build a UERE evidence card."
    )
    parser.add_argument("--data-uri", required=True, help="Exact mast:TESS/product/..._dvr.xml URI.")
    parser.add_argument("--xml-output", required=True, help="Local XML or XML.GZ output path.")
    parser.add_argument("--planet-number", type=int, help="TCE planetNumber when the product contains multiple TCEs.")
    parser.add_argument("--card-output", required=True, help="Evidence-card JSON output path.")
    parser.add_argument("--manifest-output", required=True, help="Download provenance JSON output path.")
    parser.add_argument("--overwrite", action="store_true", help="Replace an existing XML output after successful validation.")
    args = parser.parse_args()
    try:
        _validate_distinct_output_paths(
            args.xml_output, args.card_output, args.manifest_output
        )
    except ValueError as exc:
        parser.error(str(exc))

    card, manifest = download_tess_dvr_evidence_card(
        args.data_uri,
        args.xml_output,
        planet_number=args.planet_number,
        overwrite=args.overwrite,
    )
    Path(args.card_output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.card_output).write_text(
        json.dumps(card, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    Path(args.manifest_output).parent.mkdir(parents=True, exist_ok=True)
    Path(args.manifest_output).write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "xml_output": manifest["local_path"],
        "card_output": args.card_output,
        "manifest_output": args.manifest_output,
        "target_id": card["evidence_case"]["target_id"],
        "signal_status": card["assessment"]["signal_status"],
        "file_sha256": manifest["file_sha256"],
    }, indent=2))


if __name__ == "__main__":
    main()
