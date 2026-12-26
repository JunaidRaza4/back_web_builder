# Nexora Agentic AI Backend

Modular FastAPI backend for the Nexora Website Builder Agentic AI Copilot.

## Quick Start

1. **Create virtual environment & install dependencies**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\pip.exe install -e ".[dev]"
   ```
2. **Configure environment**
   ```powershell
   Copy-Item .env.example .env
   ```
   Edit `.env` with your `NEXORA_CORE_BASE_URL`, `AUTH_MODE`, `LLM_PROVIDER`, `LLM_MODEL`, and `LLM_API_KEY`.
3. **Run the server**
   ```powershell
   .\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
   ```
4. **Verify health & docs**
   - Health: `GET http://localhost:8000/api/v1/health`
   - Readiness: `GET http://localhost:8000/api/v1/ready`
   - Swagger UI (non-prod): `http://localhost:8000/docs`
5. **Run automated tests**
   ```powershell
   .\.venv\Scripts\pytest.exe -v
   ```

## Documentation
- [Frontend Integration Guide](docs/FRONTEND_INTEGRATION.md)
- [Core API Contracts](docs/CORE_API_CONTRACTS.md)
