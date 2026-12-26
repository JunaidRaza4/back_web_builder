# Authentication Guide — Nexora Agentic AI Backend

## Overview
All endpoints except `GET /api/v1/health` and `GET /api/v1/ready` require an `Authorization` header:

```http
Authorization: Bearer <YOUR_ACCESS_TOKEN>
```

The backend declares the OpenAPI security scheme **`BearerAuth`** (`type: http`, `scheme: bearer`), so Swagger UI displays the **Authorize** button and lock icons on all protected routes.

## Supported Backend Auth Modes (`AUTH_MODE`)

| Mode | Environment | How Tokens Are Verified |
| :--- | :--- | :--- |
| `introspect` (default) | Staging / Production | Calls Nexora Core `POST /core/api/auth/introspect` with the service token. Supports opaque or JWT tokens. |
| `jwks` | Staging / Production | Verifies RS256/ES256 JWT signatures against `AUTH_JWKS_URL` (optional `AUTH_ISSUER`, `AUTH_AUDIENCE`). |
| `hs256_dev` | **Development / Test ONLY** | Verifies HS256 JWT using `AUTH_JWT_SECRET`. Automatically blocked outside `development` / `test`. |

## Required Claims / Permissions
The validated token must resolve to:
- `sub` (or `user_id`)
- `org_id` (or `tenant_id`)
- `permissions` (list of strings):
  - `templates:read` — required for `GET /api/v1/templates` and `GET /api/v1/templates/{template_id}`
  - `sites:edit` — required for Copilot edits, batch, proposal PATCH, approve, undo, content, SEO, and media requests
- Roles `"admin"` or `"owner"` bypass individual permission checks.

> **Security Rule:** Never send `user_id`, `org_id`, or `roles` in the request body as proof of identity. The backend derives tenant context strictly from the validated Bearer token.

## Error Codes
- `401 UNAUTHENTICATED` — Missing, malformed, invalid, or expired token.
- `403 FORBIDDEN` — Missing permission or cross-tenant site access.
- `404 NOT_FOUND` — Task ID not found or belongs to another organization (tenant isolation).
- `429 RATE_LIMITED` — Exceeded `RATE_LIMIT_REQUESTS_PER_MINUTE` (default: 30/min per `org_id:user_id`).
- `503 INTEGRATION_NOT_CONFIGURED` — Required Core Auth / API / provider is not configured.
