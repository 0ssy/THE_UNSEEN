"""Probe official TESS TCE CSV schema metadata without reading candidate rows.

The probe retrieves the public field-description document and only the
comment/preamble plus CSV header line from two archived product vintages.
It never reads or saves any candidate data row.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable
import re
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from unseen.tess_tce_archive_inventory import ARCHIVE_ROOT


DESCRIPTION_URL = ARCHIVE_ROOT + "TCE_csv_description.txt"
SAMPLE_PRODUCTS = (
    {
        "archive_area": "prev_ver",
        "url": ARCHIVE_ROOT + "prev_ver/tess2018206190142-s0001-s0001_dvr-tcestats.csv",
    },
    {
        "archive_area": "current",
        "url": ARCHIVE_ROOT + "tess2018206190142-s0001-s0001_dvr-tcestats.csv",
    },
)
MAX_DESCRIPTION_BYTES = 2 * 1024 * 1024
MAX_HEADER_BYTES = 256 * 1024
MAX_HEADER_LINES = 1000
DEFAULT_OUTPUT_DIR = Path("data/raw/tess_tce_schema_probe")


def _request(url: str, *, timeout: float, opener: Callable[..., Any], read_limit: int | None = None):
    request = Request(
        url,
        headers={"User-Agent": "THE_UNSEEN TCE schema probe/0.1"},
        method="GET",
    )
    response = opener(request, timeout=timeout)
    try:
        status = int(response.getcode())
        headers = {str(key).casefold(): str(value) for key, value in response.headers.items()}
        if read_limit is None:
            body = response.read()
        else:
            body = response.read(read_limit + 1)
        return status, headers, body
    finally:
        response.close()


def _parse_header_prefix(prefix: bytes):
    """Parse only the first non-comment CSV line as the header; make no field assumptions."""
    text = prefix.decode("utf-8-sig", errors="replace")
    metadata: dict[str, str] = {}
    header_line = None
    for line in text.splitlines():
        stripped = line.strip()
        match = re.match(
            r"^#\s*(Mission|Search|Sectors|Created Date)\s*=\s*(.*?)\s*$",
            stripped,
            re.I,
        )
        if match:
            metadata[match.group(1).casefold().replace(" ", "_")] = match.group(2)
        if stripped and not stripped.startswith("#") and "," in stripped:
            header_line = stripped
            break
    if header_line is None:
        raise ValueError("TCE CSV header line was not found in the bounded preamble.")
    columns = next(csv.reader([header_line]))
    if not columns or len(columns) != len(set(columns)):
        raise ValueError("TCE CSV header is empty or contains duplicate columns.")
    return {
        "product_preamble": metadata,
        "columns": columns,
        "columns_sha256": hashlib.sha256(header_line.encode("utf-8")).hexdigest(),
    }


def _read_product_header(url: str, *, timeout: float, opener: Callable[..., Any]):
    """Read comment/preamble lines and the header line, never a candidate row."""
    parsed = urlparse(url)
    root = urlparse(ARCHIVE_ROOT)
    if parsed.scheme != "https" or parsed.netloc != root.netloc:
        raise ValueError("TCE product URL must use the official HTTPS MAST archive host.")
    if not parsed.path.startswith(root.path) or not parsed.path.lower().endswith(".csv"):
        raise ValueError("TCE product URL must be a CSV under the official TCE archive path.")

    request = Request(
        url,
        headers={
            "User-Agent": "THE_UNSEEN TCE schema probe/0.1",
            "Range": f"bytes=0-{MAX_HEADER_BYTES - 1}",
        },
        method="GET",
    )
    response = opener(request, timeout=timeout)
    try:
        status = int(response.getcode())
        headers = {str(key).casefold(): str(value) for key, value in response.headers.items()}
        prefix = bytearray()
        header_found = False
        for _ in range(MAX_HEADER_LINES):
            line = response.readline()
            if not line:
                break
            prefix.extend(line)
            if len(prefix) > MAX_HEADER_BYTES:
                raise ValueError("TCE CSV preamble and header exceed the configured byte limit.")
            stripped = line.strip()
            if stripped and not stripped.startswith(b"#") and b"," in stripped:
                try:
                    _parse_header_prefix(bytes(prefix))
                except ValueError:
                    continue
                header_found = True
                break
        if not header_found:
            raise ValueError("Could not locate the TCE CSV header without reading candidate rows.")
        return status, headers, bytes(prefix)
    finally:
        response.close()


def build_schema_probe(
    output_dir: str | Path,
    *,
    timeout: float = 30.0,
    observed_at: datetime | None = None,
    opener: Callable[..., Any] = urlopen,
    description_url: str = DESCRIPTION_URL,
    products: tuple[dict[str, str], ...] = SAMPLE_PRODUCTS,
):
    """Retrieve official schema documentation and versioned product headers only."""
    if timeout <= 0:
        raise ValueError("timeout must be positive.")
    observed = observed_at or datetime.now(timezone.utc)
    if observed.tzinfo is None:
        raise ValueError("observed_at must include a timezone.")

    parsed_description = urlparse(description_url)
    if parsed_description.scheme != "https" or parsed_description.netloc != urlparse(ARCHIVE_ROOT).netloc:
        raise ValueError("Schema-description URL must use the official HTTPS MAST archive host.")

    status, headers, description = _request(
        description_url,
        timeout=timeout,
        opener=opener,
        read_limit=MAX_DESCRIPTION_BYTES,
    )
    if status < 200 or status >= 300:
        raise RuntimeError(f"Schema-description request returned HTTP {status}.")
    if len(description) > MAX_DESCRIPTION_BYTES:
        raise ValueError("TCE CSV schema-description document exceeds the configured byte limit.")
    try:
        description_text = description.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise ValueError("TCE CSV schema-description document is not UTF-8.") from exc

    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    description_path = output_dir / "TCE_csv_description.txt"
    description_path.write_text(description_text, encoding="utf-8")

    product_records = []
    for item in products:
        product_status, product_headers, prefix = _read_product_header(
            item["url"], timeout=timeout, opener=opener
        )
        if product_status < 200 or product_status >= 300:
            raise RuntimeError(
                f"Product-header request for {item['url']} returned HTTP {product_status}."
            )
        parsed = _parse_header_prefix(prefix)
        product_records.append({
            "archive_area": item["archive_area"],
            "url": item["url"],
            "filename": urlparse(item["url"]).path.rsplit("/", 1)[-1],
            "http_status": product_status,
            "response_content_length_bytes": (
                int(product_headers["content-length"])
                if product_headers.get("content-length", "").isdigit()
                else None
            ),
            "content_range_http": product_headers.get("content-range", ""),
            "total_file_size_bytes": (
                int(match.group(1))
                if (match := re.fullmatch(
                    r"bytes\\s+\\d+-\\d+/(\\d+)",
                    product_headers.get("content-range", ""),
                    re.I,
                ))
                else None
            ),
            "last_modified_http": product_headers.get("last-modified", ""),
            "etag": product_headers.get("etag", ""),
            "product_preamble": parsed["product_preamble"],
            "columns": parsed["columns"],
            "columns_sha256": parsed["columns_sha256"],
            "header_bytes_read": len(prefix),
            "candidate_rows_read": False,
            "candidate_rows_saved": False,
        })

    report = {
        "protocol": "official TESS TCE CSV schema probe; metadata and header only",
        "observed_at_utc": observed.astimezone(timezone.utc).isoformat(),
        "schema_description": {
            "url": description_url,
            "http_status": status,
            "last_modified_http": headers.get("last-modified", ""),
            "content_length_bytes": (
                int(headers["content-length"])
                if headers.get("content-length", "").isdigit()
                else None
            ),
            "downloaded_bytes": len(description),
            "sha256": hashlib.sha256(description).hexdigest(),
            "line_count": len(description_text.splitlines()),
            "local_path": str(description_path),
        },
        "products": product_records,
        "schema_comparison": {
            "product_count": len(product_records),
            "same_ordered_columns": (
                len({tuple(item["columns"]) for item in product_records}) <= 1
            ),
            "column_sets_equal": (
                len({frozenset(item["columns"]) for item in product_records}) <= 1
            ),
            "columns_added_or_removed": (
                sorted(set(product_records[1]["columns"]) - set(product_records[0]["columns"]))
                if len(product_records) == 2 else []
            ),
            "columns_removed_or_missing": (
                sorted(set(product_records[0]["columns"]) - set(product_records[1]["columns"]))
                if len(product_records) == 2 else []
            ),
        },
        "candidate_rows_read": False,
        "candidate_rows_saved": False,
        "availability_interpretation": (
            "Retrieval time and HTTP Last-Modified are recorded as diagnostics only; "
            "neither proves first public availability."
        ),
        "limitations": [
            "This probe verifies field-description and header metadata only.",
            "It does not read candidate rows, establish units beyond the official description document, or create semantic field aliases.",
            "It does not validate historical first-public-availability timestamps.",
            "The two selected Sector 1 files are a schema comparison sample, not a representative archive cohort.",
        ],
    }
    report_path = output_dir / "schema_probe.json"
    report_path.write_text(json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return report, report_path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=DEFAULT_OUTPUT_DIR)
    parser.add_argument("--timeout", type=float, default=30.0)
    args = parser.parse_args()
    if args.timeout <= 0:
        parser.error("--timeout must be positive.")
    report, report_path = build_schema_probe(args.output_dir, timeout=args.timeout)
    print(json.dumps({
        "report": str(report_path),
        "description_sha256": report["schema_description"]["sha256"],
        "products": [
            {
                "archive_area": item["archive_area"],
                "filename": item["filename"],
                "column_count": len(item["columns"]),
                "columns_sha256": item["columns_sha256"],
            }
            for item in report["products"]
        ],
        "candidate_rows_read": report["candidate_rows_read"],
        "candidate_rows_saved": report["candidate_rows_saved"],
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
