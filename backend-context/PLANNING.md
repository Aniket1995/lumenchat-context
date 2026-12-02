# Iteration 1 (`itr1`): Backend Service High-Level Phase Plan

**Created:** 2026-12-01  
**Target Directory:** `backend/` (Python 3.12 + FastAPI E2E Service)  
**Source Contracts:** [../docs/HLD-BACKEND.md](../docs/HLD-BACKEND.md) | [../docs/HLD-ALIGNMENT-VERIFICATION-REPORT.md](../docs/HLD-ALIGNMENT-VERIFICATION-REPORT.md) (`PASS`)  
**Coding Rules:** [../AGENTS.md](../AGENTS.md) (`< 500` LOC/file, 4-layer separation, docstrings + `# WHY:` comments, `>= 85%` coverage gate per phase)

---

## 1. Backend Delivery Strategy

We build, containerize, and verify the **entire Backend API & LLM streaming service first** across **4 sequential phases (`B1`–`B4`)** before writing Frontend code.  
Every phase ends with a mandatory verification gate:
- `pytest --cov=app --cov-report=term-missing --cov-fail-under=85`
- `ruff check app tests`
- Clean 4-layer separation (`api/v1/endpoints` → `services` → `repositories` → `models`/`schemas`).

---

## 2. High-Level Phases (`itr1`)

### Phase B1 — Foundation, Docker Infra, DB Schema, Migrations & Auth
- **Goal:** Establish a reproducible Python 3.12 (`uv`) + Docker (`postgres:16`, `redis:7`, `backend/Dockerfile`) runtime, async PostgreSQL schema (`users`, `user_settings`, `conversations`, `messages` with `sequence` + `clock_timestamp()`), Alembic migrations, idempotent seeding, global JSON error handling, CORS, and Argon2id + PyJWT (`jti`) authentication.
- **Docker Deliverables:** Root `docker-compose.yml` (`postgres:16-alpine` on host port `5433` to avoid host `5432` conflict, `redis:7-alpine` on `6379`, `backend` service profile with `host.docker.internal:11434` Ollama routing), `backend/Dockerfile` (`python:3.12-slim` + `uv`), `backend/.dockerignore`, `backend/.env.example`.
- **Verification Gate:** Postgres/Redis healthverified; auth & schema unit + integration tests achieve `>= 85%` coverage.

### Phase B2 — Core REST APIs (Settings, Conversations, Search/Filter, Export & Messages)
- **Goal:** Deliver all non-LLM stateful REST endpoints with strict `user_id` ownership isolation (`404` on cross-user access), paginated conversation search/date-filtering (`q`, `from`, `to`), pinning, `.md`/`.json` export, chronological message history (`role IN ('user', 'assistant')` ordered by `sequence ASC`), feedback (`up`/`down`/`null`), and `sequence >= target.sequence` truncation primitives for Edit/Regenerate.
- **Verification Gate:** Service/repository unit tests + REST API integration tests pass at `>= 85%` coverage.

### Phase B3 — Resilient LLM Layer (`gemma4:e2b` + Mock), Streaming & Rich Tools
- **Goal:** Implement `BaseLLMProvider`, `OllamaProvider` (RTX 2060 tuned: `think=false` default, `OLLAMA_NUM_CTX=4096`, 16-message sliding history window, `/api/tags` discovery), and `MockLLMProvider` for deterministic CI.
- **Capabilities:** Typed SSE streaming (`/messages/stream`, `/regenerate/stream` with `X-Accel-Buffering: no`), non-streaming sync endpoints (`/messages`, `/regenerate`), client-abort persistence (`is_stopped=true`), deterministic `0ms` auto-title, bounded tool loop (`MAX_TOOL_ITERATIONS=3`), self-healing JSON parser, canonical `RichBlock` tools (`render_chart`, `render_diagram` escaped SVG, `present_choices` + deterministic 3-chip fallback), and Markdown image URL validation.
- **Verification Gate:** Mocked `httpx` LLM unit tests + parser/tool unit tests + SSE/sync/abort/edit/regenerate integration tests pass at `>= 85%` coverage, plus `@pytest.mark.live_ollama` smoke test against local `gemma4:e2b`.

### Phase B4 — Two-Tier Redis Caching, Rate Limiting, Health Probes & Final BE Docker Gate
- **Goal:** Harden performance, security, and observability with fail-open Redis 7 + in-memory `TTLCache` cache-aside (`settings`, `conversations`, user-scoped `v1:conv:{user_id}:{conv_id}:msgs` + JWT `jti` blocklist), sliding-window rate limiter (`X-RateLimit-*` + `429` with `X-Forwarded-For`/`X-Real-IP` support), `token_usage` telemetry (`ttft_ms`, `tokens_per_sec`, `cache_status`), and `/health/live` + `/health/ready` probes.
- **Docker & Final E2E Gate:** Build and boot full containerized backend (`docker compose --profile app up --build`), run Alembic migrations + idempotent seed inside container, execute live curl SSE/auth smoke checks against host `gemma4:e2b`, and pass full `pytest --cov=app --cov-fail-under=85` + `ruff check`.

---

## 3. Module-to-Phase Ownership Map

| Module (`backend/app/`) | Introduced / Completed In | Core Responsibilities |
| :--- | :--- | :--- |
| `core/config.py`, `logging.py`, `exceptions.py` | Phase B1 | Settings, non-dev JWT secret guard, `X-Request-ID` JSON logs, global error envelope |
| `core/security.py`, `dependencies.py` | Phase B1 (enhanced B4) | Argon2id (`pwdlib`), HS256 PyJWT (`jti`), `get_current_user` + revocation check |
| `db/base.py`, `session.py`, `seed.py`, `models/*` | Phase B1 | Async SQLAlchemy engine, `User`, `UserSettings`, `Conversation`, `Message` (`sequence`) |
| `schemas/*` | Phase B1–B3 | Pydantic v2 DTOs (`auth`, `settings`, `conversation`, `message`, `rich_block`, `sse`) |
| `repositories/*` | Phase B1–B2 | Pure SQLAlchemy data access strictly scoped by `user_id` |
| `services/auth_service.py`, `settings_service.py`, `conversation_service.py`, `export_service.py`, `message_service.py` | Phase B1–B2 (cached B4) | Business logic, deterministic export, cache invalidation hooks |
| `llm/*` (`base.py`, `ollama_provider.py`, `mock_provider.py`, `tool_parser.py`, `tools/*`) | Phase B3 | Provider abstraction, RTX 2060 tuning, bounded tool loop, self-healing parser |
| `services/chat_service.py` / `chat_stream_service.py` | Phase B3 | Sync & SSE orchestration, `edit_message_id` / regenerate truncation, abort handling |
| `events/cache.py`, `core/rate_limiter.py`, `api/health.py` | Phase B4 | Redis + `TTLCache` hybrid cache-aside, rate limiter, `/health/live` & `/health/ready` |
