"""
Dimension Matcher — pure-Python semantic matching between story_dimensions and DatasetEntry.

Uses substring-containment recall (against the story's own keyword count) on
normalized keyword lists, with fixed weights: metric=0.5, scope=0.2, geo=0.1, time_period=0.2.
A metric containment score of 0.0 hard-gates the entry's total score to 0.0 — a
dataset with zero metric overlap can never win regardless of scope/geo/time_period.

Returns None when best score < MIN_SCORE (0.15), meaning no confident match.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.config.portal_registry import DatasetEntry, PortalEntry

MIN_SCORE: float = 0.15

# Traditional Chinese variant pair observed in real LLM output vs registry keywords.
_VARIANT_MAP = str.maketrans({"台": "臺"})


def _normalize(s: str) -> str:
    """Canonicalize Traditional Chinese variant characters (台 -> 臺) for comparison."""
    return s.translate(_VARIANT_MAP)


def _containment_score(story_keywords: list[str], entry_keywords: list[str]) -> float:
    """
    Recall of story_keywords found (via substring containment, after normalization)
    in entry_keywords. Returns 0.0 when story_keywords is empty.
    """
    if not story_keywords:
        return 0.0
    normalized_entry = [_normalize(k) for k in entry_keywords]
    matched = 0
    for kw in story_keywords:
        norm_kw = _normalize(kw)
        if any(norm_kw in ek or ek in norm_kw for ek in normalized_entry):
            matched += 1
    return matched / len(story_keywords)


def _score_entry(story_dims: dict, entry: "DatasetEntry") -> float:
    """
    Score a DatasetEntry against story_dims using containment recall + time_period match.

    story_dims shape: {"metric": list[str], "scope": list[str], "geo": list[str], "time_period": str}
    A metric_score of 0.0 hard-gates the total to 0.0 — scope/geo/time_period are not evaluated.
    """
    metric_score = _containment_score(story_dims.get("metric") or [], entry.metric)
    if metric_score == 0.0:
        return 0.0

    scope_score = _containment_score(story_dims.get("scope") or [], entry.scope)
    geo_score   = _containment_score(story_dims.get("geo")   or [], entry.geo)
    time_match  = 1.0 if (
        story_dims.get("time_period") and
        story_dims["time_period"] == entry.time_period
    ) else 0.0

    return (
        metric_score * 0.5
        + scope_score * 0.2
        + geo_score   * 0.1
        + time_match  * 0.2
    )


def best_match(
    story_dims: dict,
    registry: "dict[str, PortalEntry]",
) -> "tuple[DatasetEntry, float] | None":
    """
    Score every DatasetEntry in the registry against story_dims.
    Returns (best_entry, score) when score >= MIN_SCORE, else None.
    """
    best: tuple[DatasetEntry, float] | None = None

    for entry in registry.values():
        for dataset in entry.datasets:
            score = _score_entry(story_dims, dataset)
            if score >= MIN_SCORE:
                if best is None or score > best[1]:
                    best = (dataset, score)

    return best
