"""Inventory MAST TESS TCE archive vintages without saving mission rows.

The generated JSON contains archive URLs, HTTP metadata, product preamble
fields, and CSV column names only. It does not establish when a file first
became publicly available. Output defaults beneath the ignored data/raw tree.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urljoin, urlparse
from urllib.request import Request, urlopen

ARCHIVE_ROOT = "https://archive.stsci.edu/missions/tess/catalogs/tce/"
AREAS = {
    "current": ARCHIVE_ROOT,
    "prev_ver": urljoin(ARCHIVE_ROOT, "prev_ver/"),
    "new_versions": urljoin(ARCHIVE_ROOT, "new_versions/"),
}
DEFAULT_OUTPUT = Path("data/raw/tess_tce_archive_inventory/archive_inventory.json")
FILENAME_RE = re.compile(r"tess\d{13}-s\d{4}-s\d{4}_dvr-tcestats\.csv\Z", re.I)
HEADER_BYTES = 8192


class _AnchorParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.hrefs: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.casefold() != "a":
            return
        href = dict(attrs).get("href")
        if href:
            self.hrefs.append(href)


def parse_directory_listing(html: str, base_url: str) -> list[str]:
    """Return validated direct TCE CSV links from an archive index page."""
    parser = _AnchorParser()
    parser.feed(html)
    urls: set[str] = set()
    allowed_host = urlparse(ARCHIVE_ROOT).netloc
    for href in parser.hrefs:
        absolute = urljoin(base_url, href)
        parsed = urlparse(absolute)
        filename = parsed.path.rsplit("/", 1)[-1]
        if parsed.scheme != "https" or parsed.netloc != allowed_host:
            continue
        if not parsed.path.startswith(urlparse(ARCHIVE_ROOT).path):
            continue
        if FILENAME_RE.fullmatch(filename):
            urls.add(absolute)
    return sorted(urls)


def parse_product_prefix(prefix: bytes) -> dict[str, Any]:
    """Extract non-row TCE preamble values and the CSV header from a prefix."""
    text = prefix.decode("utf-8-sig", errors="replace")
    metadata: dict[str, str] = {}
    header_line: str | None = None
    for line in text.splitlines():
        stripped = line.strip()
        match = re.match(r"^#\s*(Mission|Search|Sectors|Created Date)\s*=\s*(.*?)\s*$", stripped, re.I)
        if match:
            metadata[match.group(1).casefold().replace(" ", "_")] = match.group(2)
        if not stripped.startswith("#") and "," in stripped:
            lowered = stripped.casefold()
            if "ticid" in lowered and "tceid" in lowered:
                header_line = stripped
                break
    if header_line is None:
        raise ValueError("TCE CSV column header was not found within the response prefix")
    columns = next(csv.reader([header_line]))
    if not columns or len(columns) != len(set(columns)):
        raise ValueError("TCE CSV header is empty or contains duplicate columns")
    return {
        "product_preamble": metadata,
        "columns": columns,
        "columns_sha256": hashlib.sha256(header_line.encode("utf-8")).hexdigest(),
    }


def _request(
    url: str,
    *,
    method: str,
    headers: dict[str, str] | None = None,
    timeout: float = 30.0,
    opener: Callable[..., Any] = urlopen,
    read_limit: int | None = HEADER_BYTES,
) -> tuple[int, dict[str, str], bytes]:
    request = Request(
        url,
        headers={"User-Agent": "THE_UNSEEN local TCE archive inventory/0.1", **(headers or {})},
        method=method,
    )
    response = opener(request, timeout=timeout)
    try:
        status = int(response.getcode())
        response_headers = {str(k).casefold(): str(v) for k, v in response.headers.items()}
        if method != "GET":
            body = b""
        elif read_limit is None:
            body = response.read()
        else:
            body = response.read(read_limit)
        return status, response_headers, body
    finally:
        response.close()


def _inventory_file(area: str, url: str, timeout: float, opener: Callable[..., Any]) -> dict[str, Any]:
    record: dict[str, Any] = {"archive_area": area, "url": url, "filename": urlparse(url).path.rsplit("/", 1)[-1]}
    try:
        status, headers, _ = _request(url, method="HEAD", timeout=timeout, opener=opener)
        record.update({
            "http_status": status,
            "content_length_bytes": int(headers["content-length"]) if headers.get("content-length", "").isdigit() else None,
            "last_modified_http": headers.get("last-modified", ""),
            "etag": headers.get("etag", ""),
            "content_type": headers.get("content-type", ""),
        })
    except Exception as exc:
        record["head_error"] = f"{type(exc).__name__}: {exc}"
    try:
        status, headers, prefix = _request(
            url,
            method="GET",
            headers={"Range": f"bytes=0-{HEADER_BYTES - 1}"},
            timeout=timeout,
            opener=opener,
        )
        record["prefix_http_status"] = status
        record["prefix_last_modified_http"] = headers.get("last-modified", "")
        record.update(parse_product_prefix(prefix))
    except Exception as exc:
        record["prefix_error"] = f"{type(exc).__name__}: {exc}"
    return record


def build_inventory(
    *,
    timeout: float = 30.0,
    observed_at: datetime | None = None,
    opener: Callable[..., Any] = urlopen,
    max_workers: int = 8,
) -> dict[str, Any]:
    """Fetch index and bounded header metadata for current and archived files."""
    observed = observed_at or datetime.now(timezone.utc)
    if observed.tzinfo is None:
        raise ValueError("observed_at must include a timezone")
    by_area: dict[str, list[str]] = {}
    for area, url in AREAS.items():
        _, _, body = _request(url, method="GET", timeout=timeout, opener=opener, read_limit=None)
        by_area[area] = parse_directory_listing(body.decode("utf-8", errors="replace"), url)

    jobs = [(area, url) for area, urls in by_area.items() for url in urls]
    with ThreadPoolExecutor(max_workers=max_workers) as pool:
        records = list(pool.map(lambda item: _inventory_file(item[0], item[1], timeout, opener), jobs))
    records.sort(key=lambda row: (row["archive_area"], row["filename"], row["url"]))
    return {
        "protocol": "metadata-only MAST TESS TCE archive inventory",
        "observed_at_utc": observed.astimezone(timezone.utc).isoformat(),
        "archive_root_url": ARCHIVE_ROOT,
        "directory_counts": {area: len(urls) for area, urls in by_area.items()},
        "record_count": len(records),
        "records": records,
        "mission_rows_saved": False,
        "availability_interpretation": (
            "This inventory records HTTP Last-Modified values and product header Created Date values as separate metadata. "
            "Neither field alone proves when a file first became publicly available or what a reviewer could access at a past decision time."
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="JSON output; default is ignored data/raw/")
    parser.add_argument("--timeout", type=float, default=30.0, help="Per-request timeout in seconds")
    parser.add_argument("--workers", type=int, default=8, help="Maximum concurrent metadata requests")
    args = parser.parse_args()
    if args.timeout <= 0 or args.workers < 1:
        parser.error("--timeout must be positive and --workers must be at least 1")
    inventory = build_inventory(timeout=args.timeout, max_workers=args.workers)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(inventory, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({
        "output": str(args.output.resolve()),
        "directory_counts": inventory["directory_counts"],
        "record_count": inventory["record_count"],
        "mission_rows_saved": inventory["mission_rows_saved"],
        "python": sys.version.split()[0],
    }, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
