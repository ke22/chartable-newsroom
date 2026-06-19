from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel

# Chart types ported from live-chart's ALTERNATIVE_CHART_PRIORITY
CHART_TYPE_PRIORITY = [
    "line", "bar", "area", "treemap", "slope", "choropleth_map",
    "scatter", "stacked_bar", "dot_plot", "histogram", "grouped_bar",
    "percent_stacked_bar", "pie", "number_card",
]


def alternative_charts_for(recommended: str, n: int = 4) -> list[str]:
    return [t for t in CHART_TYPE_PRIORITY if t != recommended][:n]


class ChartBriefCreate(BaseModel):
    story_card_id: UUID
    dataset_version_id: UUID | None = None
    core_question: str
    reader_takeaway: str | None = None
    primary_chart_type: str
    alternative_chart_types: list[str] = []
    editorial_angle: str | None = None
    notes: str | None = None
    risk_note: str | None = None


class ChartBriefRead(ChartBriefCreate):
    id: UUID
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class VegaLiteSpec(BaseModel):
    """Declarative Vega-Lite specification. The renderer validates this before rendering."""
    schema_url: str = "https://vega.github.io/schema/vega-lite/v5.json"
    description: str | None = None
    data: dict[str, Any]
    mark: str | dict[str, Any]
    encoding: dict[str, Any]
    title: str | None = None
    width: int | str = "container"
    height: int = 300


class ChartSpecCreate(BaseModel):
    chart_brief_id: UUID
    renderer_type: str = "vega-lite"
    spec_json: dict[str, Any]          # Vega-Lite JSON
    design_token_version: str | None = None
    title: str
    subtitle: str | None = None
    source_note: str
    methodology_note: str | None = None
    alt_text: str | None = None


class ChartSpecRead(ChartSpecCreate):
    id: UUID
    status: str
    created_at: datetime

    model_config = {"from_attributes": True}


class ChartabilityAssessment(BaseModel):
    data_availability: int = 0        # 0–100
    source_credibility: int = 0
    reproducibility: int = 0
    news_relevance: int = 0
    reader_relevance: int = 0
    visual_story_potential: int = 0
    risk_level: str = "medium"        # low | medium | high
    composite_score: float = 0.0
    recommended_chart_type: str = "bar"
    alternative_chart_types: list[str] = []
    reasoning: str = ""
    penalties: list[str] = []
