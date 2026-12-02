# Backend High-Level Design (HLD) — ChatGPT Clone MVP

**Updated:** 2026-12-01  
**Target Service:** `backend/` (Python 3.12 / FastAPI E2E Service)  
**Target Local LLM:** Ollama `gemma4:e2b` on NVIDIA RTX 2060 (6 GB VRAM) + `MockLLMProvider`  
**Source Specs:** [FullStack-Coding-Assignment-ChatGPT.pdf](../SRS/FullStack-Coding-Assignment-ChatGPT.pdf) | [John Perona_Python Fullstack.pdf](../SRS/John%20Perona_Python%20Fullstack.pdf)

---

## 1. Design Goals & Scope Split

We will build, test, and verify the **Backend MVP end-to-end first** (unit + integration tests achieving **>= 85% coverage**) before building the React + MUI v6 frontend against the verified OpenAPI & SSE contracts.

### Phase 1 — MVP Scope (Core + All Assignment Bonuses + High-Signal Engineering)
1. **Assignment Core:** Argon2id + PyJWT auth (`jti` revocation), user-scoped PostgreSQL persistence (`users`, `user_settings`, `conversations`, `messages`), RESTful CRUD (`/api/v1/*`), real-time SSE streaming + non-streaming fallback + client-abort (`[stopped]`), rich content (**images, tables, lists, code, charts**), optional collapsible thinking preview, and interactive **action buttons + choice menus**.
2. **Assignment Backend Bonuses:** Two-tier cache-aside (**Redis 7 + in-memory TTL/LRU fallback**), **Alembic** async migrations + idempotent seed script, and **Docker Compose** (`postgres`, `redis`, `backend`, `frontend`).
3. **High-Signal Production Engineering:** Sliding-window rate limiter (`X-RateLimit-*`), structured JSON logs + `X-Request-ID`, `/health/live` & `/health/ready`, and lightweight `token_usage` telemetry (`ttft_ms`, `tokens_per_sec`, `cache_status`).

### Phase 2 — Optional Stretch Backlog ("If Time Permits")
- Multi-tenant `tenant_id` organization isolation & RBAC
- Context presets & domain-specific tools (e.g., Supply Chain Copilot tools)
- Multimodal user vision image upload (`attachments` -> Ollama `images`)
- Redis Pub/Sub (`chat.events`) event bus & Tool Trace inspector
- Multi-branch `parent_message_id` edit history switcher

---

## 2. Backend Tech Stack

| Component | Choice | Purpose & Rationale |
| :--- | :--- | :--- |
| **Runtime** | **Python 3.12** (`uv` + `python:3.12-slim`) | Identical wheel compatibility between local `uv` venv and Docker container |
| **API Framework** | **FastAPI** + **Uvicorn** (`--proxy-headers`) | Async ASGI, native SSE streaming, automatic OpenAPI 3.1 contract |
| **Validation** | **Pydantic v2** + `pydantic-settings` | Strict request/response/SSE/tool-arg schemas & typed env config |
| **Database & ORM** | **PostgreSQL 16** + **SQLAlchemy 2.0** (`asyncpg`) | Non-blocking relational persistence with JSONB for rich blocks/telemetry |
| **Migrations** | **Alembic** (async template) + idempotent `seed.py` | Versioned schema evolution & reproducible startup (`python -m app.db.seed`) |
| **Cache & Rate Limit** | **Redis 7** (`redis.asyncio`) + `cachetools` fallback | Fail-open cache-aside, JWT logout blocklist, sliding-window rate limit |
| **Auth & Crypto** | **PyJWT** + **Argon2id** (`pwdlib[argon2]`) | Modern password hashing + stateless HS256 JWTs (`ACCESS_TOKEN_EXPIRE_MINUTES=60`) |
| **LLM Transport** | **`httpx.AsyncClient`** -> Ollama (`gemma4:e2b`) | Async token streaming to local RTX 2060 Ollama + `MockLLMProvider` for CI |
| **Testing & Lint** | **`pytest`**, `pytest-asyncio`, `pytest-cov`, `ruff` | Unit + integration suites enforcing **>= 85% coverage** |

---

## 3. System Architecture & 4-Layer Boundaries

Every source file inside `backend/app/` MUST stay focused and **< 500 LOC**:

```mermaid
flowchart TB
    Client["Frontend (React + Vite / Nginx) / Curl / Pytest"] --> Routers["API Layer: app/api/v1/endpoints/*\n(Pydantic Validation, Auth/RateLimit Depends, SSE)"]
    Routers --> Services["Service Layer: app/services/*\n(Business Rules, Stream Orchestration, Cache Coordination)"]
    Services --> Repos["Repository Layer: app/repositories/*\n(Async SQLAlchemy Queries + user_id Ownership Filters)"]
    Services --> LLM["LLM Layer: app/llm/*\n(OllamaProvider / MockProvider / Rich Tools / Parser)"]
    Services --> Cache["Cache Layer: app/events/cache.py\n(Redis 7 Primary + In-Memory TTL/LRU Fallback)"]
    Repos --> PG[("PostgreSQL 16")]
    Cache --> RD[("Redis 7")]
    LLM --> OL["Local Ollama (RTX 2060: gemma4:e2b)"]
```

### Strict Layer Rules, CORS & Global Error Handling
- **Routers (`app/api/v1/endpoints/`):** Parse HTTP inputs via Pydantic v2 schemas, run `Depends(...)` (DB, Cache, CurrentUser, RateLimit), and delegate to Services. Zero SQLAlchemy queries.
- **Global Error Envelope (`app/core/exceptions.py` + `app/main.py`):** Global FastAPI exception handlers normalize `AppException`, `HTTPException`, `RequestValidationError` (`422`), and unhandled `Exception` (`500`) into `{"detail": str, "code": str, "request_id": str}`.
- **CORS (`CORSMiddleware`):** Configured via `CORS_ORIGINS` (default `["http://localhost:5173", "http://localhost:3000"]`), `allow_credentials=True`, exposing `X-Request-ID`, `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`, and `Content-Disposition`.
- **Services (`app/services/`):** Pure business logic accepting schemas/primitives and optional `is_disconnected` async callback. No FastAPI `Request`/`Response` objects.
- **Repositories (`app/repositories/`):** Encapsulate SQLAlchemy `select/insert/update/delete`. Every user-owned query enforces `user_id == current_user.id` (returning `None` -> HTTP `404` to prevent resource enumeration).
- **Security Config Guard:** Non-dev environments (`APP_ENV != "development"`) fail fast on startup if `JWT_SECRET_KEY` is unset or using the insecure dev default.

---

## 4. Database Schema (PostgreSQL 16)

1. **`users`**
   - `id` (UUID PK), `email` (VARCHAR unique indexed), `username` (VARCHAR, 2–64 chars), `hashed_password` (TEXT), `is_active` (BOOL default `true`), `created_at`, `updated_at`.
2. **`user_settings`**
   - `id` (UUID PK), `user_id` (UUID FK -> `users.id` ON DELETE CASCADE, unique), `theme_mode` (`"light" | "dark"`, default `"dark"`), `default_model` (VARCHAR default `"gemma4:e2b"`), `system_prompt` (TEXT nullable, max 4000 chars), `temperature` (FLOAT default `0.7`, bounds `0.0–2.0`), `stream_responses` (BOOL default `true`), `enable_thinking` (BOOL default `false`), `updated_at`.
3. **`conversations`**
   - `id` (UUID PK), `user_id` (UUID FK -> `users.id` ON DELETE CASCADE), `title` (VARCHAR default `"New Chat"`), `model` (VARCHAR), `is_pinned` (BOOL default `false`), `created_at`, `updated_at`.
   - **Indexes:** `(user_id, is_pinned DESC, updated_at DESC)`, lower-case index on `title` for keyword search.
   - **Invariant:** Any persisted user/assistant message bumps `conversations.updated_at = clock_timestamp()` so sidebar date-grouping stays accurate.
4. **`messages`**
   - `id` (UUID PK), `conversation_id` (UUID FK -> `conversations.id` ON DELETE CASCADE), `sequence` (`BIGINT` auto-incrementing via PostgreSQL `Identity()` / `messages_sequence_seq` — guarantees strict total ordering even inside multi-insert transactions), `role` (`"system" | "user" | "assistant" | "tool"`), `content` (TEXT), `thinking` (TEXT nullable), `rich_blocks` (JSONB nullable — array of canonical `RichBlock` objects: `chart`, `image`, `choices`), `feedback` (VARCHAR nullable: `"up" | "down"`), `is_stopped` (BOOL default `false`), `token_usage` (JSONB nullable — `prompt_tokens`, `eval_tokens`, `ttft_ms`, `tokens_per_sec`, `cache_status`), `created_at` (`TIMESTAMPTZ` with `server_default=text("clock_timestamp()")`).
   - **Index:** `(conversation_id, sequence ASC)`.

---

## 5. Exact RESTful API Contract (`/api/v1` & Health)

Errors always return `{"detail": "...", "code": "...", "request_id": "..."}`.

| Domain | Method & Path | Request / Query | Response Payload & Status Codes |
| :--- | :--- | :--- | :--- |
| **Health** | `GET /health/live` | — | `200 {"status": "ok"}` |
| **Health** | `GET /health/ready` | — | `200/503 {"status": "ready"\|"degraded", "postgres": bool, "redis": str, "llm": str}` |
| **Auth** | `POST /api/v1/auth/register` | `{email, username, password}` (min 8 chars) | `201 {access_token, token_type: "bearer", user: UserOut}`; `409` on duplicate email |
| **Auth** | `POST /api/v1/auth/login` | `{email, password}` | `200 {access_token, token_type: "bearer", user: UserOut}`; `401` bad credentials; `403` inactive user |
| **Auth** | `POST /api/v1/auth/logout` | Bearer JWT | `200 {"detail": "Logged out"}` (adds `jti` to blocklist until `exp`) |
| **Auth** | `GET /api/v1/auth/me` | Bearer JWT | `200 UserOut` (`{id, email, username, created_at}`); `401` if invalid/revoked |
| **Settings** | `GET /api/v1/settings` | Bearer JWT | `200 SettingsOut` |
| **Settings** | `PATCH /api/v1/settings` | Partial `{theme_mode?, default_model?, system_prompt?, temperature?, stream_responses?, enable_thinking?}` | `200 SettingsOut` (`422` if `temperature` outside `0.0–2.0` or `system_prompt` > 4000 chars) |
| **Models** | `GET /api/v1/models` | Bearer JWT | `200 {provider: "ollama"\|"mock", default_model: str, models: [{name, size_bytes?, available: bool}]}` |
| **Conversations** | `GET /api/v1/conversations` | `?q=&from=&to=&limit=20&offset=0` (`from`/`to` ISO `YYYY-MM-DD`, inclusive end-of-day on `to`, filtering `updated_at`) | `200 {items: ConversationOut[], total: int, limit: int, offset: int}` |
| **Conversations** | `POST /api/v1/conversations` | `{title?: str, model?: str}` (defaults: `"New Chat"`, `settings.default_model`) | `201 ConversationOut` |
| **Conversations** | `GET /api/v1/conversations/{id}` | Bearer JWT | `200 ConversationOut` (`404` if missing/foreign) |
| **Conversations** | `PATCH /api/v1/conversations/{id}` | `{title?: str, is_pinned?: bool, model?: str}` | `200 ConversationOut` |
| **Conversations** | `DELETE /api/v1/conversations/{id}` | Bearer JWT | `204 No Content` |
| **Export** | `GET /api/v1/conversations/{id}/export` | `?format=md\|json` (default `md`; `422` on invalid) | `200` download (`Content-Disposition: attachment; filename=...`) |
| **Messages** | `GET /api/v1/conversations/{id}/messages` | `?limit=100&offset=0` (filters `role IN ('user', 'assistant')`, ordered `sequence ASC`) | `200 {items: MessageOut[], total: int, limit: int, offset: int}` |
| **Chat (Sync)** | `POST /api/v1/conversations/{id}/messages` | `{content: str, model?: str, edit_message_id?: UUID}` | `200 {conversation_title: str, user_message: MessageOut, assistant_message: MessageOut}` |
| **Chat (SSE)** | `POST /api/v1/conversations/{id}/messages/stream` | `{content: str, model?: str, edit_message_id?: UUID}` | `200 text/event-stream` (`X-Accel-Buffering: no`, `Cache-Control: no-cache`) |
| **Regenerate (Sync)** | `POST /api/v1/conversations/{id}/messages/{msg_id}/regenerate` | `{model?: str}` | `200 {conversation_title: str, user_message: MessageOut, assistant_message: MessageOut}` |
| **Regenerate (SSE)** | `POST /api/v1/conversations/{id}/messages/{msg_id}/regenerate/stream` | `{model?: str}` | `200 text/event-stream` (`X-Accel-Buffering: no`, `Cache-Control: no-cache`) |
| **Feedback** | `PATCH /api/v1/conversations/{id}/messages/{msg_id}/feedback` | `{feedback: "up" \| "down" \| null}` | `200 MessageOut` |

### Model Precedence, Auto-Title & Deterministic Truncate-on-Edit/Regenerate
- **Model Precedence:** `request.model or conversation.model or user_settings.default_model`.
- **Deterministic Auto-Title (`0ms`):** When a `"New Chat"` conversation receives its first user message, the service deterministically derives a title from the trimmed first prompt (<= 60 chars, collapsed whitespace) *before* emitting `event: meta` or returning sync JSON—adding zero LLM latency.
- **Edit & Resend (`edit_message_id`):** Verifies the target message belongs to `conversation_id` and has `role == "user"`, deletes all messages in `conversation_id` with `sequence >= target.sequence` inside one transaction, inserts the edited user message (getting a new `sequence`), and generates a fresh assistant reply.
- **Regenerate (`msg_id`):** Verifies `msg_id` belongs to `conversation_id` and has `role == "assistant"`, deletes all messages in `conversation_id` with `sequence >= target.sequence`, locates the immediately preceding `role == "user"` message (`meta.user_message_id`), and generates a fresh assistant reply.

---

## 6. Real-Time SSE Streaming, `gemma4:e2b` & Canonical `RichBlock` Contract

### Hardware Alignment (RTX 2060, 6 GB VRAM)
- Verified local Ollama `0.40.7` (`ollama-cuda`) runs `gemma4:e2b` at `100% GPU`, `~3082 MiB / 6144 MiB` VRAM, `~110 tok/s`, `default_num_ctx=4096`.
- **Default `think=false`:** `OllamaProvider` explicitly passes `think=false` unless `user_settings.enable_thinking=true`, keeping Time-to-First-Token sub-second.
- **Context Budgeting:** Sliding history window (`MAX_HISTORY_MESSAGES = 16`) + `OLLAMA_NUM_CTX=4096` (env-configurable).
- **Client Disconnect / Stop Generating:** The SSE generator checks `is_disconnected()` between chunks, closes the `httpx` stream immediately on cancel, and persists partial emitted content (even if empty) with `is_stopped=true`.

### Typed SSE Event Protocol (1:1 Alignment with Frontend Parser)
```text
event: meta        -> {"conversation_id": "uuid", "conversation_title": "...", "user_message_id": "uuid", "assistant_message_id": "uuid", "model": "gemma4:e2b"}
event: thinking    -> {"delta": "..."}
event: token       -> {"delta": "..."}
event: tool_call   -> {"id": "call_1", "name": "render_chart", "arguments": {...}}
event: tool_result -> {"id": "call_1", "name": "render_chart", "result": {...}, "latency_ms": 12}
event: rich_block  -> {"type": "chart|image", "payload": {...}}
event: choices     -> {"items": [{"id": "c1", "label": "...", "prompt": "..."}]}
event: done        -> {"message_id": "uuid", "is_stopped": false, "usage": {"prompt_tokens": 42, "eval_tokens": 128, "ttft_ms": 165, "tokens_per_sec": 108.4, "cache_status": "hit|miss"}}
event: error       -> {"code": "LLM_TIMEOUT|LLM_ERROR|VALIDATION_ERROR", "message": "..."}
```
*(Note: `usage.cache_status` reflects the settings/history cache lookup during request setup, as LLM completions are not cached.)*

### Canonical `RichBlock` Schemas (Persisted in `messages.rich_blocks` & Used in Sync/SSE)
GFM Markdown handles **tables** and **lists** natively via `remark-gfm`, so `messages.rich_blocks` uses a strict 3-variant discriminated union:
1. **`ChartBlock` (`type: "chart"`):**
   ```json
   {
     "type": "chart",
     "payload": {
       "chart_type": "bar | line | area | pie",
       "title": "Monthly Latency",
       "x_key": "month",
       "series": [{"key": "p95_ms", "label": "P95 (ms)", "color": "#1976d2"}],
       "data": [{"month": "Jan", "p95_ms": 120}]
     }
   }
   ```
   *(For `pie`, `x_key` is the slice label key and `series[0].key` is the numeric value key. Fenced ```` ```chart ```` JSON blocks extracted from Markdown MUST conform to this same `ChartPayload` schema.)*
2. **`ImageBlock` (`type: "image"`):**
   ```json
   {
     "type": "image",
     "payload": {
       "svg": "<svg ...>...</svg>",
       "url": "/assets/diagram.png",
       "alt": "System architecture diagram",
       "caption": "Optional caption"
     }
   }
   ```
   *(At least one of `svg` or `url` is required. `render_diagram` generates deterministic inline SVGs using `html.escape()` on all dynamic text and strictly allowlisted geometric SVG elements.)*
3. **`ChoicesBlock` (`type: "choices"`):**
   ```json
   {
     "type": "choices",
     "payload": {
       "items": [{"id": "c1", "label": "Show chart", "prompt": "Visualize this data as a bar chart"}]
     }
   }
   ```
   *(Emitted on SSE via `event: choices -> {"items": [...]}` and persisted in `messages.rich_blocks` as `{"type": "choices", "payload": {"items": [...]}}` so both SSE and sync `POST .../messages` / `POST .../regenerate` / `GET .../messages` return identical choice structures.)*

### Rich Content Tools & Self-Healing Parser
- **Tools (`app/llm/tools/`):** `render_chart`, `render_diagram`, `present_choices` with flat Pydantic v2 argument models.
- **Self-Healing Parser (`app/llm/tool_parser.py`):** Bounded `MAX_TOOL_ITERATIONS = 3`; repairs stringified/fenced JSON tool arguments; extracts fenced ```` ```chart ```` blocks into `ChartBlock`; validates Markdown image URLs (`https://`, `/assets/...`, `data:image/(png|jpeg|webp)`); and provides a deterministic 3-chip `ChoicesBlock` fallback whenever the LLM omits `present_choices`.

---

## 7. Two-Tier Cache & Sliding-Window Rate Limiter

- **Cache-Aside (`app/events/cache.py`):**
  - Primary: Redis 7 (`redis.asyncio`); Fail-open fallback: bounded async-safe in-memory `TTLCache` (`cachetools`).
  - Keys: `v1:settings:{user_id}` (TTL 300s), `v1:convs:{user_id}:default` (TTL 120s), **`v1:conv:{user_id}:{conv_id}:msgs`** (TTL 120s — strictly user-scoped, and ownership is verified via `ConversationRepository.get_by_id(conv_id, current_user.id)` before reading cache), `v1:jwt:blacklist:{jti}` (TTL = remaining token `exp`).
  - Invalidated on `PATCH /settings`, conversation create/update/delete, and message create/edit/regenerate/feedback.
- **Sliding-Window Rate Limiter (`app/core/rate_limiter.py`):**
  - Redis sorted-set (`ZREMRANGEBYSCORE` + `ZCARD`) keyed per `user_id` (or client IP extracted via trusted `X-Forwarded-For` / `X-Real-IP` on `/auth/*`), with in-memory sliding-window fallback.
  - Injects `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset` headers and returns `429` (`RATE_LIMIT_EXCEEDED`) when exceeded (configurable via `RATE_LIMIT_ENABLED=true|false`).

---

## 8. Testing & Coverage Gate (>= 85%)

- **Mirrored Suite (`backend/tests/`):**
  - `tests/unit/` — Mocked DB/Redis/`httpx` covering `core/`, `repositories/`, `services/`, `llm/` (`OllamaProvider`, `MockLLMProvider`, `tool_parser`, tools), and `events/`.
  - `tests/integration/api/v1/` — End-to-end FastAPI tests via `httpx.AsyncClient` (`ASGITransport`) verifying HTTP codes, DB persistence, `sequence` ordering, cache hit/invalidation + ownership isolation, rate-limit headers, SSE event framing, sync send & sync regenerate, edit-and-resend, export headers, and cross-user `404` isolation.
  - Optional `@pytest.mark.live_ollama` smoke test against local `gemma4:e2b`.
- **Gate:** `pytest --cov=app --cov-report=term-missing --cov-fail-under=85` MUST pass at the end of every phase (`B1`–`B4`) before starting Frontend development.
