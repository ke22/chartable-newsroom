"""
Shortlist Auditor — adversarial quality gate for SHORTLISTED stories.

Pattern inspired by:
  - Tekton: independent parallel validators, each in own context
  - Sim Francisco: dedicated adversarial agent whose default is REJECT

For every SHORTLISTED story, a skeptical sub-agent tries to find reasons
to reject it on three dimensions:
  1. Chartability — is this a data story or political/diplomatic narrative?
  2. Taiwan mechanism — is the named pathway real and specific?
  3. Editorial value — would CNA publish a chart answering this question?

A story survives only if it passes ≥2 of 3 checks.
"""

import asyncio
from typing import Any

from app.agents.base import AIProvider, build_provider

_SYSTEM = """You are an adversarial editorial auditor at CNA Taiwan.
Your default position is REJECT. Only recommend KEEP if the evidence is clear.
Return ONLY valid JSON — no markdown, no explanation outside the JSON."""


def _build_audit_prompt(card: dict[str, Any]) -> str:
    claims = card.get("numeric_claims") or []
    obs_text = ""
    for i, o in enumerate(claims[:5]):
        metric = o.get("metric") or o.get("context") or ""
        entity = o.get("entity") or ""
        val = o.get("value", "")
        span = o.get("evidence_span") or o.get("context") or ""
        obs_text += f"  {i+1}. {metric} | entity={entity} | value={val} | quote=\"{span[:80]}\"\n"

    score = card.get("news_relevance_score")
    score_str = f"{round((score or 0) * 100)}/100" if score is not None else "unknown"

    # Dataset summary from B agent (if available)
    ds = card.get("_dataset_summary")
    dataset_section = ""
    if ds:
        row_count = ds.get("row_count", "unknown")
        col_names = ", ".join(ds.get("column_names", [])[:10]) or "unknown"
        time_range = ds.get("time_range") or "unknown"
        agency = ds.get("source_agency", "")
        dataset_section = (
            f"\nDataset confirmed by data validation agent:\n"
            f"  Agency: {agency}\n"
            f"  Dataset has {row_count} rows, columns: {col_names}\n"
            f"  Time range: {time_range}\n"
        )

    return f"""Adversarially audit this SHORTLISTED story. Default is REJECT.

Title: {card.get("title", "")}
Story question: {card.get("story_question") or "none"}
Summary: {(card.get("summary") or "")[:400]}
AI relevance score: {score_str}
Observations ({len(claims)} total):
{obs_text or "  (none)"}
{dataset_section}
Assess on exactly three dimensions. For each, verdict is "pass" or "fail".

Dimension 1 — CHARTABILITY
  pass: observations (or the confirmed dataset above) form a comparable structure
        (trend/comparison/ranking/before-after) that a chart could show.
        If a dataset is confirmed with N rows and chartable column names, lean strongly toward pass.
  fail: story is primarily political/diplomatic/qualitative; numbers are incidental
        (e.g. years of cooperation, a single isolated count, a quote with one number).

Dimension 2 — TAIWAN MECHANISM
  pass: Taiwan IS the subject of the data — Taiwan's own statistics, rankings, or policies
        (勞動部/主計總處/交通部/行政院/農業部/金管會/央行 data → always pass).
        Taiwan appears in the dataset itself (e.g. Taiwan's rank in a global index → pass).
        A foreign policy story that reports the actual Taiwan-specific rate or impact → pass.
  fail: Taiwan is only mentioned as "may be affected by global trends";
        UK/EU/US domestic data with no Taiwan numbers; vague "global economy affects Taiwan";
        story is about a foreign country and Taiwan is not in the dataset at all.

Dimension 3 — EDITORIAL VALUE
  pass: a CNA data journalist could produce a publishable chart from this.
        The story question is specific and answerable with real data.
  fail: the story question is too broad, too political, or asks something
        that cannot be answered with a chart (e.g. "what is the impact?",
        "how does X affect Y in general?").

Return this exact JSON:
{{
  "chartability": {{
    "verdict": "pass"|"fail",
    "reason": "<one sentence>"
  }},
  "taiwan_mechanism": {{
    "verdict": "pass"|"fail",
    "reason": "<one sentence — name the specific channel or explain why it is absent>"
  }},
  "editorial_value": {{
    "verdict": "pass"|"fail",
    "reason": "<one sentence>"
  }},
  "overall": "keep"|"reject",
  "override_reason": "<only if overall contradicts the 2-of-3 rule — otherwise empty string>"
}}

overall MUST be "keep" if ≥2 dimensions pass, "reject" if ≥2 fail.
Do not override without a compelling reason."""


async def audit_one(
    card: dict[str, Any],
    provider: AIProvider,
) -> dict[str, Any]:
    card_id = str(card.get("id", ""))
    try:
        result = await provider.complete_json(_SYSTEM, _build_audit_prompt(card))
        passes = sum(
            1 for dim in ("chartability", "taiwan_mechanism", "editorial_value")
            if result.get(dim, {}).get("verdict") == "pass"
        )
        return {
            "id": card_id,
            "title": card.get("title", ""),
            "verdict": result.get("overall", "reject"),
            "passes": passes,
            "chartability": result.get("chartability", {}),
            "taiwan_mechanism": result.get("taiwan_mechanism", {}),
            "editorial_value": result.get("editorial_value", {}),
            "override_reason": result.get("override_reason", ""),
        }
    except Exception as e:
        return {
            "id": card_id,
            "title": card.get("title", ""),
            "verdict": "error",
            "passes": 0,
            "error": str(e),
        }


async def audit_shortlist(
    cards: list[dict[str, Any]],
    provider: AIProvider | None = None,
) -> list[dict[str, Any]]:
    """Run adversarial audit in parallel across all shortlisted stories."""
    if provider is None:
        provider = build_provider()
    results = await asyncio.gather(*[audit_one(c, provider) for c in cards])
    return list(results)
