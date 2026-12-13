"""Validate a TESS SPOC DV XML product against its version-matched XSD."""

import argparse
import hashlib
import json
from pathlib import Path

TESS_DV_NAMESPACE = "http://www.nasa.gov/2018/TESS/DV"
MAX_SCHEMA_BYTES = 5 * 1024 * 1024
MAX_XML_BYTES = 20 * 1024 * 1024


def validate_tess_dvr_xml_schema(xml_path, xsd_path):
    """Validate one uncompressed DVR XML file against a local versioned XSD."""
    xml_path = Path(xml_path)
    xsd_path = Path(xsd_path)
    if not xml_path.is_file() or not xsd_path.is_file():
        raise FileNotFoundError("Both the DVR XML product and matching XSD must exist.")
    if xml_path.suffix.lower() != ".xml":
        raise ValueError("Schema validation currently requires an uncompressed .xml product.")
    if xml_path.stat().st_size > MAX_XML_BYTES:
        raise ValueError(f"DVR XML exceeds {MAX_XML_BYTES} bytes.")
    if xsd_path.stat().st_size > MAX_SCHEMA_BYTES:
        raise ValueError(f"DVR XSD exceeds {MAX_SCHEMA_BYTES} bytes.")

    try:
        import xmlschema
    except ImportError as exc:
        raise RuntimeError(
            "Install the schema-validation extra with: pip install -e '.[schema-validation]'"
        ) from exc

    schema = xmlschema.XMLSchema(str(xsd_path))
    if schema.target_namespace != TESS_DV_NAMESPACE:
        raise ValueError(
            "XSD target namespace {!r} does not match the supported TESS DV namespace.".format(
                schema.target_namespace
            )
        )
    schema.validate(str(xml_path))

    xml_bytes = xml_path.read_bytes()
    xsd_bytes = xsd_path.read_bytes()
    return {
        "validation_status": "valid",
        "validator": "xmlschema.XMLSchema",
        "xml_filename": xml_path.name,
        "xml_size_bytes": len(xml_bytes),
        "xml_sha256": hashlib.sha256(xml_bytes).hexdigest(),
        "xsd_filename": xsd_path.name,
        "xsd_size_bytes": len(xsd_bytes),
        "xsd_sha256": hashlib.sha256(xsd_bytes).hexdigest(),
        "xsd_target_namespace": schema.target_namespace,
        "schema_validation": "passed",
    }


def main():
    parser = argparse.ArgumentParser(
        description="Validate a TESS SPOC DVR XML file against its matching XSD."
    )
    parser.add_argument("--xml", required=True, help="Uncompressed TESS _dvr.xml product.")
    parser.add_argument("--xsd", required=True, help="Version-matched TESS _dvr.xsd schema.")
    parser.add_argument("--output", required=True, help="JSON validation-report path.")
    args = parser.parse_args()

    report = validate_tess_dvr_xml_schema(args.xml, args.xsd)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
