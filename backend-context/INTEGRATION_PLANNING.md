# Integration Planning: Pre-Frontend Backend HLD Verification

**Created:** 2026-12-02  
**Workspace:** `ChatGPT-App-Cluster-Context-Engineering/`  
**Scope:** Verify all Backend APIs, PostgreSQL persistence, Alembic migrations, Redis cache/rate-limiting, LLM orchestration, rich tools, and FE-facing HTTP/SSE contracts against [HLD-BACKEND.md](./docs/HLD-BACKEND.md), [HLD-FRONTEND.md](./docs/HLD-FRONTEND.md), [PLANNING.md](./PLANNING.md), and [TASK.md](./TASK.md) **before** starting Frontend development (`Phase F1`–`F3`).

---

## 1. Tech Lead Rules of Engagement (This Phase Only)

1. **Preserve Original Plans:** Do **not** modify `PLANNING.md`, `TASK.md`, `backend/PLANNING.md`, or `backend/TASK.md`.
2. **Logging Remediation First:** Audit missing structured logs across `backend/app/`, document observations in [INTEGRATION_TASKS.md](./INTEGRATION_TASKS.md), and add clean, non-sensitive structured logs before running the integration suite so behavior is verifiable from logs.
3. **Integration Tests Only (No App Bug-Fixing):** Write and execute all missing phase/HLD integration tests. Do not alter application business logic if a test uncovers a behavioral gap—capture the exact pass/fail outcome, log evidence, and brief root cause with file/line citations in [docs/INTEGRATION-TEST-REPORT.md](./docs/INTEGRATION-TEST-REPORT.md) for the next agent.
4. **Tech Lead Scoping by Phase:** Skip pure architectural scaffolding/config setup phases that are appropriately covered by unit tests or static checks (e.g., `uv` pin, `pyproject.toml`, `.env.example`, ABC interfaces, `Dockerfile` syntax). Focus integration tests on **cross-boundary runtime behavior** (HTTP ↔ FastAPI ↔ Middleware ↔ Services ↔ Repositories ↔ PostgreSQL ↔ Redis ↔ Ollama/Mock LLM).

---

## 2. Phase-by-Phase Integration Test Plan

| Phase | Arch Setup Skipped (No Integration Needed) | Existing Integration Tests | New Integration Tests Planned | Phase Total |
| :--- | :--- | :---: | :---: | :---: |
| **Phase B1** (Foundation, Schema, Migrations & Auth) | `pyproject.toml`, `uv` Python 3.12 pin, `.env.example`, `Settings` unit defaults, `JsonFormatter` unit formatting | 13 (`test_auth_api.py`: 6, `test_db_schema.py`: 7) | **6** (`test_core_http_and_migrations.py`: 4, `test_auth_api.py` edge cases: 2) | **19** |
| **Phase B2** (Settings, Conversations, Search/Filter, Export & Messages) | Pydantic DTO schemas, repository class boilerplate | 25 (`test_settings_api.py`: 15, `test_conversations_api.py`: 5, `test_messages_api.py`: 4, `test_message_truncation_pg.py`: 1) | **7** (`test_settings_api.py`: 1, `test_conversations_api.py`: 4, `test_messages_api.py`: 2) | **32** |
| **Phase B3** (LLM Layer, Streaming, Rich Tools, Abort, Edit/Regen) | `BaseLLMProvider` ABC, `tools/__init__.py` | 9 (`test_models_api.py`: 3, `test_chat_stream_api.py`: 4, `test_chat_stream_abort_api.py`: 1, `test_live_ollama_api.py`: 1) | **11** (`test_ollama_wire_and_tools_api.py`: 2, `test_tools_and_sanitization_api.py`: 3, `test_chat_flows_edge_api.py`: 2, `test_chat_stream_abort_api.py`: 2, `test_live_ollama_api.py`: 2) | **20** (17 offline + 3 `@pytest.mark.live_ollama`) |
| **Phase B4** (Redis Cache, JWT Blocklist, Rate Limiter, Telemetry & Health) | `.dockerignore` (`backend/Dockerfile` tested via live Docker deploy) | 13 (`test_cache_and_revocation.py`: 5, `test_rate_limit_and_telemetry.py`: 4, `test_health_api.py`: 4) | **6** (`test_b4_resilience_edge_api.py`: 3, `test_deployed_docker_api.py`: 3) | **19** |
| **Phase F1–F3 Prep** (FE-Facing BE Contract Readiness) | React components, MUI theme, Recharts, DOMPurify, Vite proxy | 0 | **2** (`test_frontend_contract_e2e.py`: SSE & Sync full-journey FE API contracts) | **2** |
| **TOTAL** | — | **60** | **32** | **92** (89 offline/Docker + 3 live_ollama) |

---

## 3. Target Integration Test Modules (`backend/tests/integration/`)

All test files remain strictly `< 500` LOC per `AGENTS.md`:
- `tests/integration/test_core_http_and_migrations.py` *(new — Phase B1)*: CORS preflight & exposed headers, `X-Request-ID` + unhandled `500` envelope, ASGI lifespan startup/shutdown, Alembic `upgrade head` → `downgrade base` → `upgrade head` + CLI `run_seed()` idempotency.
- `tests/integration/api/v1/test_auth_api.py` *(extended — Phase B1)*: Tampered JWT / non-Bearer header, double logout (`401`), default `CacheService` revocation path.
- `tests/integration/api/v1/test_settings_api.py` *(extended — Phase B2)*: `system_prompt` 4000-char exact boundary (`200`), `enable_thinking` & `stream_responses` round-trip persistence.
- `tests/integration/api/v1/test_conversations_api.py` *(extended — Phase B2)*: Combined filter + invalid date/pagination `422` + same-user `404`, rich-block/thinking/stopped/empty export (`.md`/`.json`), Unicode/unsafe title `Content-Disposition` sanitization.
- `tests/integration/api/v1/test_messages_api.py` *(extended — Phase B2)*: Chat turn `updated_at` bump reordering `GET /conversations`, empty thread `GET /messages`, feedback on `user` vs `system`/`tool`.
- `tests/integration/api/v1/test_ollama_wire_and_tools_api.py` *(new — Phase B3)*: Full FastAPI → `OllamaProvider` (`MockTransport`) `/api/chat` wire contract (`think=false`/`true`, `num_ctx=4096`, `temperature`, 16-msg window preserving `system_prompt`, multi-round tool replay, HTTP 500/malformed NDJSON/timeout handling), self-healing tool arg repair + malformed tool recovery + `MAX_TOOL_ITERATIONS=3` cap, Markdown image URL sanitization + SVG XSS escaping + deterministic 3-chip fallback in SSE & Sync.
- `tests/integration/api/v1/test_chat_stream_api.py` *(extended — Phase B3)*: Model precedence (`request > conversation > user_settings`), auto-title truncation (`>60` chars) & custom title preservation, SSE `edit_message_id` truncation + 404/422 edge cases.
- `tests/integration/api/v1/test_chat_stream_abort_api.py` *(extended — Phase B3)*: Pre-token empty abort (`content=""`, `is_stopped=True`, no fallback choices) and abort during `POST .../regenerate/stream`.
- `tests/integration/api/v1/test_live_ollama_api.py` *(extended — Phase B3)*: Live `gemma4:e2b` sync `/messages` and `/regenerate/stream` + `enable_thinking` toggle.
- `tests/integration/api/v1/test_cache_and_revocation.py` *(extended — Phase B4)*: Cache invalidation on `DELETE /conversations/{id}`, `POST .../messages/stream`, and `edit_message_id`.
- `tests/integration/api/v1/test_rate_limit_and_telemetry.py` *(extended — Phase B4)*: Shared `/auth/*` IP quota (`register`/`login`/`me`/`logout`) + `X-Real-IP` fallback, sync `POST .../regenerate` rate-limit headers & `429`.
- `tests/integration/api/v1/test_frontend_contract_e2e.py` *(new — Phase F1–F3 Prep)*: Full sequential FE user journeys (SSE mode & Sync mode + CORS + Auth + Models badge + Settings + Search + Export + Logout `jti` invalidation).

---

## 4. Missing Logging Audit Observations (To Fix Before Writing Tests)

1. **`app/core/logging.py` (`RequestIDMiddleware`):** Propagates `X-Request-ID` but never emits structured request completion logs (`method`, `path`, `status_code`, `duration_ms`).
2. **`app/main.py` (`_register_exception_handlers`):** Logs unhandled `500` exceptions, but `AppException`, `StarletteHTTPException`, and `RequestValidationError` emit no structured log entry (`code`, `status_code`, `path`, `request_id`).
3. **`app/services/auth_service.py` & `app/core/dependencies.py`:** Zero logging on registration, login success/failure (`401`/`403`), logout `jti` revocation, or `get_current_user` token/revocation rejections.
4. **`app/services/settings_service.py`, `conversation_service.py`, `export_service.py`, `message_service.py`:** Zero logging on cache hit/miss/invalidation, settings auto-creation, resource CRUD, `NotFoundError` ownership rejections, or exports.
5. **`app/services/chat_stream_service.py` & `chat_turn_runner.py`:** Zero logging on turn preparation (resolved model, auto-title, truncation count), tool calls (`name`, `success`, `latency_ms`), client abort (`is_stopped=True`), LLM provider failures, or final `token_usage` telemetry.
6. **`app/llm/ollama_provider.py` & `app/llm/tools/registry.py` & `app/llm/tool_parser.py`:** Missing logs on `/api/chat` stream start/failure/window truncation, tool validation/parse repairs, fenced chart extraction, and unsafe Markdown image stripping.
7. **`app/core/rate_limiter.py`:** Logs Redis fail-open errors, but does not log `429` rate-limit enforcement events (`key`, `limit`, `retry_after`).
