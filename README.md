# Chartable Newsroom

Human-in-the-loop agentic workflow for data journalism at CNA.

Convert timely news signals into evidence-backed, reproducible, editorially approved chart stories.

```
News signal → Evidence packet → Dataset QA → Chart brief → Human approval → Published chart
```

## Quick start

```bash
cp .env.example .env
# Edit .env: add AI_PROVIDER + key, Google SA key path

docker compose -f infrastructure/docker/docker-compose.yml up -d
# API: http://localhost:8000/docs
# Web: http://localhost:3000
```

## Stack

| Layer | Tech |
|---|---|
| Backend | Python 3.12 · FastAPI · SQLAlchemy 2 · asyncpg |
| Database | PostgreSQL 16 |
| Frontend | Next.js 15 · TypeScript · Tailwind · shadcn/ui |
| Chart rendering | Vega-Lite · vl-convert (server-side SVG/PNG) |
| AI providers | Claude (Anthropic) · Gemini (Google) · Groq |

## MVP phases

- **Phase 0** ✅ Foundation — schema, state machine, audit, Docker
- **Phase 1** ✅ Vertical slice — story card → dataset upload → chart spec → editorial approval
- **Phase 2** 🔲 Intake — RSS connector, claim extraction, top-5 shortlist
- **Phase 3** 🔲 Dataset workflow — data contracts, versioned storage, Sheets export
- **Phase 4** 🔲 Chart workflow — chart agent, embed package, CMS adapter
- **Phase 5** 🔲 MCP — read-only tools after core is stable

## Docs

- [Architecture](docs/architecture.md)
- [State machine](docs/workflow-state-machine.md)
- [Data model](docs/data-model.md)
- [Assumptions](docs/assumptions.md)
- [Local development](docs/local-development.md)
