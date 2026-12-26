# Nexora Agentic AI Backend — Complete API Documentation

Generated directly from the live FastAPI OpenAPI schema ([openapi.json](openapi.json)). **Total registered endpoints: 17**.

- **API Version:** `0.1.0`
- **API Prefix:** `/api/v1`
- **Local Swagger UI:** `http://localhost:8000/docs`
- **Local OpenAPI JSON:** `http://localhost:8000/openapi.json`
- **Authentication Scheme:** HTTP Bearer (`BearerAuth`) — required on 15 endpoints; 2 endpoints (`GET /api/v1/health`, `GET /api/v1/ready`) are public.

> **Important Note on Missing/External Route Groups:**
> - **Requirements APIs:** No standalone `/requirements` route is registered. Requirement analysis runs internally inside `POST /api/v1/copilot/generate`.
> - **History APIs:** No standalone `/history` list route is registered. Individual task status is fetched via `GET /api/v1/copilot/requests/{request_id}`.
> - **Site Creation API:** No `POST /api/v1/sites` route exists. `POST /api/v1/copilot/generate` returns a `WebsitePlan` proposal only; actual website creation belongs to the Nexora Core Platform.

---

## Endpoint Inventory (17 Actual Routes)

### System (2 Public Endpoints)

| Method | Path | Purpose | Auth | Core Required | LLM Required |
| :--- | :--- | :--- | :--- | :---: | :---: |
| `GET` | `/api/v1/health` | Basic liveness check | Public | No | No |
| `GET` | `/api/v1/ready` | Readiness check (AI DB, Core, LLM, Redis config status) | Public | No (reports status) | No (reports status) |

### Templates (2 Endpoints)

| Method | Path | Purpose | Auth / Permission | Core Required | LLM Required |
| :--- | :--- | :--- | :--- | :---: | :---: |
| `GET` | `/api/v1/templates` | Search/filter existing Nexora templates (`q`, `category`, `industry`, `style`, `page`, `page_size`) | `BearerAuth` (`templates:read`) | **Yes** | No (0 LLM calls) |
| `GET` | `/api/v1/templates/{template_id}` | Fetch details for a single template | `BearerAuth` (`templates:read`) | **Yes** | No (0 LLM calls) |

### AI Copilot (9 Endpoints)

| Method | Path | Purpose | Auth / Permission | Core Required | LLM Required |
| :--- | :--- | :--- | :--- | :---: | :---: |
| `POST` | `/api/v1/copilot/requests` | Submit an editing instruction; runs deterministic edit first, falls back to LLM `coding` route if ambiguous | `BearerAuth` (`sites:edit`) | **Yes** (`sites`, `pages`) | Optional (`coding` route only if ambiguous) |
| `POST` | `/api/v1/copilot/batch` | Submit 1–10 prompts in one Core context fetch; runs deterministic edits first, batches remaining LLM edits | `BearerAuth` (`sites:edit`) | **Yes** (`sites`, `pages`) | Optional (`coding` route) |
| `POST` | `/api/v1/copilot/generate` | Template-first generation: analyzes brief, ranks Core templates deterministically, returns `WebsitePlan` proposal | `BearerAuth` | **Yes** (`templates`) | Optional (skips if `use_llm=false`) |
| `GET` | `/api/v1/copilot/requests/{request_id}` | Fetch task status, summary, proposed actions, warnings, and errors (tenant-scoped) | `BearerAuth` | No (AI DB) | No |
| `GET` | `/api/v1/copilot/requests/{request_id}/preview` | Return structured JSON before/after `diffs[]` (NOT a visual HTML/canvas render) | `BearerAuth` | No (AI DB) | No |
| `PATCH` | `/api/v1/copilot/requests/{request_id}/proposal` | Edit a pending proposal in `awaiting_approval` state; re-validates against live Core context | `BearerAuth` (`sites:edit`) | **Yes** (`sites`, `pages`) | No |
| `POST` | `/api/v1/copilot/requests/{request_id}/approve` | Re-validate and apply approved proposal to Nexora Core Editor Action API (idempotent) | `BearerAuth` (`sites:edit`) | **Yes** (`sites`, `editor/actions`) | No |
| `POST` | `/api/v1/copilot/requests/{request_id}/reject` | Reject a pending proposal without modifying Nexora Core | `BearerAuth` | No (AI DB) | No |
| `POST` | `/api/v1/copilot/requests/{request_id}/undo` | Request undo through Core Editor Undo API using stored `undo_token` | `BearerAuth` (`sites:edit`) | **Yes** (`sites`, `editor/undo`) | No |

### Content, SEO, Media & Usage (4 Endpoints)

| Method | Path | Purpose | Auth / Permission | Core Required | LLM / Provider Required |
| :--- | :--- | :--- | :--- | :---: | :---: |
| `POST` | `/api/v1/content/generate` | Generate or rewrite website copy | `BearerAuth` (`sites:edit`) | **Yes** (`sites`) | **Yes** (Gemini / LLM) |
| `POST` | `/api/v1/seo/suggestions` | Suggest page SEO title, meta description, and keywords | `BearerAuth` (`sites:edit`) | **Yes** (`sites`, `pages`) | **Yes** (Gemini / LLM) |
| `POST` | `/api/v1/media/requests` | Image search/generation request | `BearerAuth` (`sites:edit`) | **Yes** (`sites`) | **Yes** (`IMAGE_PROVIDER` — currently unconfigured → `503`) |
| `GET` | `/api/v1/usage` | Return org usage totals, tokens, USD cost, cache hits, `unknown_usage_requests`, and Core credits if configured | `BearerAuth` | Optional | No |

---

## Standard Task Lifecycle (`TaskStatus`)
`received` → `processing` → `awaiting_approval` → `approved` → `applied` → `undone`  
Terminal branches: `rejected`, `failed`.

## Standard Error Envelope
All application and validation errors return:
```json
{
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable description.",
    "request_id": "req_0123456789abcdef",
    "details": []
  }
}
```
