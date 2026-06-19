# Local Development

## Prerequisites

- Docker + Docker Compose
- Python 3.12+ (for running the API locally without Docker)
- Node.js 20+ (for the web app)

## 1. Database only (fastest start)

```bash
cp .env.example .env
# Fill in AI_PROVIDER + key at minimum

docker compose -f infrastructure/docker/docker-compose.yml up postgres -d
```

The PostgreSQL schema is applied automatically from `infrastructure/docker/postgres/init.sql`.

## 2. Run API locally

```bash
cd apps/api
python -m venv .venv && source .venv/bin/activate
pip install -e ".[dev]"

uvicorn app.main:app --reload --port 8000
# Interactive docs: http://localhost:8000/docs
```

## 3. Run web locally

```bash
cd apps/web
npm install
npm run dev
# http://localhost:3000
```

## 4. Full stack via Docker

```bash
docker compose -f infrastructure/docker/docker-compose.yml up --build
```

## Vertical slice smoke test

```bash
# 1. Create a story card manually
curl -s -X POST http://localhost:8000/api/v1/story-cards \
  -H 'Content-Type: application/json' \
  -d '{"title":"出口連兩月下滑 電子業衝擊最重","story_question":"近兩月出口金額各是多少？","numeric_claims":[{"value":350,"unit":"億美元","context":"5月出口"},{"value":321,"unit":"億美元","context":"6月出口"}]}' | jq .

# 2. Upload a CSV dataset
curl -s -X POST http://localhost:8000/api/v1/datasets/import \
  -F "file=@sample_data.csv" \
  -F 'dataset_name=exports_2026' \
  -F 'contract={"required_fields":["month","value"],"measures":[{"name":"value","unit":"億美元","aggregation":"sum"}]}' | jq .

# 3. Check the audit trail
curl -s http://localhost:8000/api/v1/audit-events?limit=10 | jq .
```

## Environment variables

See `.env.example` for all variables. Minimum required:

```
DATABASE_URL=postgresql+asyncpg://chartable:chartable@localhost:5432/chartable_newsroom
AI_PROVIDER=gemini
GEMINI_API_KEY=AIza...
```
