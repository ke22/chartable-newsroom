"""
Chartable Newsroom MCP Server — read-only tools over the API.

Run:  python server.py
Config: CHARTABLE_API_URL env var (default: http://localhost:8000)
"""

import json
import os
from typing import Any

import httpx
from mcp.server.fastmcp import FastMCP

API_BASE = os.environ.get("CHARTABLE_API_URL", "http://localhost:8000")

mcp = FastMCP("Chartable Newsroom")


async def _get(path: str, params: dict | None = None) -> Any:
    async with httpx.AsyncClient() as client:
        resp = await client.get(f"{API_BASE}{path}", params=params, timeout=15)
        resp.raise_for_status()
        return resp.json()


@mcp.tool()
async def list_story_cards(status: str = "", limit: int = 20) -> str:
    """List story cards from the newsroom pipeline.

    Args:
        status: Filter by status (e.g. DISCOVERED, SHORTLISTED, AWAITING_EDITORIAL_REVIEW,
                APPROVED_FOR_PRODUCTION, CHART_DRAFT_READY, PUBLISHED). Leave empty for all.
        limit: Maximum number of results (default 20, max 100).
    """
    params: dict[str, Any] = {"limit": min(limit, 100)}
    if status:
        params["status"] = status.upper()
    cards = await _get("/api/v1/story-cards", params)
    if not cards:
        return "No story cards found."
    lines = [f"Found {len(cards)} story card(s):\n"]
    for c in cards:
        score = f"{c['news_relevance_score']:.0%}" if c.get("news_relevance_score") else "—"
        lines.append(
            f"• [{c['status']}] {c['title']}\n"
            f"  ID: {c['id']}\n"
            f"  Question: {c.get('story_question') or '—'}\n"
            f"  Relevance: {score}  Discovered: {c['discovered_at'][:10]}\n"
        )
    return "\n".join(lines)


@mcp.tool()
async def get_story_card(story_card_id: str) -> str:
    """Get full details of a single story card including numeric claims and entities.

    Args:
        story_card_id: UUID of the story card.
    """
    card = await _get(f"/api/v1/story-cards/{story_card_id}")
    claims = card.get("numeric_claims") or []
    claim_text = "\n".join(
        f"  • {c.get('value')} {c.get('unit')} — {c.get('context')}" for c in claims
    ) or "  (none)"
    entities = card.get("entities") or []
    entity_text = ", ".join(
        f"{e.get('name')} ({e.get('type')})" for e in entities
    ) or "—"
    return (
        f"Title: {card['title']}\n"
        f"Status: {card['status']}\n"
        f"Story question: {card.get('story_question') or '—'}\n"
        f"Summary: {card.get('summary') or '—'}\n"
        f"Discovered: {card['discovered_at'][:10]}\n"
        f"Relevance score: {card.get('news_relevance_score') or '—'}\n"
        f"\nNumeric claims:\n{claim_text}\n"
        f"\nEntities: {entity_text}\n"
    )


@mcp.tool()
async def get_story_audit_trail(story_card_id: str) -> str:
    """Get the full audit trail for a story card — every state transition and agent action.

    Args:
        story_card_id: UUID of the story card.
    """
    events = await _get(f"/api/v1/entities/story_card/{story_card_id}/provenance")
    if not events:
        return "No audit events found for this story card."
    lines = [f"Audit trail ({len(events)} events):\n"]
    for e in events:
        actor = e.get("actor_id") or e.get("actor_type") or "system"
        payload = e.get("payload_json") or {}
        detail = json.dumps(payload) if payload else ""
        lines.append(
            f"  {e['created_at'][:19]}  [{actor}]  {e['event_type']}"
            + (f"\n    {detail}" if detail else "")
        )
    return "\n".join(lines)


@mcp.tool()
async def list_datasets(limit: int = 10) -> str:
    """List datasets that have been imported into the system.

    Args:
        limit: Maximum number of results (default 10).
    """
    datasets = await _get("/api/v1/datasets", {"limit": min(limit, 50)})
    if not datasets:
        return "No datasets found."
    lines = [f"Found {len(datasets)} dataset(s):\n"]
    for d in datasets:
        lines.append(
            f"• {d['name']}\n"
            f"  ID: {d['id']}\n"
            f"  Source: {d.get('canonical_source_url') or '—'}\n"
        )
    return "\n".join(lines)


@mcp.tool()
async def get_pipeline_summary() -> str:
    """Get a high-level summary of the editorial pipeline — counts per status bucket."""
    all_cards = await _get("/api/v1/story-cards", {"limit": 500})
    if not all_cards:
        return "Pipeline is empty."

    buckets: dict[str, int] = {}
    for c in all_cards:
        buckets[c["status"]] = buckets.get(c["status"], 0) + 1

    STATUS_ORDER = [
        "DISCOVERED", "ENRICHED", "QUALIFICATION_PENDING", "QUALIFIED", "SHORTLISTED",
        "AWAITING_EDITORIAL_REVIEW", "APPROVED_FOR_PRODUCTION", "DATA_COLLECTION_IN_PROGRESS",
        "DATA_READY", "CHART_DRAFT_READY", "AWAITING_PUBLISH_APPROVAL", "PUBLISHED",
        "REJECTED", "STALE", "CORRECTION_PENDING", "DATA_QA_FAILED", "BLOCKED_FOR_MISSING_DATA",
    ]
    lines = [f"Pipeline summary ({len(all_cards)} total stories):\n"]
    for status in STATUS_ORDER:
        count = buckets.pop(status, 0)
        if count:
            lines.append(f"  {status:<38} {count}")
    for status, count in buckets.items():
        lines.append(f"  {status:<38} {count}")
    return "\n".join(lines)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
