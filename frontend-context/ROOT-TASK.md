# Task Tracker: Full-Stack ChatGPT Clone MVP

**Date Created:** 2026-12-01  
**Updated:** 2026-12-01  
**Coding Context Rules:** [AGENTS.md](./AGENTS.md) (Python 3.12, docstrings + `# WHY:` comments, `< 500` LOC, 4-layer separation)  
**Aligned HLDs:** [HLD-BACKEND.md](./docs/HLD-BACKEND.md) | [HLD-FRONTEND.md](./docs/HLD-FRONTEND.md)  
**BE `itr1`/`itr2` Plans:** [backend/PLANNING.md](./backend/PLANNING.md) | [backend/TASK.md](./backend/TASK.md)  
**Execution Order:** Backend MVP E2E (`B1`–`B4`, >= 85% coverage) -> Frontend MVP E2E (`F1`–`F3`, screenshots + user verification) -> Phase 2 Stretch (if time permits)  
**Target Local LLM:** Ollama `gemma4:e2b` on NVIDIA RTX 2060 (`default_num_ctx=4096`) + `MockLLMProvider` fallback

---

# PART A — BACKEND MVP E2E (Gate: Unit + Integration Tests >= 85% Coverage)

## Phase B1: BE Foundation, Database Schema & Authentication
- [x] **B1.1 Project Scaffolding, Config, CORS & Global Error Handlers**
  - [x] Pin Python `3.12` via `uv`, create `backend/pyproject.toml`, `.env.example`, `app/core/config.py` (`pydantic-settings`, `CORS_ORIGINS`, `ACCESS_TOKEN_EXPIRE_MINUTES=60`, non-dev `JWT_SECRET_KEY` startup guard), `app/core/logging.py` (JSON logs + `X-Request-ID`), and `app/core/exceptions.py` + `app/main.py` global exception handlers normalizing `AppException`, `HTTPException`, `RequestValidationError`, and `Exception` into `{detail, code, request_id}` plus `CORSMiddleware`.
  - [x] Create `docker-compose.yml` (`postgres:16`, `redis:7`) and verify Postgres/Redis connectivity.
  - [x] **Unit Tests:** `tests/unit/core/test_config_and_exceptions.py` (env defaults, non-dev secret guard, validation errors, unified error envelope formatting).
- [x] **B1.2 Async SQLAlchemy Models, Sequence Ordering & Idempotent Seed**
  - [x] Implement `app/db/base.py`, `app/db/session.py`, and ORM models (`User`, `UserSettings`, `Conversation`, `Message`) with `Message.sequence` (`BIGINT Identity`), `clock_timestamp()` `created_at`, `(conversation_id, sequence ASC)` index, `rich_blocks`, `is_stopped`, `feedback`, and `token_usage` JSONB.
  - [x] Configure async Alembic (`alembic/env.py`), generate initial migration, and create idempotent `app/db/seed.py` (`python -m app.db.seed`, safe on re-run: demo user + rich sample conversation with table, list, code, chart, SVG diagram image, and choice chips).
  - [x] **Unit Tests:** `tests/unit/repositories/test_models_schema.py` (model defaults, `sequence` ordering, constraints, cascade rules, relationships).
- [x] **B1.3 Auth, Security & Ownership Isolation**
  - [x] Implement `app/core/security.py` (Argon2id via `pwdlib[argon2]`, PyJWT access token issue/decode with `jti`).
  - [x] Implement `UserRepository`, `AuthService`, `app/core/dependencies.py` (`get_current_user`), and `POST /api/v1/auth/{register,login,logout}` (`409` duplicate email, `401` bad creds, `403` inactive) + `GET /api/v1/auth/me`.
  - [x] **Unit Tests:** `tests/unit/core/test_security.py` & `tests/unit/services/test_auth_service.py` (hash/verify, expired/tampered JWT, duplicate email `409`, inactive user `403`).
  - [x] **Integration Tests:** `tests/integration/api/v1/test_auth_api.py` (register auto-creates `user_settings`, login, `/me` 401/200, logout `jti` invalidation).
- [x] **B1.4 Phase B1 Coverage Gate**
  - [x] Run `pytest --cov=app --cov-fail-under=85` on Phase B1 modules and verify >= 85% coverage.

## Phase B2: Core REST APIs (Settings, Conversations, Messages, Export)
- [x] **B2.1 User Settings API**
  - [x] Implement `SettingsRepository`, `SettingsService`, and `GET/PATCH /api/v1/settings` (`theme_mode`, `default_model`, `system_prompt` max 4000 chars, `temperature` `0.0–2.0`, `stream_responses`, `enable_thinking`).
  - [x] **Unit Tests:** `tests/unit/services/test_settings_service.py` (default creation, partial updates, temperature/system_prompt/theme validation).
  - [x] **Integration Tests:** `tests/integration/api/v1/test_settings_api.py` (auth isolation, PATCH persistence, invalid temperature `422`).
- [x] **B2.2 Conversations CRUD, Search, Filter & Export**
  - [x] Implement `ConversationRepository` (scoped by `user_id`, search `q`, `from`/`to` `YYYY-MM-DD` dates via `Query(alias="from")`, `is_pinned DESC, updated_at DESC`, `{items, total, limit, offset}` pagination) & `ConversationService`.
  - [x] Implement `ExportService` (`.md` transcript formatter + structured `.json`, `422` on invalid format) and endpoints `GET/POST/PATCH/DELETE /api/v1/conversations` + `/export`.
  - [x] **Unit Tests:** `tests/unit/services/test_conversation_and_export.py` (search/filter params, foreign user returns `None`/404, Markdown/JSON export formatting).
  - [x] **Integration Tests:** `tests/integration/api/v1/test_conversations_api.py` (full CRUD, pin/rename, cross-user `404` isolation, date-range & keyword search, export download headers).
- [x] **B2.3 Messages History, Feedback & Sequence Truncation**
  - [x] Implement `MessageRepository` (filters `role IN ('user', 'assistant')`, ordered `sequence ASC`, `sequence >= target.sequence` truncate helper for Edit & Regenerate, `conversations.updated_at` bump, feedback update) & `GET /api/v1/conversations/{id}/messages` + `PATCH .../feedback`.
  - [x] **Unit Tests:** `tests/unit/repositories/test_message_repo.py` (`sequence` ordering, `tool`/`system` exclusion, feedback validation, truncate-on-edit/regenerate).
  - [x] **Integration Tests:** `tests/integration/api/v1/test_messages_api.py` (pagination, feedback persistence, cross-user `404`).
- [x] **B2.4 Phase B2 Coverage Gate**
  - [x] Run `pytest --cov=app --cov-fail-under=85` and verify >= 85% coverage.

## Phase B3: Resilient LLM Layer (`gemma4:e2b`), Streaming & Rich Content Tools
- [x] **B3.1 Provider Abstraction, Ollama (`gemma4:e2b`), Mock & Model Discovery**
  - [x] Implement `BaseLLMProvider`, `OllamaProvider` (RTX 2060 tuned: `think=false` default, `OLLAMA_NUM_CTX=4096`, sliding 16-message window, `/api/tags` discovery), `MockLLMProvider`, and `GET /api/v1/models`.
  - [x] **Unit Tests:** `tests/unit/llm/test_ollama_provider.py` & `tests/unit/llm/test_mock_provider.py` (mocked `httpx` streaming chunks, `think` toggle, context window slicing, timeout/error mapping, `/api/tags` parsing).
  - [x] **Integration Tests:** `tests/integration/api/v1/test_models_api.py` (mocked/live model discovery endpoint).
- [x] **B3.2 Canonical Rich Tools, Self-Healing Parser & Image/Chart/Choice Guarantees**
  - [x] Implement flat Pydantic-validated tools in `app/llm/tools/`: `render_chart` (canonical `ChartPayload`), `render_diagram` (deterministic `html.escape` inline SVG `ImagePayload`), and `present_choices` (`ChoicesBlock` `{type: "choices", payload: {items}}`).
  - [x] Implement `app/llm/tool_parser.py` (repairs stringified/fenced tool JSON, extracts fenced ```` ```chart ```` blocks into `ChartBlock`, validates Markdown image URLs `https://`/`/assets/`/`data:image/(png|jpeg|webp)`, provides deterministic 3-chip `ChoicesBlock` fallback, `MAX_TOOL_ITERATIONS = 3`).
  - [x] **Unit Tests:** `tests/unit/llm/test_tool_parser_and_tools.py` (malformed JSON recovery, chart extraction, SVG escaping, Markdown image URL validation, fallback chips, iteration cap).
- [x] **B3.3 Real-Time SSE Streaming, Sync Send/Regenerate, Auto-Title & Abort Handling**
  - [x] Implement `ChatService` / `ChatStreamService` orchestrating user message persistence, `edit_message_id` `sequence` truncate-and-replace, model precedence, bounded tool loop, typed SSE events (`meta`, `thinking`, `token`, `tool_call`, `tool_result`, `rich_block`, `choices`, `done`, `error`), `X-Accel-Buffering: no`, client disconnect abort (`is_stopped=true`), deterministic `0ms` auto-title, and sync JSON send & regenerate.
  - [x] Wire `POST /api/v1/conversations/{id}/messages`, `POST .../messages/stream`, `POST .../messages/{msg_id}/regenerate`, and `POST .../messages/{msg_id}/regenerate/stream`.
  - [x] **Unit Tests:** `tests/unit/services/test_chat_stream_service.py` (SSE event sequence, sync send & regenerate, tool loop emission, abort persistence, edit/regenerate `sequence` truncation, auto-title).
  - [x] **Integration Tests:** `tests/integration/api/v1/test_chat_stream_api.py` (SSE & sync E2E with `MockLLMProvider`, sync/SSE regenerate, edit-and-resend) + `@pytest.mark.live_ollama` smoke test against RTX 2060 `gemma4:e2b`.
- [x] **B3.4 Phase B3 Coverage Gate**
  - [x] Run `pytest --cov=app --cov-fail-under=85` and verify >= 85% coverage.

## Phase B4: Redis Caching, Rate Limiting, Probes & Final BE E2E Gate
- [x] **B4.1 Redis + In-Memory Hybrid Cache-Aside & JWT Blocklist**
  - [x] Implement `app/events/cache.py` (`CacheService` with Redis primary + bounded in-memory `TTLCache` fallback) for `v1:settings:{user_id}`, `v1:convs:{user_id}:default`, user-scoped `v1:conv:{user_id}:{conv_id}:msgs` (with ownership check prior to cache read), plus logout `jti` revocation.
  - [x] **Unit Tests:** `tests/unit/events/test_cache_service.py` (Redis hit/miss/invalidation, Redis outage automatic in-memory fallback).
  - [x] **Integration Tests:** `tests/integration/api/v1/test_cache_and_revocation.py` (cache hit/invalidation cycle, cross-user cache IDOR `404`, revoked token `401`).
- [x] **B4.2 Sliding-Window Rate Limiter & Telemetry**
  - [x] Implement `app/core/rate_limiter.py` (`X-RateLimit-*` headers + `429` with in-memory fallback and trusted `X-Forwarded-For`/`X-Real-IP` extraction) and `token_usage` telemetry (`ttft_ms`, `tokens_per_sec`, `cache_status`).
  - [x] **Unit Tests:** `tests/unit/core/test_rate_limiter.py` (window expiry, 429 enforcement, proxy IP parsing, fail-open).
  - [x] **Integration Tests:** `tests/integration/api/v1/test_rate_limit_and_telemetry.py` (rate-limit headers & 429 trigger, `done` telemetry fields).
- [x] **B4.3 Health Probes, Backend Dockerfile & Full BE Verification Gate**
  - [x] Implement `GET /health/live` & `GET /health/ready`, `backend/Dockerfile` (`python:3.12-slim`, `uvicorn --proxy-headers`), and wire `backend` into `docker-compose.yml` (`host.docker.internal:11434`).
  - [x] **Integration Tests:** `tests/integration/api/v1/test_health_api.py` (live `200`, ready `200`/`503` on dependency failure).
  - [x] **Final BE Gate:** Run full `pytest --cov=app --cov-report=term-missing --cov-fail-under=85` + `ruff check` + verify all Python files follow [AGENTS.md](./AGENTS.md) (docstrings, `# WHY:` comments, `< 500` LOC) + live curl/Docker smoke test with `gemma4:e2b` before starting Part B.

---

# PART B — FRONTEND MVP E2E (Detailed Task Breakdown: [frontend/TASK.md](./frontend/TASK.md))

## Phase F1: FE Foundation, MUI v6 Charcoal Theme, Auth & Layout Shell
- [x] **F1.1 Scaffold Vite + React 18 + TS + MUI v6 + TanStack Query + Zustand (`LumanChat`)**
  - [x] Initialize `frontend/` app with Vite `/api` & `/health` proxy, custom MUI `createTheme` (Charcoal Light/Dark palettes defaulting to `"dark"` on auth pages), unified `fetch` `apiClient` (Bearer injection, `401` redirect exempting `/auth/login` & `/auth/register`, `429` cooldown notice, ordered logout), Zustand stores (`authStore`, `chatStreamStore`, `uiStore`), and Login (with `"Fill Demo Account"`) / Register screens.
  - [x] **Unit Tests + DevTools QA + User Sign-Off:** Vitest suite, Chrome DevTools live verification (`1280x800` & `390x844`), and manual UX sign-off.
- [x] **F1.2 Auth Gate, 2-Pane ChatGPT Layout, Sidebar Search/Export, Settings Modal & Thread Preview Shell**
  - [x] Build `ProtectedRoute` auth-hydration loading gate, collapsible date-grouped sidebar (`Pinned`, `Today`, `Yesterday`, `Previous 7 Days`, `Older`; create, rename, pin, delete, debounced search/date-filter, empty search state, authenticated `fetch` + `Blob` export `.md`/`.json`), `404` missing conversation state, `SettingsDialog`, and visual `Composer` / plain thread preview shell.
  - [x] **Unit Tests + DevTools QA + User Sign-Off:** Vitest suite, Chrome DevTools live verification (empty state, seeded thread preview, mobile drawer, Settings modal), and manual UX sign-off.

## Phase F2: Real-Time SSE Streaming, Thinking UX, Rich Content & Message Actions
- [x] **F2.1 Core Chat & Reasoning Pipeline (SSE, Sync Fallback, Stop, Route-Abort & 3-Zone Thinking UX)**
  - [x] Implement `fetch` + `ReadableStream` SSE parser (all 9 events), sync fallback (`stream_responses=false`), Stop Generating (`AbortController`) + empty stopped state, route-change stream isolation/abort, Composer `Enter`/`Shift+Enter` + quick `Thinking` toggle pill, and 3-zone `MessageBubble` (`ThinkingAccordion` + tool steps vs actual response + `TelemetryCaption`).
  - [x] **Unit Tests + DevTools QA + User Sign-Off:** Vitest suite, Chrome DevTools live `gemma4:e2b` streaming + Thinking vs Response + Stop verification, and manual UX sign-off.
- [x] **F2.2 Rich Content & Recommended Actions (GFM Markdown, Code Highlight, Tables/Lists, Safe Images, Recharts & Choice Chips)**
  - [x] Implement `MarkdownRenderer` (`remark-gfm`, `rehype-highlight`, `rehype-sanitize`), `CodeBlock` + Copy Code, `ImageBlock` (`DOMPurify` SVG + safe `<img>` URLs), `ChartBlock` (**Recharts** Bar/Line/Area/Pie), and clickable `ChoiceChips` (Click sends, Shift+Click fills composer).
  - [x] **Unit Tests + DevTools QA + User Sign-Off:** Vitest suite, Chrome DevTools verification on seeded demo & live `gemma4:e2b` charts/diagrams/tables/chips in Dark & Light modes, and manual UX sign-off.
- [x] **F2.3 Interactive Message Actions (Inline Edit & Resend, Regenerate, Feedback, Copy Message & Error Retry)**
  - [x] Implement `MessageActions` (Copy raw Markdown, Regenerate SSE/Sync, 👍/👎 feedback), inline Edit & Resend (`edit_message_id` `sequence` truncation), and mid-stream error Retry.
  - [x] **Unit Tests + DevTools QA + User Sign-Off:** Vitest suite, Chrome DevTools live Edit & Resend / Regenerate / Feedback verification, and manual UX sign-off.

## Phase F3: Docker Packaging, CI & Submission Docs
- [x] **F3.1 Frontend Container, Nginx SSE Proxy & Full Containerized E2E**
  - [x] Create `frontend/Dockerfile` + `nginx.conf` (`proxy_buffering off` for SSE, `X-Forwarded-For`/`X-Real-IP`, SPA fallback) and wire into `docker-compose.yml`.
  - [x] **Container Build + DevTools QA + User Sign-Off:** Run full containerized stack (`http://localhost:3000`), capture final desktop/mobile `docs/screenshots/`, and complete user in-depth E2E sign-off.
- [x] **F3.2 CI Pipeline, Final Documentation & Submission Polish**
  - [x] Create `.github/workflows/ci.yml` (BE `pytest --cov-fail-under=85` + `ruff` + FE `vitest` + `tsc`/`vite build`).
  - [x] Write comprehensive `README.md` (setup, env vars, RTX 2060 Ollama instructions, screenshots) and `ARCHITECTURE.md` (trade-offs, local model constraints, **assumptions & known limitations**, and intentionally deferred JD enterprise tech / Phase 2 expansion plan).
  - [x] **Full-Stack Gate + DevTools Smoke Check + Final Sign-Off.**

---

# PART C — PHASE 2 OPTIONAL STRETCH ("If Time Permits", Post-MVP)
- [ ] **P2.1** Multi-tenant `tenant_id` workspace partitioning & RBAC.
- [ ] **P2.2** Context Engineering Presets & domain-specific tools (e.g., Supply Chain Copilot).
- [x] **P2.3** ~~Multimodal user vision image upload (`attachments` -> Ollama `images`).~~ *(Promoted to **Part D: Phase B5 -> F4**)*
- [ ] **P2.4** Redis Pub/Sub `chat.events` event bus & Tool Trace inspector.
- [ ] **P2.5** Multi-branch `parent_message_id` edit version history (`< 1 / 2 >`).

---

# PART D — MULTIMODAL IMAGE & PDF CHAT (`B5` -> `F4`)
*(Low-level subtasks: [backend/TASK.md](./backend/TASK.md) & [frontend/TASK.md](./frontend/TASK.md))*

## Phase B5: Backend Multimodal Attachments (Image Vision + PDF Context)
- [x] **B5.1 Dependencies, Storage Volume, `Attachment` ORM & Alembic Migration**
  - [x] Add `python-multipart`, `pillow`, and `pypdf` to `backend/pyproject.toml`, configure attachment limits in `app/core/config.py` / `.env.example`, wire `uploads_data:/app/uploads` in `docker-compose.yml`, create `Attachment` model + `Message.attachments` relationship, and generate Alembic migration `0002_attachments.py`.
- [x] **B5.2 Attachment Upload, Extraction, Ownership Isolation & Serving API**
  - [x] Implement `AttachmentRepository`, `AttachmentService` (magic-byte validation for PNG/JPEG/WEBP/PDF, Pillow EXIF/resize, `pypdf` bounded text extraction + scanned-PDF warning, disk cleanup), and `/api/v1/attachments` endpoints (`POST`, `GET .../content`, `GET .../text`, `DELETE`).
- [x] **B5.3 Multimodal Chat Pipeline (`gemma4:e2b` Vision + PDF Context), Export & BE Gate**
  - [x] Extend `LLMMessage.images`, `OllamaProvider`, `MockLLMProvider`, `SendMessageRequest.attachment_ids`, `MessageOut.attachments`, `build_llm_history` (PDF context + bounded recent vision images), Edit/Regenerate/Export parity, unit + integration + `@pytest.mark.live_ollama` + Newman tests, and pass `ruff` + `pytest --cov-fail-under=85` (keeping all files `< 500` LOC).

## Phase F4: Frontend Image & PDF Attachments UI, Preview & Containerized E2E
- [x] **F4.1 Nginx Upload Limit, Attachment API & `Composer` Attach / Drop / Paste UX**
  - [x] Configure `client_max_body_size 15m;` in `frontend/nginx.conf`, add `AttachmentOut` contracts, `apiUploadFile`, `src/api/attachments.ts`, `AttachmentDraftStrip`, and `Composer` file picker + drag-and-drop + clipboard image paste + attachment-only send.
- [x] **F4.2 Message Attachment Rendering, Lightbox / PDF Modal & Edit Retention**
  - [x] Render authenticated Blob image thumbnails (`AuthAttachmentImage` + `ImageLightboxDialog`) and PDF chips (`PdfPreviewDialog`) inside `UserMessageBubble`, wire `useChatActions` / Edit & Resend `attachment_ids`, and add Vitest unit/component coverage.
- [ ] **F4.3 Container Rebuild, Live CDP E2E Verification, User Sign-Off & Git Sync**
  - [ ] Rebuild Docker stack (`http://localhost:3000`), verify live `gemma4:e2b` Image Vision + multi-page PDF Q&A via Chrome DevTools MCP (`0` console errors), complete user sign-off, and sync updates to `lumenchat-backend`, `lumenchat-frontend`, and `lumenchat-context`.

---

## Discovered During Work
- *(2026-12-01)* Local `ollama` (`0.40.7`) and `gemma4:e2b` (`4.6 GB`, `default_num_ctx=4096`) + `gemma4:e4b` (`6.6 GB`, unbenchmarked on 6 GB VRAM) are installed locally; target verified `gemma4:e2b` (`OLLAMA_NUM_CTX=4096`).
- *(2026-12-01)* Host runs Python `3.14.8` with `uv 0.12.17`, Docker `29.9.2`, Node `v26.13.1`; pin Python `3.12` via `uv` and `python:3.12-slim` in Docker for consistent dependency wheels, using `pwdlib[argon2]` + `PyJWT`.
- *(2026-12-01)* Scope reconciled via [CONFABULATION-AUDIT-REPORT.md](./docs/CONFABULATION-AUDIT-REPORT.md) and verified by [HLD-ALIGNMENT-VERIFICATION-REPORT.md](./docs/HLD-ALIGNMENT-VERIFICATION-REPORT.md): resolved all 2 Blockers, 8 Majors, and 8 Minors (`Message.sequence` ordering, canonical `ChartPayload`/`ImagePayload`/`ChoicesBlock`, user-scoped message cache key, sync Regenerate, unified `fetch` `apiClient`, `DOMPurify` SVG sanitization, Nginx `proxy_buffering off` + forwarded IP headers).
- *(2026-12-02)* **Completed Spike — Steady Streaming Auto-Scroll & LLM Chart Row Normalization (`Phase F2`):**
  - [x] Replaced per-token `scrollIntoView({ behavior: "smooth" })` in `frontend/src/components/chat/MessageList.tsx` with thresholded sticky-bottom instant scroll (`isNearBottomRef`, `SCROLL_BOTTOM_THRESHOLD_PX = 80`, `overflowAnchor: "none"`) so streaming code blocks/charts stay steady and users can scroll up freely mid-stream (`ThinkingAndComposer.test.tsx` + CDP verified).
  - [x] Added `normalizeChartPayload` in `frontend/src/components/rich/ChartBlock.tsx` to recover minor local LLM row-key drift (`{ x_key, data }` inside `ChartPayload.data[]`) verified live against `gemma4:e2b`.
- *(2026-12-02)* **Mermaid Architecture Diagram Alignment (`docs/diagrams/*.mmd`):**
  - [x] Align backend (`B1`, `B3`, `B4`, `B5`) and frontend (`F1`–`F4`) Mermaid diagrams with the verified codebase (remove hallucinated FE symbols, fix attachment resize timing, local tool execution target, rate-limiter/cache separation, sync vs SSE commit order, modal ownership, and error/abort lifecycle).
  - [x] Wire all 9 exported Draw.io `.drawio.svg` diagrams into `docs/diagrams/README.md` (full gallery) and `README.md` (index table + collapsible overview previews) with verified file paths.
  - [x] Copy `B1`–`B5` into `backend/docs/diagrams/` and `F1`–`F4` into `frontend/docs/diagrams/`, update `backend/README.md` and `frontend/README.md` (plus `.dockerignore`), commit, and push `lumenchat-backend` (`dbb304f`) and `lumenchat-frontend` (`4eec662`) to `origin/main`.
  - [x] Add `docker-compose.yml`, updated `ARCHITECTURE.md`, and `docs/screenshots/*.png` to `lumenchat-backend`; update `backend/README.md` and `frontend/README.md` for B5/F4 multimodal & Compose instructions; sync `lumenchat-context`; verify `--no-cache` from-scratch Compose build + E2E smoke test through Nginx with backup image tags (`backup-20261202`).
  - [x] Generate formatted assignment submission reply email draft in `docs/email-draft/reply-email.md`.
  - [x] Attach Google Drive demo video link (`https://drive.google.com/file/d/1WogAp7oa1xggCR3m440CNTRuqplLGWRz/view?usp=sharing`) and silent-recording feature walkthrough to `docs/email-draft/reply-email.md`, `README.md`, `backend/README.md`, `frontend/README.md`, and `lumenchat-context`.
  - [x] Add full Ollama (`gemma4:e2b`, Linux `OLLAMA_HOST=0.0.0.0:11434`, `systemd`, `ufw`) and `LLM_PROVIDER=mock` setup instructions to `backend/README.md` (and `docs/email-draft/reply-email.md`), sync `lumenchat-context`, and push to GitHub.
  - [x] Update initial context in `docs/email-draft/reply-email.md` (keeping all draft details) and `README.md` / `backend/README.md` / `frontend/README.md` with the voiceover demo link (`https://drive.google.com/file/d/18MX3WAXSpKY408Jq8b-GL0c1OZ6poWNH/view?usp=sharing`) and push to GitHub.
  - [x] Make `Aniket1995/lumenchat-context` public via `gh repo edit` (confirmed all 3 repos `PUBLIC`) and update `docs/email-draft/reply-email.md` & `lumenchat-context/README.md`.
