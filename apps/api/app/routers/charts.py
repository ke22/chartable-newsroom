import json
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.chart_agent import generate_chart_spec
from app.database import get_db
from app.schemas.chart import ChartBriefCreate, ChartBriefRead, ChartSpecCreate, ChartSpecRead
from app.services import audit_service

router = APIRouter(prefix="/api/v1", tags=["charts"])


@router.post("/chart-briefs", response_model=ChartBriefRead, status_code=201)
async def create_chart_brief(body: ChartBriefCreate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        text("""
            INSERT INTO chart_briefs
                (story_card_id, dataset_version_id, core_question, reader_takeaway,
                 primary_chart_type, alternative_chart_types, editorial_angle, notes, risk_note)
            VALUES
                (:story_card_id, :dataset_version_id, :core_question, :reader_takeaway,
                 :primary_chart_type, CAST(:alt_types AS text[]), :editorial_angle, :notes, :risk_note)
            RETURNING *
        """),
        {
            **body.model_dump(exclude={"alternative_chart_types"}),
            "story_card_id": str(body.story_card_id),
            "dataset_version_id": str(body.dataset_version_id) if body.dataset_version_id else None,
            "alt_types": "{" + ",".join(body.alternative_chart_types) + "}",
        },
    )
    brief = ChartBriefRead.model_validate(dict(result.mappings().one()))
    await audit_service.record(db, "chart_brief", brief.id, "chart_brief_created",
                               {"story_card_id": str(body.story_card_id)})
    await db.commit()
    return brief


@router.post("/chart-specs", response_model=ChartSpecRead, status_code=201)
async def create_chart_spec(body: ChartSpecCreate, db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        text("""
            INSERT INTO chart_specs
                (chart_brief_id, renderer_type, spec_json, design_token_version,
                 title, subtitle, source_note, methodology_note, alt_text)
            VALUES
                (:chart_brief_id, :renderer_type, CAST(:spec_json AS jsonb), :design_token_version,
                 :title, :subtitle, :source_note, :methodology_note, :alt_text)
            RETURNING *
        """),
        {
            **body.model_dump(exclude={"spec_json"}),
            "chart_brief_id": str(body.chart_brief_id),
            "spec_json": json.dumps(body.spec_json),
        },
    )
    spec = ChartSpecRead.model_validate(dict(result.mappings().one()))
    await audit_service.record(db, "chart_spec", spec.id, "chart_spec_created")
    await db.commit()
    return spec


@router.get("/chart-specs/{spec_id}/preview")
async def get_chart_preview(spec_id: UUID, db: AsyncSession = Depends(get_db)):
    """Render chart spec to SVG via vl-convert (Vega-Lite → SVG server-side)."""
    result = await db.execute(
        text("SELECT * FROM chart_specs WHERE id = :id"), {"id": str(spec_id)}
    )
    row = result.mappings().one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Chart spec not found")

    try:
        import vl_convert as vlc  # type: ignore[import-untyped]
        svg = vlc.vegalite_to_svg(json.dumps(dict(row)["spec_json"]))
        return Response(content=svg, media_type="image/svg+xml")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Render failed: {e}") from e


@router.post("/chart-specs/{spec_id}/approve", response_model=ChartSpecRead)
async def approve_chart_spec(spec_id: UUID, reviewer_id: str = "anonymous",
                              db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        text("UPDATE chart_specs SET status = 'approved' WHERE id = :id RETURNING *"),
        {"id": str(spec_id)},
    )
    row = result.mappings().one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Chart spec not found")
    await db.execute(
        text("""
            INSERT INTO approvals (entity_type, entity_id, approval_stage, decision, reviewer_id)
            VALUES ('chart_spec', :id, 'chart_preview', 'APPROVED', :reviewer)
        """),
        {"id": str(spec_id), "reviewer": reviewer_id},
    )
    spec = ChartSpecRead.model_validate(dict(row))
    await audit_service.record(db, "chart_spec", spec_id, "chart_spec_approved",
                               actor_type="human", actor_id=reviewer_id)
    await db.commit()
    return spec


@router.post("/chart-specs/{spec_id}/request-revision", response_model=ChartSpecRead)
async def request_revision(spec_id: UUID, comment: str = "", reviewer_id: str = "anonymous",
                            db: AsyncSession = Depends(get_db)):
    result = await db.execute(
        text("UPDATE chart_specs SET status = 'revision_requested' WHERE id = :id RETURNING *"),
        {"id": str(spec_id)},
    )
    row = result.mappings().one_or_none()
    if not row:
        raise HTTPException(status_code=404, detail="Chart spec not found")
    await db.execute(
        text("""
            INSERT INTO approvals (entity_type, entity_id, approval_stage, decision, reviewer_id, comment)
            VALUES ('chart_spec', :id, 'chart_preview', 'REVISION_REQUESTED', :reviewer, :comment)
        """),
        {"id": str(spec_id), "reviewer": reviewer_id, "comment": comment},
    )
    await audit_service.record(db, "chart_spec", spec_id, "revision_requested",
                               {"comment": comment}, actor_type="human", actor_id=reviewer_id)
    await db.commit()
    return ChartSpecRead.model_validate(dict(row))


@router.post("/chart-briefs/{brief_id}/generate-spec", response_model=ChartSpecRead, status_code=201)
async def generate_spec_from_brief(brief_id: UUID, db: AsyncSession = Depends(get_db)):
    """Use the chart agent to generate a Vega-Lite spec from a chart brief + dataset."""
    try:
        spec_json = await generate_chart_spec(brief_id, db)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e)) from e
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Chart agent error: {e}") from e

    # Derive title from the brief
    brief_result = await db.execute(
        text("SELECT core_question FROM chart_briefs WHERE id = :id"), {"id": str(brief_id)}
    )
    brief_row = brief_result.mappings().one_or_none()
    chart_title = spec_json.get("title") or (brief_row["core_question"] if brief_row else "Chart")

    result = await db.execute(
        text("""
            INSERT INTO chart_specs
                (chart_brief_id, renderer_type, spec_json, title, source_note)
            VALUES
                (:chart_brief_id, 'vega-lite', CAST(:spec_json AS jsonb), :title, 'AI-generated')
            RETURNING *
        """),
        {
            "chart_brief_id": str(brief_id),
            "spec_json": json.dumps(spec_json),
            "title": str(chart_title)[:500],
        },
    )
    spec = ChartSpecRead.model_validate(dict(result.mappings().one()))
    await audit_service.record(db, "chart_spec", spec.id, "chart_spec_generated",
                               {"brief_id": str(brief_id)},
                               actor_type="agent", actor_id="chart_agent")
    await db.commit()
    return spec
