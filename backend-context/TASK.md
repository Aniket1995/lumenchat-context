# Iteration 2 (`itr2`): Backend Detailed Tasks, Subtasks & >= 85% Coverage Plan

**Created:** 2026-12-01  
**Target Directory:** `backend/`  
**Phase Plan:** [./PLANNING.md](./PLANNING.md) | **HLD:** [../docs/HLD-BACKEND.md](../docs/HLD-BACKEND.md) | **Rules:** [../AGENTS.md](../AGENTS.md)  
**Coverage Target:** `pytest --cov=app --cov-report=term-missing --cov-fail-under=85` at **every** phase exit.

---

## Phase B1 — Foundation, Docker Infra, DB Schema, Migrations & Auth

### Task B1.1 — Project Scaffolding, Docker Infra, Config & Global Error Handlers
- [x] **B1.1.1** Pin Python `3.12` (`uv python pin 3.12`), create `backend/pyproject.toml` (`fastapi`, `uvicorn[standard]`, `sqlalchemy[asyncio]`, `asyncpg`, `alembic`, `pydantic-settings`, `redis`, `cachetools`, `pwdlib[argon2]`, `pyjwt`, `httpx`; dev: `pytest`, `pytest-asyncio`, `pytest-cov`, `ruff`, `aiosqlite` / `testcontainers` or test Postgres).
- [x] **B1.1.2** Finalize Docker infrastructure (`docker-compose.yml` at project root with `postgres:16-alpine` on host port `5433`, `redis:7-alpine` on `6379`, `backend` profile; `backend/Dockerfile`, `backend/.dockerignore`, `backend/.env.example`) and bring up Postgres + Redis containers.
- [x] **B1.1.3** Implement `app/core/config.py` (`Settings` via `pydantic-settings`, `APP_ENV`, `CORS_ORIGINS`, `ACCESS_TOKEN_EXPIRE_MINUTES=60`, `OLLAMA_NUM_CTX=4096`, `MAX_HISTORY_MESSAGES=16`, non-dev `JWT_SECRET_KEY` startup guard).
- [x] **B1.1.4** Implement `app/core/logging.py` (structured JSON formatter + `ContextVar` `request_id` + `X-Request-ID` middleware) and `app/core/exceptions.py` (`AppException` hierarchy: `UnauthorizedError`, `ForbiddenError`, `NotFoundError`, `ConflictError`, `RateLimitError`, `LLMProviderError`).
- [x] **B1.1.5** Implement `app/main.py` factory (`CORSMiddleware` exposing `X-Request-ID`, `X-RateLimit-*`, `Content-Disposition`; global handlers normalizing `AppException`, `HTTPException`, `RequestValidationError`, and `Exception` into `{detail, code, request_id}`).
- [x] **B1.1.T (Unit Tests — Target >= 90% on `core/config.py`, `logging.py`, `exceptions.py`):**
  - `tests/unit/core/test_config_and_exceptions.py`:
    - Default env loading & `CORS_ORIGINS` parsing.
    - Non-dev (`APP_ENV="production"`) raises `ValueError` on insecure/missing `JWT_SECRET_KEY`.
    - Request ID propagation (`X-Request-ID` echoed or generated UUID).
    - Global exception handlers emit `{detail, code, request_id}` for `AppException`, `HTTPException`, `422 RequestValidationError`, and unhandled `500 Exception`.

### Task B1.2 — Async SQLAlchemy Models, Sequence Ordering, Alembic & Idempotent Seed
- [x] **B1.2.1** Implement `app/db/base.py` (`DeclarativeBase`, UUID PK & timestamp mixins) and `app/db/session.py` (`create_async_engine`, `async_sessionmaker`, `get_db_session` dependency).
- [x] **B1.2.2** Implement `app/models/user.py` (`User`, `UserSettings` w/ `temperature` check `0.0–2.0`, `theme_mode` default `"dark"`, `default_model="gemma4:e2b"`), `app/models/conversation.py` (`Conversation` w/ `(user_id, is_pinned DESC, updated_at DESC)` index), and `app/models/message.py` (`Message` w/ `sequence` `BIGINT Identity()`, `clock_timestamp()` `created_at`, `(conversation_id, sequence ASC)` index, `rich_blocks`, `token_usage`, `is_stopped`, `feedback`).
- [x] **B1.2.3** Initialize async Alembic (`backend/alembic.ini`, `alembic/env.py`) and generate initial schema migration (`0001_initial_schema.py`).
- [x] **B1.2.4** Implement idempotent `app/db/seed.py` (`python -m app.db.seed`, safe on re-run; seeds demo user + settings + rich sample conversation with Markdown table, list, syntax-highlighted code, `ChartBlock`, `ImageBlock` SVG diagram, and `ChoicesBlock`).
- [x] **B1.2.T (Unit & Schema Tests — Target >= 85% on `models/`, `db/`):**
  - `tests/unit/repositories/test_models_schema.py`:
    - Default column values (`theme_mode="dark"`, `temperature=0.7`, `is_stopped=False`, `title="New Chat"`).
    - Foreign key cascade delete (`User` -> `UserSettings` / `Conversation` -> `Message`).
    - Same-transaction multi-message insert preserves strict monotonic `sequence` ordering.
    - `seed.py` idempotency test (running twice creates 0 duplicates).

### Task B1.3 — Auth, Security & Ownership Dependencies
- [x] **B1.3.1** Implement `app/core/security.py` (`hash_password` / `verify_password` via `pwdlib[argon2]`, `create_access_token` with `sub`, `jti`, `exp`, `decode_access_token`).
- [x] **B1.3.2** Implement `app/schemas/auth.py` (`RegisterRequest` min 8 chars password, `LoginRequest`, `UserOut`, `AuthTokenResponse`).
- [x] **B1.3.3** Implement `app/repositories/user_repository.py` (`get_by_email`, `get_by_id`, `create_user_with_default_settings`).
- [x] **B1.3.4** Implement `app/services/auth_service.py` (`register` -> `409 Conflict` on duplicate email, `login` -> `401` bad creds / `403` inactive, `logout` -> records `jti` revocation hook) and `app/core/dependencies.py` (`get_current_user` validating Bearer token + revocation + `is_active`).
- [x] **B1.3.5** Implement `app/api/v1/endpoints/auth.py` (`POST /register`, `POST /login`, `POST /logout`, `GET /me`) and wire `/api/v1` router.
- [x] **B1.3.T (Unit & Integration Tests — Target >= 90% on `security.py`, `auth_service.py`, `auth.py`):**
  - `tests/unit/core/test_security.py`: Argon2id hash/verify, wrong password `False`, JWT decode success, expired token error, tampered signature error, missing `jti`/`sub` error.
  - `tests/unit/services/test_auth_service.py`: Duplicate email `ConflictError`, wrong password `UnauthorizedError`, inactive user `ForbiddenError`, logout calls blocklist.
  - `tests/integration/api/v1/test_auth_api.py`: Full `register` (`201` + auto-created `user_settings`), duplicate `register` (`409`), `login` (`200`/`401`/`403`), `/me` (`200`/`401`), `logout` (`200`) -> subsequent `/me` (`401`).

### Task B1.4 — Phase B1 Verification Gate
- [x] Run `cd backend && uv run pytest --cov=app --cov-report=term-missing --cov-fail-under=85` and `uv run ruff check app tests`.

---

## Phase B2 — Core REST APIs (Settings, Conversations, Search/Filter, Export & Messages)

### Task B2.1 — User Settings CRUD
- [x] **B2.1.1** Implement `app/schemas/settings.py` (`SettingsOut`, `SettingsUpdate` validating `theme_mode`, `temperature` `0.0–2.0`, `system_prompt` `<= 4000` chars).
- [x] **B2.1.2** Implement `app/repositories/settings_repository.py` (`get_by_user_id`, `upsert_for_user`).
- [x] **B2.1.3** Implement `app/services/settings_service.py` and `app/api/v1/endpoints/settings.py` (`GET /settings`, `PATCH /settings`).
- [x] **B2.1.T (Unit & Integration Tests — Target >= 90%):**
  - `tests/unit/services/test_settings_service.py`: Auto-create fallback if missing, partial `PATCH` preserves untouched fields, boundary checks (`0.0`, `2.0`, invalid `-0.1` / `2.1`).
  - `tests/integration/api/v1/test_settings_api.py`: Unauthenticated `401`, `GET` defaults, `PATCH` persistence, `422` invalid `temperature` or `system_prompt` > 4000 chars.

### Task B2.2 — Conversations CRUD, Search, Date-Filter & Export
- [x] **B2.2.1** Implement `app/schemas/conversation.py` (`ConversationCreate`, `ConversationUpdate`, `ConversationOut`, `PaginatedConversations`).
- [x] **B2.2.2** Implement `app/repositories/conversation_repository.py` (all queries strictly scoped by `user_id`; `list_for_user` supporting `q` ILIKE, `from`/`to` `YYYY-MM-DD` inclusive `updated_at` bounds, `is_pinned DESC, updated_at DESC`, pagination; `bump_updated_at`).
- [x] **B2.2.3** Implement `app/services/conversation_service.py` (model defaults to `user_settings.default_model`, title defaults to `"New Chat"`, `404` on missing/foreign) and `app/services/export_service.py` (`.md` transcript + structured `.json`, handling `rich_blocks`).
- [x] **B2.2.4** Implement `app/api/v1/endpoints/conversations.py` (`GET/POST /conversations`, `GET/PATCH/DELETE /conversations/{id}`, `GET /conversations/{id}/export?format=md|json` with `Query(alias="from")`, `422` on invalid format, `Content-Disposition` header).
- [x] **B2.2.T (Unit & Integration Tests — Target >= 88%):**
  - `tests/unit/services/test_conversation_and_export.py`: Filter parameter mapping, missing/foreign returns `NotFoundError`, Markdown & JSON export formatting (including charts/images/stopped messages).
  - `tests/integration/api/v1/test_conversations_api.py`: Create, list sorting (`pinned` first), keyword `q`, `from`/`to` boundary filtering, rename/pin `PATCH`, `DELETE` (`204` + cascade), cross-user `GET/PATCH/DELETE/export` -> `404`, `.md` & `.json` download headers + invalid format `422`.

### Task B2.3 — Messages History, Feedback & Sequence Truncation
- [x] **B2.3.1** Implement `app/schemas/message.py` (`MessageOut`, `PaginatedMessages`, `FeedbackUpdate`).
- [x] **B2.3.2** Implement `app/repositories/message_repository.py`:
  - `list_visible_messages` (`role IN ('user', 'assistant')`, `ORDER BY sequence ASC`, paginated).
  - `create_message` (assigns `sequence` via DB `Identity()`, bumps `conversations.updated_at`).
  - `truncate_from_sequence(conversation_id, min_sequence)` (`DELETE ... WHERE sequence >= min_sequence`).
  - `get_preceding_user_message(conversation_id, before_sequence)` (for Regenerate).
  - `update_feedback`.
- [x] **B2.3.3** Implement `app/services/message_service.py` and `app/api/v1/endpoints/messages.py` (`GET /conversations/{id}/messages`, `PATCH /conversations/{id}/messages/{msg_id}/feedback`).
- [x] **B2.3.T (Unit & Integration Tests — Target >= 90%):**
  - `tests/unit/repositories/test_message_repo.py`: `sequence ASC` order, `tool`/`system` rows filtered out, `truncate_from_sequence` leaves earlier messages intact, preceding user lookup, feedback `"up"`/`"down"`/`None`.
  - `tests/integration/api/v1/test_messages_api.py`: Message pagination, feedback persistence & clearing (`null`), cross-user `404` isolation.

### Task B2.4 — Phase B2 Verification Gate
- [x] Run `cd backend && uv run pytest --cov=app --cov-report=term-missing --cov-fail-under=85` and `uv run ruff check app tests`.

---

## Phase B3 — Resilient LLM Layer (`gemma4:e2b` + Mock), Streaming & Rich Tools

### Task B3.1 — Provider Abstraction, `OllamaProvider`, `MockLLMProvider` & `/models`
- [x] **B3.1.1** Implement `app/llm/base.py` (`LLMChunk`, `LLMMessage`, `BaseLLMProvider` ABC).
- [x] **B3.1.2** Implement `app/llm/ollama_provider.py` (`httpx.AsyncClient` streaming `/api/chat`, `think=false` default unless `enable_thinking=true`, `num_ctx=4096`, `MAX_HISTORY_MESSAGES=16` slicing, `/api/tags` discovery, graceful timeouts/connection errors).
- [x] **B3.1.3** Implement `app/llm/mock_provider.py` (deterministic responses covering normal text, thinking tokens, fenced ```` ```chart ```` / `render_chart`, `render_diagram` SVG, `present_choices`, and multi-chunk slow streaming for abort tests).
- [x] **B3.1.4** Implement `app/api/v1/endpoints/models.py` (`GET /api/v1/models` returning active `provider`, `default_model`, `models[]`).
- [x] **B3.1.T (Unit & Integration Tests — Target >= 88%):**
  - `tests/unit/llm/test_ollama_provider.py`: Mocked `httpx.AsyncClient` NDJSON stream parsing (`token` + `thinking` + tool calls), `think` toggle payload check, 16-message history window truncation, timeout/HTTP 500 -> `LLMProviderError`, `/api/tags` parsing + unreachable fallback.
  - `tests/unit/llm/test_mock_provider.py`: Deterministic triggers for text, chart, diagram, choices, thinking.
  - `tests/integration/api/v1/test_models_api.py`: `GET /api/v1/models` schema & auth check.

### Task B3.2 — Canonical `RichBlock` Schemas, Tools & Self-Healing Parser
- [x] **B3.2.1** Implement `app/schemas/rich_block.py` (`ChartPayload`, `ChartSeries`, `ImagePayload`, `ChoiceItem`, `ChoicesPayload`, discriminated union `ChartBlock | ImageBlock | ChoicesBlock`) and `app/schemas/sse.py` (all 9 typed SSE event schemas).
- [x] **B3.2.2** Implement `app/llm/tools/chart_tool.py` (`render_chart`), `app/llm/tools/diagram_tool.py` (`render_diagram` using `html.escape()` on all dynamic text + allowlisted geometric SVG primitives), `app/llm/tools/choices_tool.py` (`present_choices`), and `app/llm/tools/registry.py`.
- [x] **B3.2.3** Implement `app/llm/tool_parser.py` (repairs stringified/fenced tool JSON, extracts fenced ```` ```chart ```` blocks into `ChartBlock`, validates Markdown image URLs `https://` / `/assets/` / `data:image/(png|jpeg|webp)`, strips unsafe schemes, generates deterministic 3-chip `ChoicesBlock` fallback).
- [x] **B3.2.T (Unit Tests — Target >= 92% on `llm/tools/` & `tool_parser.py`):**
  - `tests/unit/llm/test_tool_parser_and_tools.py`: Malformed/fenced/stringified tool JSON repair, invalid Pydantic tool arg handling, fenced ```` ```chart ```` extraction (valid + malformed fallback), `render_diagram` XSS escaping (`<script>` escaped), Markdown image URL allowlist/rejection (`javascript:` blocked), deterministic 3-chip fallback when model omits choices.

### Task B3.3 — SSE Streaming, Sync Send/Regenerate, Auto-Title & Client Abort
- [x] **B3.3.1** Implement `app/services/chat_stream_service.py` (orchestrates model precedence, `0ms` deterministic auto-title on `"New Chat"`, `edit_message_id` `sequence` truncation, Regenerate `sequence` truncation + preceding user lookup, bounded `MAX_TOOL_ITERATIONS=3` loop, typed SSE stream + `X-Accel-Buffering: no`, client `is_disconnected()` abort persisting `is_stopped=true`, sync JSON execution returning `{conversation_title, user_message, assistant_message}`, and `ChoicesBlock` persistence in `rich_blocks`).
- [x] **B3.3.2** Wire `POST /conversations/{id}/messages`, `POST /conversations/{id}/messages/stream`, `POST /conversations/{id}/messages/{msg_id}/regenerate`, and `POST /conversations/{id}/messages/{msg_id}/regenerate/stream` in `app/api/v1/endpoints/messages.py`.
- [x] **B3.3.T (Unit & Integration Tests — Target >= 88%):**
  - `tests/unit/services/test_chat_stream_service.py`: Ordered SSE event stream (`meta` -> `thinking` -> `tool_call` -> `tool_result` -> `rich_block` -> `token` -> `choices` -> `done`), `MAX_TOOL_ITERATIONS=3` cap, client disconnect abort mid-stream (`is_stopped=True` partial & empty), sync send & sync regenerate parity, `edit_message_id` invalid/foreign/assistant target errors (`404`/`422`), `0ms` auto-title trigger.
  - `tests/integration/api/v1/test_chat_stream_api.py`: Full SSE + sync send/regenerate + edit-and-resend + cross-user `404` isolation using `MockLLMProvider` + `@pytest.mark.live_ollama` smoke test against local `gemma4:e2b`.

### Task B3.4 — Phase B3 Verification Gate
- [x] Run `cd backend && uv run pytest --cov=app --cov-report=term-missing --cov-fail-under=85` and `uv run ruff check app tests`.

---

## Phase B4 — Two-Tier Redis Caching, Rate Limiting, Health Probes & Final BE Docker Gate

### Task B4.1 — Hybrid Redis + In-Memory Cache-Aside & JWT `jti` Blocklist
- [x] **B4.1.1** Implement `app/events/cache.py` (`CacheService` using `redis.asyncio` primary + bounded `cachetools.TTLCache` fail-open fallback).
- [x] **B4.1.2** Wire cache-aside & write invalidation into `SettingsService` (`v1:settings:{user_id}`), `ConversationService` (`v1:convs:{user_id}:default`), `MessageService` (`v1:conv:{user_id}:{conv_id}:msgs` **after** `user_id` ownership verification), and `AuthService` / `get_current_user` (`v1:jwt:blacklist:{jti}`).
- [x] **B4.1.T (Unit & Integration Tests — Target >= 90%):**
  - `tests/unit/events/test_cache_service.py`: Redis hit/miss/delete/prefix-invalidation, Redis connection failure automatic `TTLCache` fallback without raising, JWT blocklist check across both tiers.
  - `tests/integration/api/v1/test_cache_and_revocation.py`: Cache hit -> `PATCH` invalidation -> fresh DB read cycle, cross-user cache IDOR attempt returns `404`, logged-out JWT returns `401`.

### Task B4.2 — Sliding-Window Rate Limiter & Telemetry
- [x] **B4.2.1** Implement `app/core/rate_limiter.py` (Redis sorted-set `ZREMRANGEBYSCORE` + `ZCARD` sliding window + in-memory fallback; keys per `user_id` or trusted `X-Forwarded-For` / `X-Real-IP` on `/auth/*`; sets `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`; raises `RateLimitError` `429`).
- [x] **B4.2.2** Wire rate limiter dependency onto `/auth/*` and `/messages*` endpoints, and verify `token_usage` (`prompt_tokens`, `eval_tokens`, `ttft_ms`, `tokens_per_sec`, `cache_status`) persistence & `done` emission.
- [x] **B4.2.T (Unit & Integration Tests — Target >= 90%):**
  - `tests/unit/core/test_rate_limiter.py`: Window allowance, `429` trigger on limit+1, window expiry reset, `X-Forwarded-For` parsing, Redis-down fail-open to in-memory limiter, `RATE_LIMIT_ENABLED=False` bypass.
  - `tests/integration/api/v1/test_rate_limit_and_telemetry.py`: `X-RateLimit-*` header assertions, `429` JSON error envelope, `done.usage` telemetry verification.

### Task B4.3 — Health Probes, Container E2E Verification & Final Coverage Gate
- [x] **B4.3.1** Implement `app/api/health.py` (`GET /health/live` -> `200`, `GET /health/ready` verifying PostgreSQL, Redis/fallback status, and Ollama reachability -> `200`/`503`).
- [x] **B4.3.2** Finalize `backend/Dockerfile` (`python:3.12-slim` + `uv`, non-root user, `alembic upgrade head && uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers`) and verify `docker compose --profile app up --build -d` (with `postgres`, `redis`, `backend`, `host.docker.internal:11434`).
- [x] **B4.3.T (Integration & Live Docker Smoke Tests):**
  - `tests/integration/api/v1/test_health_api.py`: `/health/live` `200`, `/health/ready` `200` healthy vs `503` on simulated DB failure.
  - **Final BE Gate:**
    - `cd backend && uv run pytest --cov=app --cov-report=term-missing --cov-fail-under=85`
    - `cd backend && uv run ruff check app tests`
    - Live `curl` test against containerized `backend` (`register` -> `login` -> `seed` / `conversations` -> SSE `/messages/stream` via host `gemma4:e2b`).

---

## Integration Test Bugs / Spikes (2026-12-02)

**Verification Context & Commands Executed:**
- Deployment & live container verification: `scripts/deploy-backend.sh --mock` (`postgres:16-alpine`, `redis:7-alpine`, `backend` via `backend/Dockerfile` running `alembic upgrade head && exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*'`) + `python -m app.db.seed`.
- Static lint & unit suite: `uv run ruff check app tests` (`All checks passed!`) and `uv run pytest tests/unit/ -q` (`181 passed in 2.57s`).
- Offline + live-Docker integration suite: `uv run pytest tests/integration/ -v -m "not live_ollama" --tb=short --log-cli-level=INFO` (`85 passed, 2 failed, 3 deselected, 5 warnings in 31.12s`).
- Live Ollama `gemma4:e2b` integration suite: `uv run pytest tests/integration/api/v1/test_live_ollama_api.py -v -m live_ollama --tb=short --log-cli-level=INFO` (`3 passed in 14.01s`).
- Detailed report: `../docs/INTEGRATION-TEST-REPORT.md`.

### Bug 1 — `[HIGH]` Pre-Token SSE Client Disconnect Swallowed by `BaseHTTPMiddleware` + `Request.is_disconnected()`
- **Failing Test:** `tests/integration/api/v1/test_chat_stream_abort_api.py::test_http_sse_pre_token_abort_persists_empty_stopped_message` (`tests/integration/api/v1/test_chat_stream_abort_api.py#L264-L305`, failing assertion at `#L296`).
- **Observed Behavior & Logs:**
  - When `http.disconnect` is queued on `event: meta\n` (before the first token chunk is produced by `MockLLMProvider` with `slow_chunk_delay=0.02`, `slow_chunk_count=20`), the stream does **not** abort.
  - Structured logs (`app.services.chat_stream_service`, `chat_stream_service.py#L338`):
    - `HTTP POST /api/v1/conversations/.../messages/stream -> 200 (duration_ms=37.71)` at `06:08:29.004890`
    - `Persisted assistant message ... stopped=False blocks=1 ttft_ms=21 tok_s=97.38 cache=miss` at `06:08:29.424570` (`~420ms` later—all 20 slow chunks streamed to completion and `ChoicesBlock` fallback was appended).
  - In contrast, post-token abort (`test_http_sse_client_abort_persists_stopped_message`, `#L125-L209`) and mid-token regenerate abort (`test_http_sse_regenerate_abort_truncates_and_persists_stopped_message`, `#L308-L356`) logged `WARNING app.services.chat_turn_runner: Chat stream interrupted ... exc_type=CancelledError; persisting stopped reply` (`chat_turn_runner.py#L279`) and `stopped=True`.
- **Root Cause (Verified via ASGI Trace):**
  1. `RequestIDMiddleware` (`app/core/logging.py#L67-L107`) subclasses Starlette's `BaseHTTPMiddleware`, which replaces `request._receive` with `receive_or_disconnect()` backed by an internal `anyio.create_task_group()` (`starlette/middleware/base.py#L113-L129`).
  2. `app/api/v1/endpoints/messages.py#L134` & `#L188` pass `is_disconnected=request.is_disconnected` into `ChatStreamService.stream_prepared_turn` -> `generate_turn_events` (`app/services/chat_turn_runner.py#L218`).
  3. Immediately after yielding `event: meta\n` (`#L191-L200`) and before entering `stream_llm_iteration` (`#L224`), line `#L218` calls `await is_disconnected()`, which runs `Request.is_disconnected()` (`starlette/requests.py#L332-L344`) inside a pre-cancelled `with anyio.CancelScope() as cs: cs.cancel(); message = await self._receive()`.
  4. Tracing the ASGI `receive()` stack confirmed `BaseHTTPMiddleware.wrapped_receive` (`starlette/middleware/base.py#L53`) calls `await self.receive()` and **pops `{"type": "http.disconnect"}` from the ASGI queue** before hitting the cancellation checkpoint inside `receive_or_disconnect()`'s task group; the pre-cancelled `CancelScope` in `Request.is_disconnected()` then exits with `message = {}` and returns `False`.
  5. Because `http.disconnect` was popped and discarded, neither `is_disconnected()` nor `StreamingResponse.listen_for_disconnect()` (`starlette/responses.py#L247-L251`) ever receives `http.disconnect`, so the stream runs to completion (`stopped=False`).
- **Required Fix:**
  - [x] Replace `BaseHTTPMiddleware` in `RequestIDMiddleware` (`app/core/logging.py#L77-L141`) with a **pure ASGI middleware** (`__call__(self, scope, receive, send)`), eliminating `_CachedRequest` / `receive_or_disconnect` task-group wrapping on SSE `StreamingResponse` streams.
  - [x] Re-run `uv run pytest tests/integration/api/v1/test_chat_stream_abort_api.py -v` and confirm `test_http_sse_pre_token_abort_persists_empty_stopped_message` passes with `stopped=True`, `content=""`, and `rich_blocks is None` (verified: `9ms` pre-token abort, `ttft_ms=0`, `blocks=0`).

### Bug 2 — `[MINOR]` Export Attachment Filename Sanitizer Preserves Internal `..` Sequences
- **Failing Test:** `tests/integration/api/v1/test_b2_conversations_messages_edge_api.py::TestB2ConversationsAndMessagesEdgeAPI::test_export_sanitizes_unicode_and_unsafe_title_in_content_disposition` (`tests/integration/api/v1/test_b2_conversations_messages_edge_api.py#L349-L388`, failing assertion at `#L372`).
- **Observed Behavior & Logs:**
  - Request: `GET /api/v1/conversations/{id}/export` on a conversation titled `'Q1 "Summary"/../../Report 🚀'`.
  - Structured log (`app.services.export_service`, `export_service.py#L267`): `Exported conversation ... format=md messages=0 filename=q1-summary-..-..-report.md`.
  - HTTP header: `Content-Disposition: attachment; filename="q1-summary-..-..-report.md"`.
- **Root Cause:**
  - In `app/services/export_service.py#L21`, `_UNSAFE_FILENAME_CHARS_RE = re.compile(r"[^A-Za-z0-9._-]+")` permits `.` in the interior of the slug, and `_build_safe_filename` (`#L34-L45`) only calls `.strip(".-_")` on the outer ends (`#L41`) and `.rstrip(".-_")` (`#L44`). Thus `/../../` transforms into `-..-..-` rather than stripping `..`.
- **Required Fix:**
  - [x] Update `_build_safe_filename` (`app/services/export_service.py#L21-L50`) to disallow `.` inside the title slug and collapse repeated hyphens (`_MULTI_HYPHEN_RE`), producing `q1-summary-report.md`.
  - [x] Re-run `uv run pytest tests/integration/api/v1/test_b2_conversations_messages_edge_api.py -v` (`5 passed`).
- **Post-Fix Verification Summary (2026-12-02):** `uv run ruff check app tests` (`All checks passed!`), `uv run pytest -m "not live_ollama" --cov=app --cov-fail-under=85` (`271 passed, 3 deselected, 97.67% coverage, 0 warnings`), and `uv run pytest tests/integration/test_deployed_docker_api.py tests/integration/api/v1/test_live_ollama_api.py -v` (`6 passed` against redeployed Docker container + host `gemma4:e2b`).

### Spike / Operational Notes (Non-Failing Observations)
1. **Docker Bridge -> Host Ollama (`host.docker.internal:11434`) & Empty `TimeoutError` Log:**
   - *Observation:* Deploying with `scripts/deploy-backend.sh` (`LLM_PROVIDER=ollama`) yielded `GET /health/ready -> {"status":"ready","postgres":true,"redis":"ok","llm":"unreachable"}` (`200`) and logged `WARNING app.api.health: LLM readiness check failed: ` with a blank exception message because `asyncio.TimeoutError` has `str(exc) == ""`.
   - *Cause:* Host `ollama` (`0.40.7`) binds to `127.0.0.1:11434` by default, so Linux Docker containers targeting `host.docker.internal:11434` (`docker-compose.yml#L65`) hit the 2s `_PROBE_TIMEOUT_SECONDS` cap (`app/api/health.py#L24,L71-L77`) unless Ollama is started with `OLLAMA_HOST=0.0.0.0:11434`.
   - *Action Spike:* Log `type(exc).__name__` alongside `%s` in `app/api/health.py#L58,L77` and `app/db/session.py#L97` so timeout failures are explicit in JSON logs.
2. **Test JWT Secret `< 32` Bytes Warning (`PyJWT InsecureKeyLengthWarning`):**
   - *Observation:* `tests/integration/api/v1/test_b4_resilience_edge_api.py#L231` (`30` bytes) and `#L288` (`31` bytes) triggered 5 `InsecureKeyLengthWarning` warnings from `jwt/api_jwt.py` (`RFC 7518 Section 3.2` recommends `>= 32` bytes for HS256).
   - *Action Spike:* Pad both test `JWT_SECRET_KEY` strings in `test_b4_resilience_edge_api.py` to `>= 32` bytes for zero-warning test runs.
3. **Logging Coverage Gap Remediation Completed (`2026-12-02`):**
   - Added structured JSON logging (`HTTP <method> <path> -> <status> (duration_ms=...)`, `AppException`/`HTTPException`/`RequestValidationError`, auth/rate-limit rejections, service cache/CRUD/export, and chat/tool/Ollama lifecycle) across `app/core/logging.py`, `app/main.py`, `app/core/dependencies.py`, `app/core/rate_limiter.py`, `app/services/{auth,settings,conversation,message,export,chat_stream}_service.py`, `app/services/chat_turn_runner.py`, `app/llm/ollama_provider.py`, `app/llm/tools/registry.py`, and `app/llm/tool_parser.py`.
   - *Note:* `app/services/chat_stream_service.py` is currently `494` LOC (under the `500` LOC limit in `AGENTS.md`, `6` LOC headroom)—keep future edits modular or split helper logging if adding more lines.
