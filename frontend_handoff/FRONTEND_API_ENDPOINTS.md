# Frontend API Endpoints Quick Reference

Exact list of **17 registered endpoints** on the Nexora Agentic AI Backend (prefix `/api/v1`).

| # | Method | Path | Auth | Frontend Screen / Action | Current Verification Status |
| ---: | :--- | :--- | :--- | :--- | :--- |
| 1 | `GET` | `/api/v1/health` | Public | Health check | **PASS** (live local + pytest) |
| 2 | `GET` | `/api/v1/ready` | Public | Dependency readiness check | **PASS** (live local + pytest) |
| 3 | `GET` | `/api/v1/templates` | Bearer (`templates:read`) | Template gallery / search | **CORE BLOCKED** (mock verified in pytest) |
| 4 | `GET` | `/api/v1/templates/{template_id}` | Bearer (`templates:read`) | Template detail modal | **CORE BLOCKED** (adapter ready) |
| 5 | `POST` | `/api/v1/copilot/requests` | Bearer (`sites:edit`) | Copilot chat input | **CORE BLOCKED** (mock verified; live Gemini verified) |
| 6 | `POST` | `/api/v1/copilot/batch` | Bearer (`sites:edit`) | Multi-change prompt batch | **CORE BLOCKED** (mock verified in pytest) |
| 7 | `POST` | `/api/v1/copilot/generate` | Bearer | Template-first plan wizard | **CORE BLOCKED** (mock verified; returns `WebsitePlan` only) |
| 8 | `GET` | `/api/v1/copilot/requests/{request_id}` | Bearer | Poll task status | **PASS** (AI DB; mock verified) |
| 9 | `GET` | `/api/v1/copilot/requests/{request_id}/preview` | Bearer | Show JSON diff preview | **PASS** (AI DB; mock verified) |
| 10 | `PATCH` | `/api/v1/copilot/requests/{request_id}/proposal` | Bearer (`sites:edit`) | Edit pending proposal before saving | **CORE BLOCKED** (mock verified in pytest) |
| 11 | `POST` | `/api/v1/copilot/requests/{request_id}/approve` | Bearer (`sites:edit`) | Approve & Save button | **CORE BLOCKED** (mock verified in pytest) |
| 12 | `POST` | `/api/v1/copilot/requests/{request_id}/reject` | Bearer | Reject button | **PASS** (AI DB; mock verified) |
| 13 | `POST` | `/api/v1/copilot/requests/{request_id}/undo` | Bearer (`sites:edit`) | Undo applied AI edit | **CORE BLOCKED** (mock verified in pytest) |
| 14 | `POST` | `/api/v1/content/generate` | Bearer (`sites:edit`) | AI Copywriter helper | **CORE BLOCKED** (requires Core `sites` check + Gemini) |
| 15 | `POST` | `/api/v1/seo/suggestions` | Bearer (`sites:edit`) | SEO suggestions helper | **CORE BLOCKED** (requires Core `sites`/`pages` + Gemini) |
| 16 | `POST` | `/api/v1/media/requests` | Bearer (`sites:edit`) | AI image search/gen | **CORE BLOCKED** (`503` — no `IMAGE_PROVIDER`) |
| 17 | `GET` | `/api/v1/usage` | Bearer | Org AI usage / cost dashboard | **PASS** (AI DB works; Core credits optional) |
