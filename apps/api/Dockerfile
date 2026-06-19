FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml .
RUN pip install --no-cache-dir \
    "fastapi>=0.115" \
    "uvicorn[standard]>=0.32" \
    "pydantic>=2.9" \
    "pydantic-settings>=2.6" \
    "sqlalchemy>=2.0" \
    "alembic>=1.14" \
    "asyncpg>=0.30" \
    "python-multipart>=0.0.12" \
    "httpx>=0.28" \
    "anthropic>=0.44" \
    "python-jose[cryptography]>=3.3" \
    "passlib[bcrypt]>=1.7" \
    "python-dotenv>=1.0" \
    "aiofiles>=24.1" \
    "vl-convert-python>=1.7"

COPY . .

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
