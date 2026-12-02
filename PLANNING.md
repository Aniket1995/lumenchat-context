# Project Planning: Full-Stack ChatGPT Clone MVP

**Created:** 2026-12-01  
**Updated:** 2026-12-01  
**Workspace:** `ChatGPT-App-Cluster-Context-Engineering/`  
**Aligned Design & Rule Docs:**
- Coding Context & Agent Rules: [AGENTS.md](./AGENTS.md)
- Backend `itr1` Phase Plan: [backend/PLANNING.md](./backend/PLANNING.md)
- Backend `itr2` Task & >=85% Test Plan: [backend/TASK.md](./backend/TASK.md)
- Backend HLD: [docs/HLD-BACKEND.md](./docs/HLD-BACKEND.md)
- Frontend HLD: [docs/HLD-FRONTEND.md](./docs/HLD-FRONTEND.md)
- Scope & Traceability Audit: [docs/CONFABULATION-AUDIT-REPORT.md](./docs/CONFABULATION-AUDIT-REPORT.md)
- Assignment Spec: [SRS/FullStack-Coding-Assignment-ChatGPT.pdf](./SRS/FullStack-Coding-Assignment-ChatGPT.pdf)
- Role JD Reference: [SRS/John Perona_Python Fullstack.pdf](./SRS/John%20Perona_Python%20Fullstack.pdf)

---

## 1. Execution Strategy: MVP First (BE E2E -> FE E2E), Stretch Later

We will complete, test, and verify the **Backend MVP end-to-end first** (`>= 85%` test coverage gate) before building the React + Material UI v6 frontend against the verified REST and SSE contracts. Once the complete MVP passes E2E and visual verification, optional Phase 2 enhancements can be layered on if time permits.

### Part A — Backend MVP Phases (`B1`–`B4`, Gate: >= 85% Coverage)
1. **Phase B1 — BE Foundation, DB Schema & Auth:**
   - Python 3.12 `uv` project (`pyproject.toml`, `.env.example`, `app/core/config.py`, `app/core/logging.py` JSON + `X-Request-ID`, `app/core/exceptions.py`).
   - `docker-compose.yml` (`postgres:16`, `redis:7`) and local connectivity verification.
   - Async SQLAlchemy 2.0 models (`User`, `UserSettings`, `Conversation`, `Message`) + Alembic async migrations + `app/db/seed.py` (demo user + rich sample conversation with table, list, code, chart, diagram image, and choice chips).
   - Argon2id + PyJWT Auth (`/api/v1/auth/register`, `login`, `logout`, `me`) + `user_id` ownership dependencies.
2. **Phase B2 — Core REST APIs, Search, Filter & Export:**
   - User Settings (`/api/v1/settings` `GET`/`PATCH`).
   - Conversations CRUD (`GET/POST/PATCH/DELETE /api/v1/conversations`), search/date-filter (`q`, `from`, `to`), pinning, and Export (`GET .../export?format=md|json`).
   - Messages history (`GET .../messages`), feedback (`PATCH .../feedback`), and simple truncate-and-replace edit/regenerate lineage helpers.
3. **Phase B3 — Resilient LLM Layer (`gemma4:e2b` / Mock), Streaming & Rich Tools:**
   - `BaseLLMProvider`, `OllamaProvider` (RTX 2060 tuned: `think=false` default, `OLLAMA_NUM_CTX=4096`, sliding 16-message window, `/api/tags` discovery), `MockLLMProvider`, and `GET /api/v1/models`.
   - Typed SSE streaming (`POST .../messages/stream`, `POST .../regenerate/stream`) + non-streaming sync fallback (`POST .../messages`, `POST .../regenerate` for `stream_responses=false`), client-abort (`is_stopped=true`), and deterministic `0ms` auto-title generation.
   - Bounded tool loop (`MAX_TOOL_ITERATIONS = 3`), self-healing JSON parser (`tool_parser`), rich tools (`render_chart`, `render_diagram` for safe inline SVG `image` blocks, `present_choices`), fenced ```` ```chart ```` extraction, safe Markdown image URL validation, and deterministic choice-chip fallback.
4. **Phase B4 — Redis Caching, Rate Limiting, Probes & Final BE Gate:**
   - Fail-open Redis cache-aside + bounded in-memory `TTLCache` fallback (`user_settings`, `conversations`, user-scoped `messages`) + JWT `jti` logout blocklist.
   - Sliding-window rate limiter (`X-RateLimit-*` headers + `429` with proxy-forwarded IP support) + `token_usage` telemetry (`ttft_ms`, `tokens_per_sec`, `cache_status`).
   - `/health/live`, `/health/ready`, `backend/Dockerfile`, Docker Compose backend wiring, and final **>= 85% coverage** + live `gemma4:e2b` smoke test.

### Part B — Frontend MVP Phases (`F1`–`F3`, Gate: Vitest + Screenshots + User Verification)
5. **Phase F1 — FE Foundation, MUI v6 Theme, Auth & Layout Shell:**
   - Vite + React 18 + TS + MUI v6 custom Light/Dark theme + React Router + TanStack Query v5 + Zustand + unified `fetch` `apiClient` (Bearer, `/login` `401` exemption, ordered logout, `429` handling) + Vite `/api` proxy.
   - Login/Register flows, 2-pane responsive ChatGPT layout, collapsible date-grouped sidebar (search/filter, pin, rename, delete, authenticated Blob `.md`/`.json` export), and Settings dialog (theme, model selector, temperature, system prompt, `stream_responses`, `enable_thinking`).
6. **Phase F2 — Streaming Chat, Rich Content, Charts, Images & Action Menus:**
   - SSE `fetch` + `ReadableStream` client + Stop Generating (`AbortController`) + non-streaming sync send & regenerate fallback (`stream_responses=false`).
   - GFM Markdown + syntax-highlighted code (`rehype-highlight`) + Copy Code/Message + Tables/Lists + Safe Images (`ImageBlock` with `DOMPurify` SVG sanitization & sanitized Markdown images) + **Recharts** interactive graphs.
   - Action Buttons (Regenerate, inline Edit & Resend, 👍/👎 feedback) + clickable **Choice Menu chips**.
7. **Phase F3 — Docker Nginx Integration, Final E2E Walkthrough & Docs:**
   - `frontend/Dockerfile` + Nginx `/api` proxy (`proxy_buffering off` for SSE + `X-Forwarded-For`) wired into `docker-compose.yml`.
   - Collapsible Thinking preview & lightweight telemetry caption (`ttft_ms`, `tokens_per_sec`, `cache_status`).
   - Full desktop/mobile screenshot verification, **user in-depth E2E verification**, `.github/workflows/ci.yml`, `README.md`, and `ARCHITECTURE.md` (trade-offs, assumptions/limitations, and Phase 2 / deferred JD enterprise tech notes).

### Part C — Phase 2 Backlog ("If Time Permits", Post-MVP)
- Multi-tenant `tenant_id` workspace isolation & RBAC
- Context Presets & domain-specific tools (e.g., Supply Chain Copilot)
- Multimodal user image upload (`attachments` -> Ollama `images`)
- Redis Pub/Sub `chat.events` event bus & Tool Trace inspector
- Multi-branch `parent_message_id` message version switcher

---

## 2. Folder Structure

```text
ChatGPT-App-Cluster-Context-Engineering/
├── AGENTS.md
├── PLANNING.md
├── TASK.md
├── docker-compose.yml
├── README.md
├── ARCHITECTURE.md
├── docs/
│   ├── HLD-BACKEND.md
│   ├── HLD-FRONTEND.md
│   └── CONFABULATION-AUDIT-REPORT.md
├── SRS/
├── backend/
│   ├── pyproject.toml
│   ├── Dockerfile
│   ├── alembic/versions/
│   ├── app/
│   │   ├── api/v1/endpoints/
│   │   ├── core/
│   │   ├── db/
│   │   ├── models/
│   │   ├── schemas/
│   │   ├── repositories/
│   │   ├── services/
│   │   ├── llm/tools/
│   │   └── events/
│   └── tests/
│       ├── unit/
│       └── integration/api/v1/
└── frontend/
    ├── package.json
    ├── Dockerfile
    └── src/
```

---

## 3. Engineering Guardrails
- Follow all Python commenting, type-hinting, and layering rules in [AGENTS.md](./AGENTS.md) (module/function docstrings + inline `# WHY:` comments for non-obvious invariants).
- Keep every source file modular and **< 500 lines of code**.
- Enforce **>= 85% backend test coverage** (`pytest --cov=app --cov-fail-under=85`) before starting FE work.
- All unit & integration tests mock external network/Ollama dependencies by default (`MockLLMProvider`), with an explicit `@pytest.mark.live_ollama` smoke test against local `gemma4:e2b`.
