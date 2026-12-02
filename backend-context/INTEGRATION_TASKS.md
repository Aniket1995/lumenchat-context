# Integration Tasks: Pre-Frontend Backend HLD Verification

**Date Created:** 2026-12-02  
**Plan Reference:** [INTEGRATION_PLANNING.md](./INTEGRATION_PLANNING.md)  
**Target:** Verify all Backend HLDs & Phase B1–B4 + FE-prep API contracts via integration tests and structured logs before starting Frontend (`Phase F1`).

---

## Step 1: Logging Audit & Remediation (Before Writing Integration Tests)
- [x] **LOG-1** Update `backend/app/core/logging.py` (`RequestIDMiddleware` structured request completion log: `method`, `path`, `status_code`, `duration_ms`) and `backend/app/main.py` (structured warning/info logs on `AppException`, `StarletteHTTPException`, `RequestValidationError`).
- [x] **LOG-2** Add structured non-sensitive logs to `backend/app/core/dependencies.py` (`get_current_token_payload`, `get_current_user`, `rate_limit_auth`, `rate_limit_chat`), `backend/app/core/rate_limiter.py` (`429` rejection log), and `backend/app/services/auth_service.py` (`register`, `login`, `logout`).
- [x] **LOG-3** Add structured logs to `backend/app/services/settings_service.py`, `conversation_service.py`, `export_service.py`, and `message_service.py` (cache hit/miss/invalidation, CRUD, 404 ownership miss, export).
- [x] **LOG-4** Add structured logs to `backend/app/services/chat_stream_service.py`, `chat_turn_runner.py`, `chat_helpers.py`, `app/llm/ollama_provider.py`, `app/llm/tools/registry.py`, and `app/llm/tool_parser.py` (turn setup, model resolution, truncation, tool repair/execution, abort, telemetry, Ollama `/api/chat` start/error).

## Step 2: Phase-by-Phase Integration Test Implementation
- [x] **INT-B1** Create `backend/tests/integration/test_core_http_and_migrations.py` (CORS preflight/headers, `X-Request-ID` & 500 envelope, lifespan startup/shutdown, Alembic `upgrade`/`downgrade`/`upgrade` + CLI `run_seed()`). Extend `test_auth_api.py` (tampered/malformed JWT, double logout, default `CacheService` logout).
- [x] **INT-B2** Extend `test_settings_api.py` (4000-char `system_prompt` boundary & toggles), `test_conversations_api.py` (combined filters, 422/404 edges, rich/thinking/stopped/empty exports, safe `Content-Disposition`), and `test_messages_api.py` (`updated_at` bump ordering, empty messages, user-message feedback).
- [x] **INT-B3** Create `backend/tests/integration/api/v1/test_ollama_wire_and_tools_api.py` (`OllamaProvider` HTTP wire contract via `MockTransport`, self-healing parser, `MAX_TOOL_ITERATIONS=3`, image sanitization, SVG XSS escaping, 3-chip fallback). Extend `test_chat_stream_api.py` (model precedence, auto-title truncation/preservation, SSE edit-and-resend + error guards), `test_chat_stream_abort_api.py` (pre-token empty abort + `/regenerate/stream` abort), and `test_live_ollama_api.py` (sync `/messages`, `/regenerate/stream`, `enable_thinking`).
- [x] **INT-B4** Extend `test_cache_and_revocation.py` (`DELETE` / SSE stream / edit cache invalidation) and `test_rate_limit_and_telemetry.py` (shared auth IP bucket, `X-Real-IP`, sync `/regenerate` rate limit).
- [x] **INT-FE** Create `backend/tests/integration/api/v1/test_frontend_contract_e2e.py` (full SSE & Sync FE user journeys).
- [x] **DOCKER-DEPLOY** Create Docker deployment scripts (`scripts/deploy-backend.sh`, `scripts/stop-backend.sh`, `scripts/logs-backend.sh`), deploy `chatgpt_clone_backend`, and add live HTTP/SSE integration suite `backend/tests/integration/test_deployed_docker_api.py`.

## Step 3: Run Integration Suite, Inspect Logs & Report Findings
- [x] **RUN-1** Run `uv run ruff check app tests` and `uv run pytest tests/integration/ -v -m "not live_ollama"` capturing full structured JSON logs to log artifact.
- [x] **RUN-2** Run `uv run pytest tests/integration/api/v1/test_live_ollama_api.py -v -m live_ollama` against local `gemma4:e2b` capturing live Ollama logs.
- [x] **REPORT** Write `docs/INTEGRATION-TEST-REPORT.md` documenting logging fixes, test execution results by phase, what worked vs. what failed with brief root causes & file/line citations for the next agent.
