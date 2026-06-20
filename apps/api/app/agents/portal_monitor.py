"""
Portal Monitor (C) — polls the portal registry for dataset updates.

For each registry entry, fetches the current dataset and compares it against
the most recent DatasetSignal. Inserts a new signal if the dataset changed.

Registry is shared with data_validation_agent — imported from portal_registry.py.
"""

import json
import logging
from typing import TYPE_CHECKING

import httpx

from app.config.portal_registry import PORTAL_REGISTRY, PortalEntry
from app.agents.data_validation_agent import _fetch_and_parse

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)


async def _get_latest_signal(db: "AsyncSession", portal_key: str) -> dict | None:
    """Return the most recent DatasetSignal for this portal_key, or None."""
    from sqlalchemy import text

    result = await db.execute(
        text("""
            SELECT * FROM dataset_signals
            WHERE portal_key = :portal_key
            ORDER BY detected_at DESC
            LIMIT 1
        """),
        {"portal_key": portal_key},
    )
    row = result.mappings().first()
    return dict(row) if row else None


def _has_changed(new_summary: dict, prev_signal: dict | None) -> bool:
    """Return True if the dataset has materially changed vs the previous signal."""
    if prev_signal is None:
        return True
    prev_summary = prev_signal.get("dataset_summary") or {}
    new_row_count = new_summary.get("row_count")
    prev_row_count = prev_summary.get("row_count")
    if new_row_count != prev_row_count:
        return True
    new_time = new_summary.get("time_range")
    prev_time = prev_summary.get("time_range")
    if new_time and new_time != prev_time:
        return True
    return False


async def run_portal_monitor(
    db: "AsyncSession",
    registry: dict = PORTAL_REGISTRY,
) -> dict:
    """
    Iterate every registry entry, fetch its dataset, insert a DatasetSignal if changed.
    Returns { checked: N, new_signals: N, errors: N }.
    """
    from sqlalchemy import text

    checked = 0
    new_signals = 0
    errors = 0

    # verify=False: Taiwan gov certs often lack Subject Key Identifier extension
    async with httpx.AsyncClient(
        headers={"User-Agent": "ChartableNewsroom-PortalMonitor/1.0"},
        timeout=20,
        verify=False,
    ) as client:
        for portal_key, entry in registry.items():
            checked += 1
            try:
                fetch_url = entry.dataset_url or entry.base_url
                source_url, summary = await _fetch_and_parse(client, fetch_url, entry)
                if not summary:
                    logger.warning("portal_monitor: no parseable dataset from %s (%s)", portal_key, entry.base_url)
                    errors += 1
                    continue

                summary["source_agency"] = entry.agency
                prev_signal = await _get_latest_signal(db, portal_key)

                if not _has_changed(summary, prev_signal):
                    continue

                await db.execute(
                    text("""
                        INSERT INTO dataset_signals
                            (portal_key, dataset_title, source_url, dataset_summary)
                        VALUES
                            (:portal_key, :dataset_title, :source_url, CAST(:dataset_summary AS jsonb))
                        ON CONFLICT (portal_key, source_url) DO NOTHING
                    """),
                    {
                        "portal_key": portal_key,
                        "dataset_title": entry.agency,
                        "source_url": source_url or entry.base_url,
                        "dataset_summary": json.dumps(summary),
                    },
                )
                new_signals += 1
                logger.info("portal_monitor: new signal for %s (rows=%s)", portal_key, summary.get("row_count"))

            except Exception as exc:
                logger.warning("portal_monitor: error for %s: %s", portal_key, exc)
                errors += 1

    await db.commit()
    return {"checked": checked, "new_signals": new_signals, "errors": errors}
