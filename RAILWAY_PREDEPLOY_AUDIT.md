# Railway Pre-Deploy Audit — Nexora Agentic AI Backend

## 1. Database Verification
- **Local default engine:** SQLite (`sqlite+aiosqlite:///./nexora_ai_tasks.db`) when `DATABASE_URL` is unset.
- **Staging / Production driver:** `asyncpg>=0.29.0,<1.0.0` is declared in `pyproject.toml` core `dependencies` (installed in Docker builds).
- **URL normalization:** `normalize_database_url()` in `app/repositories/database.py` converts `postgres://` and `postgresql://` (Railway format) to `postgresql+asyncpg://`.
- **Migrations status:** **No `alembic/` migrations exist.** Startup safely runs `Base.metadata.create_all` (non-destructive; never drops/overwrites existing tables). Alembic should be added before long-term production schema evolution.

## 2. Railway Configuration Audit
- **Dockerfile:** `python:3.12-slim`, installs project dependencies, runs `uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}` (no `--reload`).
- **railway.toml:** Created with `builder = "DOCKERFILE"`, `healthcheckPath = "/api/v1/health"`, `restartPolicyType = "ON_FAILURE"`.
- **CORS:** Explicit `CORS_ALLOWED_ORIGINS` list; wildcard `*` rejected when `APP_ENV=production`.
- **Static files / local storage:** None required (SQLite is dev-only; PostgreSQL handles staging persistence).

## 3. Authentication & Security Audit
- `BearerAuth` OpenAPI scheme registered in `app/api/dependencies.py`.
- `hs256_dev` is automatically blocked when `APP_ENV` is `staging` or `production`.
- All 15 non-system routes require a valid Bearer token (`401 UNAUTHENTICATED` verified).

## 4. Core Dependency Status (Truthful Inventory)
- **Gemini Live API:** **Verified** (`reasoning` & `coding` routes with `gemini-4-hydrogen`, `thoughtsTokenCount`, and per-1K-token USD cost tracking).
- **Nexora Core Platform:** **NOT CONFIGURED** (`NEXORA_CORE_BASE_URL` and `NEXORA_SERVICE_TOKEN` missing).
  - **11 Core-dependent routes** will return `503 INTEGRATION_NOT_CONFIGURED` until Core URL & auth are supplied (`templates`, `templates/{id}`, `copilot/requests`, `copilot/batch`, `copilot/generate`, `PATCH .../proposal`, `approve`, `undo`, `content/generate`, `seo/suggestions`, `media/requests`).
  - **4 AI DB / mock-verified routes** operate against the AI Backend database (`GET /copilot/requests/{id}`, `preview`, `reject`, `GET /usage`).
  - **Actual Website Creation:** Not implemented/verified (Core Site Creation API missing; `/copilot/generate` returns a `WebsitePlan` proposal only).

## 5. Remaining Blockers
1. `NEXORA_CORE_BASE_URL` & `NEXORA_SERVICE_TOKEN` from Nexora Core team.
2. Staging `AUTH_MODE` (`jwks` URL or Core `introspect` endpoint).
3. Managed PostgreSQL `DATABASE_URL` provisioned on Railway staging.
4. Explicit `CORS_ALLOWED_ORIGINS` for the remote frontend URL.
5. `alembic/` migration setup (recommended prior to production).
6. `IMAGE_PROVIDER` & `IMAGE_API_KEY` (only if `POST /api/v1/media/requests` is needed).

## 6. Final Decision
**READY FOR STAGING (Core-Limited Integration Mode)** — Ready to deploy to a **dedicated Railway Staging project** with managed PostgreSQL, Gemini, Swagger `/docs`, and `/api/v1/health` so the remote frontend team can connect immediately. **Not ready for full Production** until Nexora Core APIs, staging Auth (`jwks`/`introspect`), and Alembic migrations are in place.
