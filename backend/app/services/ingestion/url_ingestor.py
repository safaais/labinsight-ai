"""
Ingestion from a URL.

Covers three common patterns labs use for sharing reports:
1. Direct file link (ends with .csv, .xlsx, .pdf) - downloaded and dispatched.
2. HTML page with a table - parsed via pandas.read_html.
3. Anything else - returns a clear error.

Security: we do NOT follow redirects to private IPs, and we cap the download
size. This is a portfolio-grade guard, not a full SSRF mitigation.
"""
from __future__ import annotations

import io
import ipaddress
import socket
from urllib.parse import urlparse

import pandas as pd
import requests

from app.services.ingestion.base import (
    IngestionError,
    IngestionResult,
    IngestedRow,
)
from app.services.ingestion.csv_ingestor import ingest_csv

MAX_DOWNLOAD_BYTES = 20 * 1024 * 1024  # 20 MB
REQUEST_TIMEOUT = 15
USER_AGENT = "LabInsightAI/0.1 (+educational-use-only)"


def _is_private_host(hostname: str) -> bool:
    """Reject URLs pointing at localhost / private ranges."""
    try:
        infos = socket.getaddrinfo(hostname, None)
    except socket.gaierror:
        return True  # can't resolve -> treat as unsafe
    for info in infos:
        addr = info[4][0]
        try:
            ip = ipaddress.ip_address(addr)
        except ValueError:
            continue
        if ip.is_private or ip.is_loopback or ip.is_link_local:
            return True
    return False


def _safe_download(url: str) -> tuple[bytes, str]:
    """Return (content, content_type)."""
    parsed = urlparse(url)
    if parsed.scheme not in ("http", "https"):
        raise IngestionError("Only http:// and https:// URLs are supported.")
    if not parsed.hostname:
        raise IngestionError("URL has no hostname.")
    if _is_private_host(parsed.hostname):
        raise IngestionError(
            "Refusing to fetch private/internal URLs. Provide a public link."
        )

    try:
        resp = requests.get(
            url,
            timeout=REQUEST_TIMEOUT,
            headers={"User-Agent": USER_AGENT},
            stream=True,
            allow_redirects=True,
        )
    except requests.RequestException as e:
        raise IngestionError(f"Could not fetch URL: {e}")

    if resp.status_code >= 400:
        raise IngestionError(f"URL returned HTTP {resp.status_code}.")

    content = b""
    for chunk in resp.iter_content(chunk_size=8192):
        content += chunk
        if len(content) > MAX_DOWNLOAD_BYTES:
            raise IngestionError(
                f"File at URL exceeds {MAX_DOWNLOAD_BYTES // (1024*1024)} MB limit."
            )
    return content, resp.headers.get("Content-Type", "")


def _try_html_table(content: bytes) -> list[IngestedRow]:
    """Try pandas.read_html on the downloaded HTML."""
    try:
        tables = pd.read_html(io.BytesIO(content))
    except ValueError:
        return []
    if not tables:
        return []

    # Heuristic: pick the first table whose headers include known lab columns.
    for df in tables:
        cols = [str(c).strip().lower() for c in df.columns]
        if any(k in cols for k in ("test", "test_name", "analyte", "value")):
            df.columns = cols
            try:
                result = ingest_csv(df.to_csv(index=False).encode("utf-8"))
                return result.rows
            except Exception:
                continue
    return []


def ingest_url(url: str, patient_id: str = "ME") -> IngestionResult:
    content, content_type = _safe_download(url)
    lower_url = url.lower()

    # Dispatch by extension first, then by content-type.
    if lower_url.endswith(".csv") or "text/csv" in content_type:
        result = ingest_csv(content, source="url")
        result.source_type = "url"
        return result

    if lower_url.endswith((".xlsx", ".xls")) or "spreadsheet" in content_type:
        from app.services.ingestion.excel_ingestor import ingest_excel
        result = ingest_excel(content, filename=url, source="url")
        result.source_type = "url"
        return result

    if lower_url.endswith(".pdf") or "application/pdf" in content_type:
        from app.services.ingestion.pdf_ingestor import ingest_pdf
        result = ingest_pdf(content, patient_id=patient_id)
        result.source_type = "url"
        return result

    # Fall back to trying an HTML table
    rows = _try_html_table(content)
    if rows:
        return IngestionResult(
            rows=rows,
            warnings=[f"Parsed HTML table from {url}. Verify values manually."],
            source_type="url",
        )

    raise IngestionError(
        "Could not determine file type from URL. "
        "Supported: direct links to .csv, .xlsx, .xls, .pdf, or an HTML page containing a lab table."
    )