# Nexora Core API Configuration Guide

This document explains why `POST /api/v1/content/generate` (and other Core-dependent routes) return `503 INTEGRATION_NOT_CONFIGURED` until the live Nexora Core Platform is connected.

## 1. Where `NEXORA_CORE_BASE_URL` Is Read & Validated
1. **`app/core/config.py`** (`Settings`):
   - `nexora_core_base_url: str = ""` (default: empty string)
   - `is_core_configured` property: `bool(self.nexora_core_base_url.strip())`
2. **`app/integrations/nexora/client.py`** (`NexoraCoreClient._ensure_configured`):
   - Calls `base_url = self.settings.nexora_core_base_url.strip().rstrip("/")`.
   - If empty, raises `IntegrationNotConfiguredError("Nexora Core API (NEXORA_CORE_BASE_URL)")` → HTTP `503 INTEGRATION_NOT_CONFIGURED`.
   - Builds target URL via `f"{base_url}{path}"` (e.g., `GET {base_url}/core/api/sites/{site_id}`).
3. **`app/api/v1/health.py`** (`GET /api/v1/ready`):
   - Sets `checks["core_platform"] = "configured" if settings.is_core_configured else "not_configured"`.
   - Note: `is_core_configured` checks only whether the string is non-empty—it does **not** actively ping Nexora Core.

## 2. Required URL Format
- Scheme + host (optional port), **no trailing slash required** (stripped automatically), and **no `/core/api` suffix** (adapters append `/core/api/...`).
- Example format (placeholder only): `https://<nexora-core-host>`

## 3. Required Environment Variables
| Variable | Required For | Notes |
| :--- | :--- | :--- |
| `NEXORA_CORE_BASE_URL` | All 11 Core-dependent routes | Base URL of the live Nexora Core Platform |
| `NEXORA_SERVICE_TOKEN` | `AUTH_MODE=introspect` and `POST /core/api/orgs/{org_id}/usage/consume` | Service-to-service Bearer token sent when `use_service_token=True` |
| `AUTH_MODE` | All 15 protected routes | `introspect` (default), `jwks`, or `hs256_dev` (dev/test only) |
| `AUTH_JWKS_URL` | `AUTH_MODE=jwks` | Public JWKS endpoint for RS256/ES256 JWT verification |
| `NEXORA_TIMEOUT_SECONDS` | Optional (default `10.0`) | Read timeout |
| `NEXORA_CONNECT_TIMEOUT_SECONDS` | Optional (default `3.0`) | Connect timeout |
| `NEXORA_MAX_RETRIES` | Optional (default `2`) | Retries for idempotent `GET` or `Idempotency-Key` `POST` calls |

## 4. Core Endpoint Required by `POST /api/v1/content/generate`
In `app/api/v1/content.py`:
- Calls `sites_adapter.get_site(site_id=payload.site_id, user_token=user.raw_token, correlation_id=req_id)` → **`GET /core/api/sites/{site_id}`**
- Propagates the user's Bearer token (`Authorization: Bearer <user_token>`) and checks `verify_site_access(user, site_data, required_permission="sites:edit")` for tenant isolation (`org_id` / `tenant_id` match).
- Only after `get_site` succeeds does it call `ContentAgent.generate_copy(...)` (Gemini).

## 5. Other Core Endpoints Expected by Adapters
- `POST /core/api/auth/introspect` (`NexoraAuthAdapter`)
- `GET /core/api/templates` & `GET /core/api/templates/{template_id}` (`NexoraTemplatesAdapter`)
- `GET /core/api/sites/{site_id}`, `GET /core/api/sites/{site_id}/pages/{page_id}`, `GET /core/api/schemas/components` (`NexoraSitesAdapter`)
- `POST /core/api/sites/{site_id}/editor/actions` & `POST /core/api/sites/{site_id}/editor/undo` (`NexoraEditorAdapter`)
- `POST /core/api/media/import` (`NexoraMediaAdapter`)
- `GET /core/api/orgs/{org_id}/usage` & `POST /core/api/orgs/{org_id}/usage/consume` (`NexoraUsageAdapter`)

## 6. Current Connection Status
- **No live Nexora Core connection is configured.** All Core integration tests in `tests/` use `respx` HTTP mocks.

## 7. How to Verify a Successful Connection
1. Obtain the real staging/prod `NEXORA_CORE_BASE_URL`, `NEXORA_SERVICE_TOKEN`, and Auth config (`jwks` or `introspect`) from the Nexora Core team.
2. Add them to `.env` (local) or Railway **Variables** (staging) and restart the backend.
3. Call `GET /api/v1/ready` and confirm `"core_platform": "configured"`.
4. Call `POST /api/v1/content/generate` with a valid Bearer token (`sites:edit`) and a real `site_id` belonging to the user's `org_id`. Expect `200 OK` with `generated_text`.
