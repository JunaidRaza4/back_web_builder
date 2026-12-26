# Frontend Integration Guide — Nexora Agentic AI Backend

## 1. Base URL & API Version
- **Local Development:** `http://localhost:8000`
- **API Prefix:** `/api/v1`
- **OpenAPI / Swagger UI (non-production):** `http://localhost:8000/docs`
- **OpenAPI JSON:** `http://localhost:8000/openapi.json`

## 2. Authentication & CORS
- Every endpoint except `/api/v1/health` and `/api/v1/ready` requires `Authorization: Bearer <token>`.
- **Never** send `user_id`, `org_id`, or `roles` in the request body as identity—the backend extracts trusted tenant/user context solely from the validated token.
- CORS is restricted to explicit origins configured in `CORS_ALLOWED_ORIGINS`.

## 3. Endpoints

### System
- `GET /api/v1/health` → `{"status": "ok", "service": "nexora-ai-backend", "version": "0.1.0"}`
- `GET /api/v1/ready` → `{"status": "ready", "checks": {"database": "ok", "core_platform": "...", "llm_provider": "...", "redis": "..."}}`

### Templates (Proxied from Nexora Core Catalog)
- `GET /api/v1/templates?q=&category=&industry=&style=&page=1&page_size=20`
- `GET /api/v1/templates/{template_id}`

> **Note:** Creating a website from a template is handled directly by the Nexora Core Platform API, not the AI Backend.

### Copilot Workflow
1. **Submit Instruction:** `POST /api/v1/copilot/requests`
   ```json
   {
     "site_id": "site_123",
     "page_id": "page_home",
     "component_id": "hero_123",
     "prompt": "Change the hero heading to Welcome to Nexora",
     "locale": "en"
   }
   ```
   **Response (`200 OK`):**
   ```json
   {
     "request_id": "req_a1b2c3d4",
     "status": "awaiting_approval",
     "task_type": "deterministic_edit",
     "summary": "Update hero text",
     "proposed_actions": [
       {
         "action": "update_component_property",
         "target": { "page_id": "page_home", "component_id": "hero_123" },
         "property": "text",
         "before": "Old Heading",
         "after": "Welcome to Nexora"
       }
     ],
     "warnings": [],
     "requires_approval": true,
     "used_llm": false
   }
   ```
2. **Check Status:** `GET /api/v1/copilot/requests/{request_id}`
3. **Fetch Preview / Diff:** `GET /api/v1/copilot/requests/{request_id}/preview`
   > **Note:** Returns a structured JSON diff (`diffs[]`) for the frontend to render. Visual HTML/canvas rendering remains the responsibility of the Frontend / Nexora Core visual editor.
   ```json
   {
     "request_id": "req_a1b2c3d4",
     "site_id": "site_123",
     "base_revision": 14,
     "summary": "Update hero text",
     "diffs": [
       {
         "page_id": "page_home",
         "component_id": "hero_123",
         "action": "update_component_property",
         "property": "text",
         "before": "Old Heading",
         "after": "Welcome to Nexora"
       }
     ],
     "warnings": []
   }
   ```
4. **Approve & Apply:** `POST /api/v1/copilot/requests/{request_id}/approve`
   - Body: `{"expected_base_revision": 14}` (optional)
   - Response: `{"request_id": "req_a1b2c3d4", "status": "applied", "new_revision": 15, "can_undo": true}`
5. **Edit Previewed Proposal (Optional):** `PATCH /api/v1/copilot/requests/{request_id}/proposal`
   - Allows the user to tweak `summary` or `proposed_actions` while in `awaiting_approval` state; backend re-validates against live Nexora Core context before saving the updated preview.
6. **Reject:** `POST /api/v1/copilot/requests/{request_id}/reject`
   - Body: `{"reason": "Optional reason"}`
   - Response: `{"request_id": "req_a1b2c3d4", "status": "rejected"}`
7. **Undo (when supported by Core Editor API):** `POST /api/v1/copilot/requests/{request_id}/undo`
   - Response: `{"request_id": "req_a1b2c3d4", "status": "undone", "new_revision": 16}`
8. **Batched Edits:** `POST /api/v1/copilot/batch` (executes multiple prompts against one Core context fetch)
9. **Template-First Website Generation:** `POST /api/v1/copilot/generate` (ranks existing templates deterministically, then proposes a structured `WebsitePlan`)

### Additional Endpoints
- `POST /api/v1/content/generate` (requires configured `LLM_PROVIDER`)
- `POST /api/v1/seo/suggestions` (requires configured `LLM_PROVIDER`)
- `POST /api/v1/media/requests` (returns `503 INTEGRATION_NOT_CONFIGURED` until `IMAGE_PROVIDER` is configured)
- `GET /api/v1/usage` → returns `total_requests`, `prompt_tokens`, `completion_tokens`, `total_tokens`, `total_cost_usd`, `cache_hits`, `unknown_usage_requests`, and `remaining_credits` (from Nexora Core when configured)

## 4. Task Status Values
`received` → `processing` → `awaiting_approval` → `approved` → `applied` → `undone` (or `rejected` / `failed`).

## 5. Error Response Format
All errors follow a consistent envelope:
```json
{
  "error": {
    "code": "INVALID_ACTION",
    "message": "The requested component property is not supported.",
    "request_id": "req_123",
    "details": []
  }
}
```
