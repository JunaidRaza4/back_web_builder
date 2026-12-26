# API Request & Response Examples

All examples match the exact Pydantic schemas in `app/schemas/` and [openapi.json](openapi.json). Illustrative IDs (`site_123`, `req_...`, `tpl_saas_01`) are placeholders only.

---

## 1. `GET /api/v1/health` (Public)
**Response `200 OK`:**
```json
{
  "status": "ok",
  "service": "nexora-ai-backend",
  "version": "0.1.0"
}
```

## 2. `GET /api/v1/ready` (Public)
**Response `200 OK`:**
```json
{
  "status": "ready",
  "checks": {
    "database": "ok",
    "core_platform": "not_configured",
    "llm_provider": "configured",
    "redis": "disabled"
  }
}
```

## 3. `GET /api/v1/templates?q=&category=saas&industry=&style=&page=1&page_size=20`
**Response `200 OK`:**
```json
{
  "items": [
    {
      "template_id": "tpl_saas_01",
      "name": "SaaS Launchpad",
      "category": "saas",
      "industry": "saas",
      "style": "modern",
      "tags": ["startup"],
      "thumbnail_url": null
    }
  ],
  "page": 1,
  "page_size": 20,
  "total": 1
}
```

## 4. `POST /api/v1/copilot/requests`
**Request:**
```json
{
  "site_id": "site_123",
  "page_id": "page_home",
  "component_id": "hero_123",
  "prompt": "Change the hero heading to Welcome to Nexora",
  "locale": "en"
}
```
**Response `200 OK`:**
```json
{
  "request_id": "req_a1b2c3d4e5f67890",
  "status": "awaiting_approval",
  "task_type": "deterministic_edit",
  "summary": "Update hero text",
  "proposed_actions": [
    {
      "action": "update_component_property",
      "target": {
        "page_id": "page_home",
        "component_id": "hero_123"
      },
      "property": "text",
      "before": "Old Heading",
      "after": "Welcome to Nexora"
    }
  ],
  "website_plan": null,
  "warnings": [],
  "requires_approval": true,
  "used_llm": false,
  "cache_hit": false,
  "error": null,
  "created_at": "2026-12-26T05:00:00Z",
  "updated_at": "2026-12-26T05:00:00Z"
}
```

## 5. `POST /api/v1/copilot/batch`
**Request:**
```json
{
  "site_id": "site_123",
  "page_id": "page_home",
  "prompts": [
    "Change the hero heading to Freshly Baked",
    "Set cta label to Order Now"
  ],
  "locale": "en"
}
```
**Response `200 OK`:** Returns `CopilotTaskResponse` with `task_type: "batch_edit"` and combined `proposed_actions[]`.

## 6. `POST /api/v1/copilot/generate`
**Request:**
```json
{
  "business_brief": "Create a warm website for my local bakery",
  "industry": "bakery",
  "style": "warm",
  "locale": "en",
  "use_llm": true
}
```
**Response `200 OK`:** Returns `CopilotTaskResponse` with `task_type: "template_first_generation"` and `website_plan`:
```json
{
  "request_id": "req_plan_01",
  "status": "awaiting_approval",
  "task_type": "template_first_generation",
  "summary": "Template-first plan using tpl_bakery_01",
  "proposed_actions": [],
  "website_plan": {
    "recommended_template_ids": ["tpl_bakery_01"],
    "pages": [
      {
        "slug": "/",
        "title": "Home",
        "sections": [
          {
            "section_type": "hero",
            "component_type": "hero",
            "purpose": "Main headline",
            "suggested_props": {}
          }
        ]
      }
    ],
    "notes": []
  },
  "warnings": [],
  "requires_approval": true,
  "used_llm": true,
  "cache_hit": false
}
```

## 7. `GET /api/v1/copilot/requests/{request_id}/preview`
**Response `200 OK`:**
```json
{
  "request_id": "req_a1b2c3d4e5f67890",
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

## 8. `PATCH /api/v1/copilot/requests/{request_id}/proposal`
**Request:**
```json
{
  "summary": "User-refined heading",
  "proposed_actions": [
    {
      "action": "update_component_property",
      "target": {
        "page_id": "page_home",
        "component_id": "hero_123"
      },
      "property": "text",
      "before": "Old Heading",
      "after": "Artisan Sourdough Daily"
    }
  ]
}
```

## 9. `POST /api/v1/copilot/requests/{request_id}/approve`
**Request:**
```json
{
  "expected_base_revision": 14
}
```
**Response `200 OK`:**
```json
{
  "request_id": "req_a1b2c3d4e5f67890",
  "status": "applied",
  "new_revision": 15,
  "can_undo": true
}
```

## 10. `POST /api/v1/copilot/requests/{request_id}/reject`
**Request:** `{ "reason": "Tone does not match brand" }`  
**Response `200 OK`:** `{ "request_id": "req_a1b2c3d4e5f67890", "status": "rejected" }`

## 11. `POST /api/v1/copilot/requests/{request_id}/undo`
**Response `200 OK`:** `{ "request_id": "req_a1b2c3d4e5f67890", "status": "undone", "new_revision": 16 }`

## 12. `POST /api/v1/content/generate`
**Request:**
```json
{
  "site_id": "site_123",
  "page_id": "page_home",
  "content_type": "heading",
  "instruction": "Write a crisp SaaS hero headline",
  "tone": "professional",
  "locale": "en"
}
```
**Response `200 OK`:**
```json
{
  "request_id": "req_cnt_01",
  "generated_text": "Launch Faster With Nexora",
  "alternatives": [],
  "used_llm": true
}
```

## 13. `POST /api/v1/seo/suggestions`
**Request:**
```json
{
  "site_id": "site_123",
  "page_id": "page_home",
  "locale": "en"
}
```
**Response `200 OK`:**
```json
{
  "request_id": "req_seo_01",
  "title": "Nexora — Website Builder",
  "meta_description": "Build modern websites quickly with Nexora.",
  "keywords": ["website builder", "ai copilot"]
}
```

## 14. `GET /api/v1/usage`
**Response `200 OK`:**
```json
{
  "org_id": "org_a",
  "total_requests": 5,
  "prompt_tokens": 1200,
  "completion_tokens": 600,
  "total_tokens": 1800,
  "total_cost_usd": 0.0063,
  "cache_hits": 1,
  "unknown_usage_requests": 0,
  "remaining_credits": 500,
  "source": "nexora_core"
}
```

## 15. Standard Error Response (`401`, `403`, `404`, `409`, `422`, `429`, `502`, `503`)
```json
{
  "error": {
    "code": "UNAUTHENTICATED",
    "message": "Missing or malformed Authorization Bearer token.",
    "request_id": "req_0123456789abcdef",
    "details": []
  }
}
```
