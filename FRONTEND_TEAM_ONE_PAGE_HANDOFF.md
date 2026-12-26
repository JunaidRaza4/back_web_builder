# Nexora AI Backend — One-Page Frontend Team Handoff

## 1. Where Does the Frontend Get the Bearer Token?
**Important:** This AI Backend does **not** have a `/login` or `/signup` endpoint and never issues user passwords/tokens.
1. User logs in through the **Nexora Core Platform** (or Nexora Auth service).
2. Nexora Core returns the user's `access_token` (JWT or opaque token).
3. Your Frontend attaches that exact token on every AI Backend request:
   ```http
   Authorization: Bearer <access_token>
   Content-Type: application/json
   ```
4. Our AI Backend validates the token using `AUTH_MODE=jwks` (public JWKS URL) or `AUTH_MODE=introspect` (Core `/core/api/auth/introspect`), extracts `sub`/`user_id`, `org_id`, and `permissions` (`templates:read`, `sites:edit`), and enforces tenant isolation.

*(Never send `user_id`, `org_id`, or `roles` in the JSON body as identity—the backend reads them strictly from the verified token.)*

---

## 2. Base URLs & Interactive Docs
- **Local Backend:** `http://127.0.0.1:8000`
- **Staging URL:** `https://<your-railway-staging-domain>` (set `CORS_ALLOWED_ORIGINS` to your frontend origin)
- **Swagger UI (non-prod):** `<BASE_URL>/docs` (click **Authorize** → paste `access_token`)
- **OpenAPI JSON:** `<BASE_URL>/openapi.json` (also exported in `frontend_handoff/openapi.json`)
- **Postman Files:** `frontend_handoff/Nexora_Backend_API.postman_collection.json` & `.postman_environment.json`

---

## 3. All 17 Registered Endpoints (`/api/v1`)

### System (Public — No Token)
- `GET /api/v1/health` → Liveness check (`200 OK`)
- `GET /api/v1/ready` → Readiness check (`database`, `core_platform`, `llm_provider`, `redis`)

### Templates (`BearerAuth`, `templates:read`, 0 LLM Calls)
- `GET /api/v1/templates?q=&category=&industry=&style=&page=1&page_size=20`
- `GET /api/v1/templates/{template_id}`

> **Note:** Actual website creation from a template is performed by **Nexora Core Platform**, not this AI backend.

### AI Copilot & Proposals (`BearerAuth`, `sites:edit`)
- `POST /api/v1/copilot/requests` → Submit edit/question (`site_id`, `page_id`, `prompt`, `locale`)
- `POST /api/v1/copilot/batch` → Submit 1–10 prompts in one Core fetch (`site_id`, `page_id`, `prompts[]`)
- `POST /api/v1/copilot/generate` → Template-first `WebsitePlan` proposal (`business_brief`, `industry`, `style`, `use_llm`)
- `GET /api/v1/copilot/requests/{request_id}` → Poll task status
- `GET /api/v1/copilot/requests/{request_id}/preview` → Structured JSON `diffs[]` (Frontend renders visuals)
- `PATCH /api/v1/copilot/requests/{request_id}/proposal` → Edit pending proposal + re-validate
- `POST /api/v1/copilot/requests/{request_id}/approve` → Apply via Core Editor API (`expected_base_revision`, idempotent)
- `POST /api/v1/copilot/requests/{request_id}/reject` → Reject without modifying site
- `POST /api/v1/copilot/requests/{request_id}/undo` → Undo via Core `undo_token`

### Content, SEO, Media & Usage (`BearerAuth`)
- `POST /api/v1/content/generate` → Copy generation
- `POST /api/v1/seo/suggestions` → SEO title, meta description, keywords
- `POST /api/v1/media/requests` → Returns `503` until `IMAGE_PROVIDER` is configured
- `GET /api/v1/usage` → Org token/cost summary (`prompt_tokens`, `completion_tokens`, `total_cost_usd`, `cache_hits`)

---

## 4. Standard Error Format
```json
{
  "error": {
    "code": "UNAUTHENTICATED",
    "message": "Missing or malformed Authorization Bearer token.",
    "request_id": "req_...",
    "details": []
  }
}
```
Key status codes: `401` (invalid/missing token), `403` (missing permission/cross-tenant), `404` (not found), `409` (stale `expected_base_revision` or invalid state), `422` (validation), `429` (rate/quota limit), `502`/`503` (Core/LLM unavailable).
