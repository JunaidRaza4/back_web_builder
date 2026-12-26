# Railway Staging Deployment Guide

> **Note:** This guide prepares the repository for staging deployment. Do **not** deploy to production without live Nexora Core API contracts, auth configuration, and Alembic migrations.

## 1. Exact Deployment Directory
```text
C:\Users\PC\Desktop\web_builder\Polarapt-Webbuilder_AI_Backend
```
Contains: `Dockerfile`, `railway.toml`, `pyproject.toml`, `README.md`, `app/`, `docs/`.

## 2. Railway CLI Commands (Run Manually When Ready)
```powershell
# 1. Authenticate (if not already logged in)
railway login

# 2. Create a new dedicated staging project (do not overwrite existing projects)
railway init --name nexora-ai-backend-staging

# 3. Provision PostgreSQL inside the project
railway add --database postgres

# 4. Link DATABASE_URL from Railway Postgres to the backend service
# (In Railway Dashboard -> Backend Service -> Variables -> Add Reference: ${{Postgres.DATABASE_URL}})

# 5. Set required environment variables (see RAILWAY_STAGING_ENV_CHECKLIST.md)
railway variables --set APP_ENV=staging --set ENABLE_DOCS=true --set LLM_PROVIDER=gemini --set LLM_REASONING_MODEL=gemini-4-hydrogen --set LLM_CODING_MODEL=gemini-4-hydrogen

# 6. Deploy ONLY when variables are configured
railway up --detach
```

## 3. PostgreSQL Connection Setup
- Provision Railway's managed **PostgreSQL** service in the same project.
- Reference its connection URL as `DATABASE_URL=${{Postgres.DATABASE_URL}}`.
- `app/repositories/database.py` (`normalize_database_url`) automatically converts `postgres://` and `postgresql://` into `postgresql+asyncpg://`.
- `asyncpg` is included in `pyproject.toml` core dependencies, so the Docker image installs it automatically.
- On startup, FastAPI's `lifespan` runs `create_tables()` (`Base.metadata.create_all`), creating `copilot_tasks` and `ai_audit_logs` without dropping or overwriting existing data.

## 4. Healthcheck & Startup Configuration
- **Start command:** `sh -c "uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"` (no `--reload`).
- **Healthcheck path:** `/api/v1/health`
- **Readiness check path:** `/api/v1/ready`
- **Staging Swagger UI:** `https://<YOUR-RAILWAY-DOMAIN>/docs`
- **Staging OpenAPI JSON:** `https://<YOUR-RAILWAY-DOMAIN>/openapi.json`

## 5. Post-Deploy Smoke Checks
1. `GET https://<YOUR-RAILWAY-DOMAIN>/api/v1/health` → expect `200 {"status": "ok", ...}`
2. `GET https://<YOUR-RAILWAY-DOMAIN>/api/v1/ready` → expect `200 {"status": "ready", "checks": {"database": "ok", ...}}`
3. `GET https://<YOUR-RAILWAY-DOMAIN>/api/v1/templates` (no token) → expect `401 UNAUTHENTICATED`
