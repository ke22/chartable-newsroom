import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.config import settings
from app.routers import audit, charts, datasets, intake, portal_monitor, story_cards

logger = logging.getLogger(__name__)

app = FastAPI(
    title="Chartable Newsroom API",
    version="0.1.0",
    description="Human-in-the-loop agentic workflow for data journalism",
    docs_url="/docs",
    redoc_url="/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error on %s %s", request.method, request.url.path)
    return JSONResponse(status_code=500, content={"detail": str(exc)})

app.include_router(story_cards.router)
app.include_router(datasets.router)
app.include_router(charts.router)
app.include_router(audit.router)
app.include_router(intake.router)
app.include_router(portal_monitor.router)


@app.get("/health")
async def health():
    return {"status": "ok", "version": "0.1.0"}
