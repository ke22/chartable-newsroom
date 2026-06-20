"""
Data Validation Agent (B) — confirms a structured dataset exists before shortlisting.

Three-level search:
  Level 1: portal registry lookup → fetch canonical dataset URL
  Level 2: domain-restricted gov.tw search (fallback for direct-Taiwan stories)
  Level 3: human-provided URL (surfaces as DATA_SEARCHING; UI handles level 3)

Returns a DataValidationResult for every story card without raising.
"""

import asyncio
import io
import logging
from dataclasses import dataclass, field

import httpx

from app.agents.dimension_matcher import best_match
from app.config.portal_registry import PORTAL_REGISTRY, PortalEntry, lookup_by_text

logger = logging.getLogger(__name__)

# ── Data status constants ─────────────────────────────────────────────────────

DATA_VALIDATED = "DATA_VALIDATED"
DATA_PARTIAL = "DATA_PARTIAL"
DATA_SEARCHING = "DATA_SEARCHING"
DATA_UNUSABLE = "DATA_UNUSABLE"
DATA_UNKNOWN = "DATA_UNKNOWN"


@dataclass
class DataValidationResult:
    data_status: str
    data_source_url: str | None = None
    dataset_summary: dict | None = None


# ── Dataset parsing helpers ───────────────────────────────────────────────────

def _parse_csv(content: bytes) -> dict | None:
    """Parse CSV bytes → summary dict, or None on failure."""
    try:
        import csv

        text = content.decode("utf-8-sig", errors="replace")
        reader = csv.DictReader(io.StringIO(text))
        rows = list(reader)
        if not rows:
            return None
        col_names = list(rows[0].keys())
        return {
            "row_count": len(rows),
            "column_names": col_names,
            "time_range": None,
        }
    except Exception:
        return None


def _parse_excel(content: bytes) -> dict | None:
    """Parse Excel bytes → summary dict, or None on failure."""
    try:
        import openpyxl

        wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=True)
        ws = wb.active
        rows = list(ws.iter_rows(values_only=True))
        if not rows:
            return None
        header = [str(c) if c is not None else "" for c in rows[0]]
        data_rows = [r for r in rows[1:] if any(c is not None for c in r)]
        return {
            "row_count": len(data_rows),
            "column_names": header,
            "time_range": None,
        }
    except Exception:
        return None


def _parse_ods(content: bytes) -> dict | None:
    """Parse ODS bytes → summary dict, or None on failure."""
    try:
        import zipfile
        import xml.etree.ElementTree as ET

        ns = {
            "table": "urn:oasis:names:tc:opendocument:xmlns:table:1.0",
            "text": "urn:oasis:names:tc:opendocument:xmlns:text:1.0",
        }

        def cell_text(cell: ET.Element) -> str:
            return " ".join(
                p.text for p in cell.findall(".//text:p", ns) if p.text
            ).strip()

        with zipfile.ZipFile(io.BytesIO(content)) as z:
            root = ET.fromstring(z.read("content.xml").decode("utf-8"))

        sheets = root.findall(".//table:table", ns)
        if not sheets:
            return None
        ws = sheets[0]
        all_rows = ws.findall("table:table-row", ns)
        if not all_rows:
            return None

        # Use all non-empty text from the first 6 rows as column metadata
        header_texts: list[str] = []
        for row in all_rows[:6]:
            for cell in row.findall("table:table-cell", ns):
                txt = cell_text(cell)
                if txt:
                    header_texts.append(txt)

        data_row_count = max(len(all_rows) - 6, 0)
        time_range = next(
            (t for t in header_texts if "年" in t and any(c.isdigit() for c in t)),
            None,
        )
        return {
            "row_count": data_row_count,
            "column_names": header_texts,
            "time_range": time_range,
        }
    except Exception:
        return None


def _parse_json(content: bytes) -> dict | None:
    """Parse JSON array bytes → summary dict, or None on failure."""
    try:
        import json

        data = json.loads(content)
        if isinstance(data, list) and data:
            col_names = list(data[0].keys()) if isinstance(data[0], dict) else []
            return {
                "row_count": len(data),
                "column_names": col_names,
                "time_range": None,
            }
        return None
    except Exception:
        return None


def _validate_summary(
    summary: dict,
    entry: PortalEntry,
    required_columns: list[str],
) -> str:
    """Return DATA_VALIDATED, DATA_PARTIAL based on row count and column presence."""
    row_count = summary.get("row_count", 0)
    col_names = [c.lower() for c in summary.get("column_names", [])]
    has_required = any(
        req.lower() in col or col in req.lower()
        for req in required_columns
        for col in col_names
    )
    if row_count >= 5 and has_required:
        return DATA_VALIDATED
    return DATA_PARTIAL


async def _fetch_and_parse(
    client: httpx.AsyncClient,
    url: str,
    entry: PortalEntry | None,
) -> tuple[str | None, dict | None]:
    """
    Fetch a URL and attempt to parse as CSV/Excel/JSON.
    Returns (data_source_url, dataset_summary) or (None, None) on failure.
    """
    try:
        resp = await client.get(url, timeout=15, follow_redirects=True)
        resp.raise_for_status()
        content_type = resp.headers.get("content-type", "").lower()
        content = resp.content

        summary = None
        if "csv" in content_type or url.endswith(".csv"):
            summary = _parse_csv(content)
        elif "opendocument" in content_type or url.endswith(".ods"):
            summary = _parse_ods(content)
        elif "excel" in content_type or "spreadsheet" in content_type or url.endswith((".xlsx", ".xls")):
            summary = _parse_excel(content)
        elif "json" in content_type or url.endswith(".json"):
            summary = _parse_json(content)
        else:
            # Try all parsers in order
            summary = (
                _parse_csv(content)
                or _parse_ods(content)
                or _parse_excel(content)
                or _parse_json(content)
            )

        if summary:
            return url, summary
        return None, None
    except Exception as exc:
        logger.debug("fetch/parse failed for %s: %s", url, exc)
        return None, None


# ── Level 2: domain-restricted search ────────────────────────────────────────

async def _level2_search(
    client: httpx.AsyncClient,
    card: dict,
) -> tuple[str | None, dict | None]:
    """
    Search site:gov.tw for a dataset matching the card title.
    Returns (source_url, dataset_summary) or (None, None).
    """
    import urllib.parse

    title = card.get("title", "")
    query = f"{title} site:gov.tw"
    params = urllib.parse.urlencode({"q": query, "format": "json", "num": 5})
    search_url = f"https://duckduckgo.com/html/?{params}"

    try:
        resp = await client.get(search_url, timeout=15, headers={"User-Agent": "Mozilla/5.0"})
        if resp.status_code != 200:
            return None, None

        # Parse result URLs from HTML (DuckDuckGo HTML search)
        import re
        urls = re.findall(r'href="(https?://[^"]*\.gov\.tw[^"]*\.(?:csv|xlsx|xls|json))"', resp.text)
        if not urls:
            return None, None

        for result_url in urls[:3]:
            source_url, summary = await _fetch_and_parse(client, result_url, None)
            if summary:
                return source_url, summary
    except Exception as exc:
        logger.debug("level2 search failed: %s", exc)
    return None, None


# ── Main validation function ──────────────────────────────────────────────────

async def validate_story_data(
    card: dict,
    registry: dict = PORTAL_REGISTRY,
) -> DataValidationResult:
    """
    Validate that a structured dataset exists for this story card.

    Level 1: registry match → fetch canonical URL
    Level 2: domain-restricted gov.tw search (direct Taiwan stories only)
    Level 3: DATA_SEARCHING (journalist provides URL via UI)

    Never raises — all errors are expressed as DATA_UNUSABLE or DATA_SEARCHING.
    """
    try:
        text = f"{card.get('title', '')} {card.get('summary') or ''}"

        # verify=False: Taiwan gov certs often lack Subject Key Identifier extension
        async with httpx.AsyncClient(
            headers={"User-Agent": "ChartableNewsroom-DataValidator/1.0"},
            timeout=20,
            verify=False,
        ) as client:
            # ── Level 1a: dimension matcher (story_dimensions → DatasetEntry) ─
            story_dims = card.get("story_dimensions") or {}
            matched = best_match(story_dims, registry)
            if matched:
                dataset_entry, _score = matched
                # Find parent PortalEntry for base_url fallback and agency name
                parent_entry = next(
                    (e for e in registry.values() if dataset_entry in e.datasets),
                    None,
                )
                fetch_url = dataset_entry.dataset_url or (
                    parent_entry.base_url if parent_entry else None
                )
                if fetch_url:
                    source_url, summary = await _fetch_and_parse(client, fetch_url, parent_entry)
                    if summary:
                        status = _validate_summary(
                            summary,
                            parent_entry,
                            dataset_entry.schema_hint.required_columns,
                        )
                        summary["source_agency"] = parent_entry.agency if parent_entry else ""
                        return DataValidationResult(
                            data_status=status,
                            data_source_url=source_url,
                            dataset_summary=summary,
                        )
                    return DataValidationResult(data_status=DATA_UNUSABLE, data_source_url=fetch_url)

            # ── Level 1b: fallback to text-pattern lookup ─────────────────────
            entry = lookup_by_text(text)
            if entry:
                fetch_url = entry.dataset_url or entry.base_url
                source_url, summary = await _fetch_and_parse(client, fetch_url, entry)
                if summary:
                    status = _validate_summary(
                        summary,
                        entry,
                        entry.schema_hint.required_columns,
                    )
                    summary["source_agency"] = entry.agency
                    return DataValidationResult(
                        data_status=status,
                        data_source_url=source_url,
                        dataset_summary=summary,
                    )
                # Fetch succeeded but parse failed → unusable
                return DataValidationResult(data_status=DATA_UNUSABLE, data_source_url=fetch_url)

            # ── Level 2: domain-restricted search ────────────────────────────
            if card.get("taiwan_relevance") == "direct":
                source_url, summary = await _level2_search(client, card)
                if summary:
                    # Validate time_range before promoting
                    import datetime
                    current_year = datetime.date.today().year
                    time_range = summary.get("time_range")
                    if time_range:
                        years_in_range = [
                            int(y) for y in __import__("re").findall(r"\d{4}", str(time_range))
                        ]
                        if years_in_range and not any(
                            abs(y - current_year) <= 1 for y in years_in_range
                        ):
                            summary["time_range_stale"] = True
                            return DataValidationResult(
                                data_status=DATA_PARTIAL,
                                data_source_url=source_url,
                                dataset_summary=summary,
                            )
                    return DataValidationResult(
                        data_status=DATA_VALIDATED,
                        data_source_url=source_url,
                        dataset_summary=summary,
                    )

        # Level 3: no data found → DATA_SEARCHING (journalist provides URL)
        return DataValidationResult(data_status=DATA_SEARCHING)

    except Exception as exc:
        logger.warning("validate_story_data unexpected error: %s", exc)
        return DataValidationResult(data_status=DATA_SEARCHING)
