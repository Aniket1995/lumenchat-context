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

### Part B — Frontend MVP Phases (`F1`–`F3`, Gate: Vitest + DevTools Screenshots + User Sign-Off)
*(Detailed orchestrator blueprint: [frontend/PLANNING.md](./frontend/PLANNING.md) & [frontend/TASK.md](./frontend/TASK.md))*
5. **Phase F1 — FE Foundation, MUI v6 Charcoal Theme, Auth & Layout Shell (`F1.1`–`F1.2`):**
   - Vite + React 18 + TS + MUI v6 custom Light/Dark charcoal theme (`LumanChat`) + React Router + TanStack Query v5 + Zustand + unified `fetch` `apiClient` (Bearer, `/login`/`/register` `401` exemption, ordered logout, `429` handling) + Vite `/api` proxy.
   - Login (with `"Fill Demo Account"`) / Register flows, auth-hydration gate, 2-pane responsive ChatGPT layout, collapsible date-grouped sidebar (search/filter, pin, rename, delete, authenticated Blob `.md`/`.json` export), `SettingsDialog`, `404` missing conversation state, and visual Composer/thread preview shell.
6. **Phase F2 — Streaming Chat, Thinking UX, Rich Content & Message Actions (`F2.1`–`F2.3`):**
   - `F2.1`: SSE `fetch` + `ReadableStream` client, sync fallback (`stream_responses=false`), Stop Generating (`AbortController`), route-change stream isolation/abort, Composer quick `Thinking` toggle, and **3-zone `MessageBubble` (`ThinkingAccordion` + tool steps vs actual response + `TelemetryCaption`)**.
   - `F2.2`: GFM Markdown + syntax-highlighted code (`rehype-highlight`) + Copy Code + Tables/Lists + Safe Images (`ImageBlock` with `DOMPurify` SVG sanitization & sanitized Markdown images) + **Recharts** interactive graphs + clickable **Choice Menu chips**.
   - `F2.3`: Action Buttons (inline Edit & Resend `edit_message_id`, Regenerate SSE/Sync, 👍/👎 feedback, Copy raw Markdown, stream error Retry).
7. **Phase F3 — Docker Nginx Integration, Final E2E Walkthrough & Docs (`F3.1`–`F3.2`):**
   - `frontend/Dockerfile` + Nginx `/api` proxy (`proxy_buffering off` for SSE + `X-Forwarded-For`/`X-Real-IP`) wired into `docker-compose.yml`.
   - Full containerized desktop/mobile Chrome DevTools screenshot verification, **user in-depth E2E verification**, `.github/workflows/ci.yml`, `README.md`, and `ARCHITECTURE.md` (trade-offs, assumptions/limitations, and Phase 2 / deferred JD enterprise tech notes).

### Part C — Phase 2 Backlog ("If Time Permits", Post-MVP)
- Multi-tenant `tenant_id` workspace isolation & RBAC
- Context Presets & domain-specific tools (e.g., Supply Chain Copilot)
- ~~Multimodal user image upload (`attachments` -> Ollama `images`)~~ *(Promoted to **Part D: Phase B5 -> F4**)*
- Redis Pub/Sub `chat.events` event bus & Tool Trace inspector
- Multi-branch `parent_message_id` message version switcher

### Part D — Multimodal Image & PDF Chat Extension (`B5` -> `F4`, Gate: >= 85% BE Coverage + Vitest + CDP E2E + Sign-Off)
*(Low-level plans: [backend/PLANNING.md](./backend/PLANNING.md) & [frontend/PLANNING.md](./frontend/PLANNING.md))*
8. **Phase B5 — Backend Multimodal Attachments (Image Vision + PDF Extraction):**
   - `python-multipart`, `pillow`, and `pypdf` dependencies + named Docker `uploads_data` volume (`/app/uploads`).
   - `attachments` ORM model + Alembic migration (`0002_attachments.py`), `AttachmentRepository`, `AttachmentService` (MIME + magic-byte validation, `10 MB` cap, Pillow EXIF/resize to `<= 1024px` for vision, `pypdf` page/text extraction + scanned-PDF detection), and `/api/v1/attachments` endpoints (`POST`, `GET .../content`, `GET .../text`, `DELETE`).
   - Extend `LLMMessage.images`, `OllamaProvider` (`gemma4:e2b` native `vision`), `MockLLMProvider`, `SendMessageRequest.attachment_ids`, `MessageOut.attachments`, `build_llm_history` (bounded PDF context + recent vision turns), Edit/Regenerate/Export parity, and `>= 85%` coverage gate.
9. **Phase F4 — Frontend Image & PDF Attachments UI, Preview & Containerized E2E:**
   - `frontend/nginx.conf` `client_max_body_size 15m;`, `src/api/attachments.ts`, and multipart `apiUploadFile` in `src/api/client.ts`.
   - `Composer` attachment picker (`.png,.jpg,.jpeg,.webp,.pdf`), drag-and-drop, clipboard paste, `AttachmentDraftStrip` (thumbnail + PDF page/scanned badges + remove), and attachment-only submission support.
   - `UserMessageBubble` authenticated Blob image thumbnails + click-to-zoom `ImageLightboxDialog`, clickable PDF chips + `PdfPreviewDialog`, Edit & Resend attachment retention, Vitest suite, Chrome DevTools `:3000` live `gemma4:e2b` vision & PDF E2E verification, and user sign-off.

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
