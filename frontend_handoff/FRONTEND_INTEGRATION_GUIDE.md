# Frontend Integration Guide — Nexora Agentic AI Backend

This guide covers everything the frontend developer needs to connect to the existing Nexora Agentic AI Backend.

## 1. Base URL & Documentation URLs
- **Local Base URL:** `http://localhost:8000`
- **API Prefix:** `/api/v1`
- **Swagger UI (Interactive Docs):** `http://localhost:8000/docs`
- **OpenAPI Spec JSON:** `http://localhost:8000/openapi.json`
- **Exported Spec File:** [openapi.json](openapi.json)

> **Remote Frontend Developer Access:** `http://localhost:8000` only works on the same machine. A **remote frontend developer cannot call localhost**—you must deploy a **Railway staging** (or similar HTTPS) URL with `CORS_ALLOWED_ORIGINS` set to their frontend origin before remote integration testing.

## 2. How to Start the Backend Locally
```powershell
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```

## 3. Authentication Headers
Every endpoint except `/api/v1/health` and `/api/v1/ready` requires:
```http
Authorization: Bearer <access_token>
Content-Type: application/json
```
Optional correlation header (echoed back in responses & error payloads):
```http
X-Correlation-ID: my-trace-id-123
```
See [AUTHENTICATION_GUIDE.md](AUTHENTICATION_GUIDE.md) for `introspect`, `jwks`, and `hs256_dev` modes.

## 4. Recommended Frontend Flow
1. **Health check:** `GET /api/v1/health` and `GET /api/v1/ready`
2. **Template discovery (0 LLM calls):** `GET /api/v1/templates` → `GET /api/v1/templates/{template_id}`
3. **Site creation:** Performed directly via **Nexora Core Platform** (NOT this AI backend). Optionally call `POST /api/v1/copilot/generate` to get a template-first `WebsitePlan` proposal.
4. **Copilot edit:** `POST /api/v1/copilot/requests` (or `/api/v1/copilot/batch` for multiple prompts)
5. **Preview diff:** `GET /api/v1/copilot/requests/{request_id}/preview` *(returns JSON `diffs[]`, not rendered HTML)*
6. **Optional user edit:** `PATCH /api/v1/copilot/requests/{request_id}/proposal`
7. **Approve / Reject / Undo:**
   - `POST /api/v1/copilot/requests/{request_id}/approve` (idempotent; checks `expected_base_revision`)
   - `POST /api/v1/copilot/requests/{request_id}/reject`
   - `POST /api/v1/copilot/requests/{request_id}/undo` (when Core returns `undo_token`)
8. **Usage dashboard:** `GET /api/v1/usage`

## 5. Error Handling
Every error uses a consistent JSON envelope:
```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable explanation.",
    "request_id": "req_...",
    "details": []
  }
}
```
Handle `401` (re-authenticate), `403` (permission denied), `404` (missing/other tenant), `409` (stale `base_revision` or invalid state transition — refresh preview), `422` (validation error), `429` (rate/quota limit), `502`/`503` (Core API or provider unconfigured/unavailable).

## 6. Endpoint Readiness Status
- **Ready locally right now (AI DB only / Public):** `GET /api/v1/health`, `GET /api/v1/ready`, `GET /api/v1/copilot/requests/{request_id}`, `GET .../preview`, `POST .../reject`, `GET /api/v1/usage` (local audit totals).
- **Blocked by Nexora Core APIs (not configured in `.env`):** `GET /api/v1/templates`, `GET /api/v1/templates/{template_id}`, `POST /api/v1/copilot/requests`, `POST /api/v1/copilot/batch`, `POST /api/v1/copilot/generate`, `PATCH .../proposal`, `POST .../approve`, `POST .../undo`, `POST /api/v1/content/generate`, `POST /api/v1/seo/suggestions`.
- **Blocked by Image Provider (`503`):** `POST /api/v1/media/requests`.

## 7. Testing with Swagger & Postman
- **Swagger:** Open `http://localhost:8000/docs`, click **Authorize**, paste `<access_token>`, and run any endpoint.
- **Postman:** Import [Nexora_Backend_API.postman_collection.json](Nexora_Backend_API.postman_collection.json) and [Nexora_Backend_API.postman_environment.json](Nexora_Backend_API.postman_environment.json), fill `base_url` and `access_token`, and send requests.
