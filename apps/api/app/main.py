from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import settings
from app.routers import audit, charts, datasets, intake, story_cards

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

app.include_router(story_cards.router)
app.include_router(datasets.router)
app.include_router(charts.router)
app.include_router(audit.router)
app.include_router(intake.router)


@app.get("/health")
async def health():
    return {"status": "ok", "version": "0.1.0"}
