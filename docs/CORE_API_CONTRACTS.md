# Nexora Core Platform Integration Contracts

These are the external HTTP contracts expected by `app/integrations/nexora/`. Until the Nexora Core team confirms exact URLs and deploys staging endpoints, all automated tests mock these contracts using `respx`.

| Adapter | Expected Method & Path | Purpose |
| :--- | :--- | :--- |
| `NexoraAuthAdapter` | `POST /core/api/auth/introspect` | Validate Bearer token when `AUTH_MODE=introspect` |
| `NexoraTemplatesAdapter` | `GET /core/api/templates` | Search/filter template catalog |
| `NexoraTemplatesAdapter` | `GET /core/api/templates/{template_id}` | Fetch single template details |
| `NexoraSitesAdapter` | `GET /core/api/sites/{site_id}` | Fetch site metadata, `org_id`, `revision`, and pages |
| `NexoraSitesAdapter` | `GET /core/api/sites/{site_id}/pages/{page_id}` | Fetch page component tree |
| `NexoraSitesAdapter` | `GET /core/api/schemas/components` | Fetch allowed component types/properties |
| `NexoraEditorAdapter` | `POST /core/api/sites/{site_id}/editor/actions` | Apply validated actions (`Idempotency-Key` required) |
| `NexoraEditorAdapter` | `POST /core/api/sites/{site_id}/editor/undo` | Undo applied action via `undo_token` |
| `NexoraMediaAdapter` | `POST /core/api/media/import` | Import approved media into Core CDN |
| `NexoraUsageAdapter` | `GET /core/api/orgs/{org_id}/usage` | Fetch remaining credits |
| `NexoraUsageAdapter` | `POST /core/api/orgs/{org_id}/usage/consume` | Report AI token/credit consumption |
