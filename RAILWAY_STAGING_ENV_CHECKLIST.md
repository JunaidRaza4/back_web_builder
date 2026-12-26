# Railway Staging Environment Variables Checklist

Set these variables in the Railway Staging service **Variables** tab. **Never commit or paste real secret values into documentation or frontend code.**

## 1. Application & Server
| Variable | Required? | Recommended Staging Value / Format | Purpose |
| :--- | :---: | :--- | :--- |
| `APP_ENV` | **Yes** | `staging` | Disables `hs256_dev` auth and enforces staging safety |
| `APP_NAME` | Optional | `nexora-ai-backend` | Service name in `/health` and logs |
| `APP_VERSION` | Optional | `0.1.0` | Version returned by `/health` |
| `API_PREFIX` | Optional | `/api/v1` | REST API route prefix |
| `LOG_LEVEL` | Optional | `INFO` | Structured JSON log level |
| `ENABLE_DOCS` | Optional | `true` | Enables `/docs` & `/openapi.json` on staging (automatically disabled in `production`) |
| `PORT` | Auto | Injected by Railway | FastAPI binds to `${PORT:-8000}` |

## 2. Database (AI Backend Task & Audit DB — NOT Nexora Core DB)
| Variable | Required? | Format | Purpose |
| :--- | :---: | :--- | :--- |
| `DATABASE_URL` | **Yes (Staging)** | `${{Postgres.DATABASE_URL}}` | Railway PostgreSQL URL (`postgres://` / `postgresql://` auto-normalized to `postgresql+asyncpg://`) |

## 3. Gemini Hosted LLM & Pricing
| Variable | Required? | Format / Value | Purpose |
| :--- | :---: | :--- | :--- |
| `LLM_PROVIDER` | **Yes** | `gemini` | Hosted LLM adapter |
| `LLM_REASONING_MODEL` | **Yes** | `gemini-4-hydrogen` | Reasoning route (`RequirementAnalyzer`) |
| `LLM_CODING_MODEL` | **Yes** | `gemini-4-hydrogen` | Coding route (`EditingAgent`, `WebsitePlanner`) |
| `LLM_API_KEY` | **Yes** | `<YOUR_GEMINI_API_KEY>` | Secret Gemini API key |
| `LLM_MODEL_PRICING_JSON` | **Yes** | `{"gemini-4-hydrogen":{"input_per_1k":0.0015,"output_per_1k":0.0075}}` | Per-1K-token USD cost calculation |
| `LLM_TIMEOUT_SECONDS` | Optional | `25.0` | HTTP timeout for LLM calls |
| `LLM_MAX_RETRIES` | Optional | `2` | Bounded retry count |
| `LLM_MAX_CONTEXT_CHARS` | Optional | `12000` | Context pruning budget |

## 4. Authentication (NEVER use `hs256_dev` on public staging)
| Variable | Required? | Format / Value | Purpose |
| :--- | :---: | :--- | :--- |
| `AUTH_MODE` | **Yes** | `introspect` or `jwks` | Token verification mode (`hs256_dev` is blocked in `staging`) |
| `AUTH_JWKS_URL` | If `jwks` | `https://<core-host>/.well-known/jwks.json` | Public JWKS endpoint for RS256/ES256 JWT verification |
| `AUTH_ISSUER` | Optional | `https://<core-host>` | Expected JWT `iss` claim |
| `AUTH_AUDIENCE` | Optional | `<audience>` | Expected JWT `aud` claim |

## 5. Nexora Core Platform (External Dependency)
| Variable | Required? | Format | Purpose |
| :--- | :---: | :--- | :--- |
| `NEXORA_CORE_BASE_URL` | **Yes for Core routes** | `https://<nexora-core-staging-url>` | Base URL for all Core Platform adapters (leave empty if Core is not ready yet; Core routes will return `503`) |
| `NEXORA_SERVICE_TOKEN` | **Yes for `introspect`/usage** | `<CORE_SERVICE_TOKEN>` | Service-to-service Bearer token |
| `NEXORA_TIMEOUT_SECONDS` | Optional | `10.0` | Core API read timeout |
| `NEXORA_CONNECT_TIMEOUT_SECONDS` | Optional | `3.0` | Core API connect timeout |
| `NEXORA_MAX_RETRIES` | Optional | `2` | Retries for idempotent requests only |

## 6. CORS
| Variable | Required? | Format | Purpose |
| :--- | :---: | :--- | :--- |
| `CORS_ALLOWED_ORIGINS` | **Yes** | `https://staging-frontend.example.com,http://localhost:3000` | Comma-separated explicit origins (no `*` in production) |

## 7. Optional Redis & Image Provider
| Variable | Required? | Format | Purpose |
| :--- | :---: | :--- | :--- |
| `REDIS_URL` | Optional | `${{Redis.REDIS_URL}}` | Distributed TTL cache & rate limiting (falls back to in-process if empty) |
| `CACHE_TTL_SECONDS` | Optional | `60` | TTL cache duration |
| `RATE_LIMIT_REQUESTS_PER_MINUTE` | Optional | `30` | Per-user/org rate limit |
| `IMAGE_PROVIDER` | Optional | `<provider>` | Required only for `POST /api/v1/media/requests` (returns `503` otherwise) |
| `IMAGE_API_KEY` | Optional | `<IMAGE_API_KEY>` | Secret key for image provider |
