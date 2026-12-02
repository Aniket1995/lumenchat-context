# Postman / Newman Live-Server Verification Plan (`NEWMAN_SUIT_PLANNING.md`)

**Date:** 2026-12-02  
**Target Project:** `/home/aniketb/workspace/Company-Assignments/Blue-Yonder/ChatGPT-App-Cluster-Context-Engineering`  
**Backend Target URL:** `http://localhost:8000` (Live Docker Compose stack: `chatgpt_clone_backend`, `chatgpt_clone_postgres`, `chatgpt_clone_redis`)  
**Audience:** Execution sub-agent / QA automation engineer (do **not** modify `PLANNING.md`, `TASK.md`, `backend/PLANNING.md`, or `backend/TASK.md`).

---

## 1. Purpose & Credibility Goals

Before starting frontend (`frontend/`) implementation against the FastAPI backend, we want a **reproducible, zero-mock-client, live-server Postman/Newman verification suite** that proves every FE-critical API contract works end-to-end over real HTTP against the running Dockerized backend (`http://localhost:8000`), backed by **three-way evidence**:

1. **HTTP / SSE Contract Verification (Newman):** Real HTTP requests, status codes, CORS/rate-limit/request-ID/export headers, JSON schemas, error envelopes, and deterministic SSE event streams (`event:` + `data:` blocks).
2. **PostgreSQL & Redis State Verification (Companion Verifier):** Direct SQL verification inside `chatgpt_clone_postgres` (`db: chatgpt_clone`, `user: postgres`, host port `5433`) confirming Argon2id password hashing, `user_settings` auto-provisioning, monotonic `messages.sequence`, `rich_blocks` & `token_usage` JSONB persistence, `is_stopped` flag persistence, `feedback` persistence, `ON DELETE CASCADE`, and Redis rate-limit / JWT blacklist behavior.
3. **Structured Backend Log Correlation (`docker logs chatgpt_clone_backend`):** Every Newman request injects a traceable `X-Request-ID` header (e.g., `newman-<case_id>-<uuid>`), and post-run verification confirms structured JSON logs emit matching `request_id`, HTTP completion records, auth/revocation warnings, rate-limit `429` warnings, export events, and chat/assistant persistence records without unhandled `500` tracebacks.

---

## 2. Target Architecture & Deliverables Layout

All Newman deliverables MUST live in a dedicated directory plus helper scripts so they remain cleanly separated from Python unit/pytest suites and `backend/` source code:

```text
ChatGPT-App-Cluster-Context-Engineering/
├── NEWMAN_SUIT_PLANNING.md
├── NEWMAN_SUIT_TASKS.md
├── newman/
│   ├── README.md                                  # Prerequisites, modes (--mock vs live_ollama), run instructions
│   ├── ChatGPT-Clone-FE-Critical.postman_collection.json
│   ├── environments/
│   │   ├── local-docker-mock.postman_environment.json
│   │   └── local-docker-ollama.postman_environment.json
│   └── reports/                                   # Git-ignored or generated per run (json/junit/cli/verification summary)
└── scripts/
    ├── run-newman-suite.sh                        # Orchestrates pre-checks, Newman runs, DB setup/verify, TCP-abort check, log check
    └── verify-newman-db-logs.py                   # Out-of-band PostgreSQL assertions, mid-stream TCP SSE abort check, & Docker log correlator
```

---

## 3. Verified Live-Server Contracts (Source of Truth)

All Newman tests MUST assert exact contracts verified in `docs/HLD-BACKEND.md`, `docs/HLD-FRONTEND.md`, `backend/app/main.py`, `backend/app/api/v1/endpoints/*.py`, `backend/app/schemas/*.py`, `backend/app/db/seed.py`, and `backend/app/llm/mock_provider.py`:

### 3.1 Runtime Environment & Containers (`docker-compose.yml` + `scripts/deploy-backend.sh`)
- `chatgpt_clone_backend`: exposed on `http://localhost:8000` (`--mock` default for deterministic testing; live Ollama optional).
- `chatgpt_clone_postgres`: container port `5432`, host port `5433`, DB `chatgpt_clone`, user `postgres`.
- `chatgpt_clone_redis`: host port `6379`.
- `CORS_ORIGINS`: `["http://localhost:5173", "http://localhost:3000"]`.
- `_EXPOSED_HEADERS` in `app/main.py`: `X-Request-ID`, `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`, `Retry-After`, `Content-Disposition`.
- Standard error envelope (`app/main.py`):
  ```json
  {"detail": "<string>", "code": "<ERROR_CODE>", "request_id": "<string>"}
  ```
  Known codes: `UNAUTHORIZED`, `FORBIDDEN`, `NOT_FOUND`, `CONFLICT`, `VALIDATION_ERROR`, `RATE_LIMIT_EXCEEDED`, `LLM_PROVIDER_ERROR`, `INTERNAL_SERVER_ERROR`.
- Rate limit defaults (`docker-compose.yml`):
  - Auth endpoints (`/api/v1/auth/*`): `RATE_LIMIT_AUTH_REQUESTS=20` per `RATE_LIMIT_AUTH_WINDOW_SECONDS=60`.
  - Chat endpoints (`/messages`, `/messages/stream`, `/regenerate`, `/regenerate/stream`): `RATE_LIMIT_CHAT_REQUESTS=30` per `RATE_LIMIT_CHAT_WINDOW_SECONDS=60`.
- Seeded Demo Account (`app/db/seed.py`):
  - `DEMO_EMAIL = "demo@example.com"`
  - `DEMO_PASSWORD = "DemoPass123!"`
  - `DEMO_CONVERSATION_TITLE = "Platform Architecture & Rich Content Demo"` (contains `chart`, `image` inline SVG, and `choices` `rich_blocks`).

### 3.2 Validation Bounds (`app/schemas/*.py`)
- `RegisterRequest`: `username` (`2..64`), `password` (`8..128`), `email`.
- `UserSettings`: `theme_mode` (`"light" | "dark"`), `temperature` (`0.0..2.0`, strictly rejects booleans and `null`), `system_prompt` (`<= 4000` chars).
- `Feedback`: `"up" | "down" | null`.

### 3.3 Deterministic `MockLLMProvider` Triggers (`app/llm/mock_provider.py`)
When `chatgpt_clone_backend` runs via `./scripts/deploy-backend.sh --mock`:
- Prompt containing `"diagram"` or `"svg"` -> triggers `render_diagram` -> emits `tool_call`, `tool_result`, `rich_block` (`kind: "image"` with inline SVG).
- Prompt containing `"choices"`, `"options"`, or `"suggest"` -> triggers `present_choices` -> emits `tool_call`, `tool_result`, `choices` (choice chips).
- Prompt containing `"chart"`, `"graph"`, or `"plot"`:
  - With `"fenced"` -> emits fenced ```` ```chart ```` block parsed into `rich_block` (`kind: "chart"`).
  - Without `"fenced"` -> triggers `render_chart` tool -> emits `tool_call`, `tool_result`, `rich_block` (`kind: "chart"`).
- Prompt containing `"slow"` or `"abort"` -> emits chunked stream (ideal for out-of-band mid-stream TCP abort check).
- Default prompt -> emits 3 streamed text chunks.

### 3.4 SSE Streaming Contract (`POST /messages/stream` & `POST /regenerate/stream`)
- Response headers: `Content-Type: text/event-stream...`, `X-Accel-Buffering: no`, `Cache-Control: no-cache`, plus `X-Request-ID` & `X-RateLimit-*`.
- 9 event types: `meta`, `thinking`, `tool_call`, `tool_result`, `rich_block`, `token`, `choices`, `done`, `error`.

---

## 4. Technical Strategy & Handling Newman Limitations

Newman executes in Node.js as a sequential HTTP runner. To guarantee **100% genuine end-to-end verification** without faking checks inside JS, the architecture explicitly pairs Newman with targeted companion verification steps:

### 4.1 Traceable `X-Request-ID` Injection (Collection Pre-Request Script)
- Every request in the collection inherits a Collection-level **Pre-request Script** that generates a deterministic, searchable correlation ID:
  - Example: `const slug = pm.info.requestName.toLowerCase().replace(/[^a-z0-9]+/g, '-').slice(0, 32); const reqId = 'newman-' + slug + '-' + Date.now() + '-' + Math.random().toString(16).slice(2, 8);`
  - Sets `X-Request-ID` header dynamically on the request (`pm.request.headers.upsert({ key: 'X-Request-ID', value: reqId })`), echoes it into test names or console logs, AND Newman's `--reporter-json` captures both request headers and response headers so `verify-newman-db-logs.py` can read every `X-Request-ID` directly from the Newman JSON report and correlate it against `docker logs chatgpt_clone_backend`.
- Collection-level **Test Script** verifies globally (unless overridden/expected otherwise):
  - Response header `X-Request-ID` echoes the sent value (verifying `RequestIDMiddleware` ASGI compatibility, including on SSE and `OPTIONS`).
  - Response time sanity check and valid JSON parsing when `Content-Type` is `application/json`.

### 4.2 Rate-Limit Isolation Across Folders
- Because auth (`20/60s`) and chat (`30/60s`) quotas share per-IP/user keys in Redis, normal functional folders MUST NOT collide with the `429` exhaustion folder:
  - Functional folders (`01` through `04`) assign clean synthetic client IPs per folder (e.g., `X-Forwarded-For: 10.240.1.10`, `10.240.2.10`, etc.) **or** stay comfortably below 20 auth / 30 chat calls, while the dedicated `05_Security_Isolation_And_RateLimits` folder uses its own dedicated IP (`X-Forwarded-For: 10.240.99.99`) and dedicated throwaway test user to deterministically exhaust the quota (`21st` auth or `31st` chat call -> `429`) and assert `Retry-After`, `X-RateLimit-Remaining: 0`, and `code === "RATE_LIMIT_EXCEEDED"`.
  - *(Note: The agent must check how `app/core/rate_limiter.py` derives its key—client IP vs `user_id`—before authoring `05` so the exhaustion test targets the exact key dimension cleanly without poisoning subsequent folders. Run `05` **last**.)*

### 4.3 SSE Parsing in Newman (`pm.response.text()`)
- Newman waits for the SSE HTTP stream to close (`done` event) and exposes the full raw SSE payload in `pm.response.text()`.
- Write a shared **Collection helper function** (stored in a collection variable or repeated cleanly via `pm.globals`/`eval` pattern supported in Postman sandbox) that parses `pm.response.text()` split on `\n\n` into structured `{ event, id, data }` objects so every SSE test asserts exact event ordering (`meta` first, `done` last, `token` / `tool_call` / `tool_result` / `rich_block` / `choices` present in exact sequence) and validates JSON `data` payloads.

### 4.4 Four Checks That Require Out-of-Band Companion Steps (`scripts/verify-newman-db-logs.py`)
Newman alone cannot open PostgreSQL sockets, mutate `users.is_active=false`, or intentionally drop a mid-flight TCP socket during SSE:

1. **Seeded Inactive-User (`403`) Account Setup (Pre-Newman DB Hook):**
   - `verify-newman-db-logs.py --phase pre` (or a dedicated step before running `01_Auth_Session_Security`) ensures/creates or toggles a known test account (`newman-disabled@example.com`) with `is_active = false` in `users` (after registering via API or seeding cleanly), so Newman can make a genuine `POST /api/v1/auth/login` call and assert `403` (`code: "FORBIDDEN"`).
2. **PostgreSQL Persistence Assertions (Post-Newman DB Audit):**
   - `verify-newman-db-logs.py --phase post --report newman/reports/run-report.json` queries `chatgpt_clone_postgres` via `docker exec -i chatgpt_clone_postgres psql -U postgres -d chatgpt_clone` using the test run's `user_email`, `conv_id`, and `msg_id` exported/recorded from Newman JSON report or known test prefixes:
     - `users.hashed_password` starts with `$argon2id$`.
     - `user_settings` row auto-created on register and updated via `PATCH /api/v1/settings`.
     - `messages.sequence` strictly monotonic (`1, 2, 3, ...`) within a conversation.
     - `messages.rich_blocks` JSONB contains persisted `chart`, `image` (SVG), and `choices` objects matching API responses.
     - `messages.token_usage` JSONB persisted on assistant messages.
     - `messages.feedback` persisted (`'up'` / `'down'` / `NULL`).
     - Edit & branch (`PUT /messages/{id}`) and Regenerate (`POST /regenerate`) pruned/replaced subsequent turns in DB.
     - `DELETE /api/v1/conversations/{id}` cascaded cleanly (`0` remaining `messages` rows for that `conv_id`).
3. **Genuine Mid-Stream TCP Client Disconnect (`Stop Generating` -> `is_stopped=true`):**
   - `verify-newman-db-logs.py` (using Python `httpx` streaming or `curl --max-time` against `POST /api/v1/conversations/{id}/messages/stream` with prompt `"Generate a slow abort test response"`) reads at least `meta` + initial `token` chunk, abruptly closes the TCP socket mid-stream, waits briefly (~500ms) for the backend `finally:` persistence hook, and verifies **both**:
     - `GET /api/v1/conversations/{id}/messages` returns the partial assistant message with `is_stopped: true`.
     - PostgreSQL `messages` table has `is_stopped = true` for that message ID.
     - `docker logs chatgpt_clone_backend` logged the abort/disconnect & persistence cleanly with matching `X-Request-ID`.
4. **Docker Log Correlation Audit (`docker logs chatgpt_clone_backend`):**
   - Extracts every `X-Request-ID` from `newman/reports/run-report.json` (plus the companion TCP-abort request ID), reads recent JSON logs from `docker logs chatgpt_clone_backend`, and asserts:
     - Every Newman `X-Request-ID` appears in structured JSON logs with matching HTTP status code.
     - Key domain log events exist (register/login, revoked JWT `401`, rate-limit `429`, conversation export, assistant message persistence).
     - **Zero** unintended `500` / `INTERNAL_SERVER_ERROR` / Python traceback entries for any Newman `X-Request-ID`.

---

## 5. Collection Folder & Test Matrix (All 6 FE-Critical Groups)

The Postman collection (`ChatGPT-Clone-FE-Critical.postman_collection.json`) MUST execute in deterministic folder order (`00` -> `05`), passing tokens and IDs via collection/environment variables cleanly. Every test run generates unique timestamps/random suffixes for throwaway users (`newman_a_<ts>@example.com`, `newman_b_<ts>@example.com`) so runs are **idempotent** against an already-populated DB without requiring a destructive wipe.

### Folder `00_Gateway_CORS_Health`
Critical for app bootstrap, Docker orchestration probes, and browser CORS preflight.
1. `GET /health` -> `200`, `{status: "ok"}`, `X-Request-ID` echoed.
2. `GET /health/ready` -> `200`, DB + Redis readiness checks `"ok"`.
3. `OPTIONS /api/v1/auth/login` (with `Origin: http://localhost:5173`, `Access-Control-Request-Method: POST`, `Access-Control-Request-Headers: Content-Type, Authorization, X-Request-ID`) -> `200`/`204`, asserts `Access-Control-Allow-Origin: http://localhost:5173` and `Access-Control-Expose-Headers` includes `X-Request-ID`, `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`, `Retry-After`, `Content-Disposition`.
4. `OPTIONS /api/v1/conversations` (disallowed origin `Origin: http://evil.example.com`) -> asserts `Access-Control-Allow-Origin` is **not** `http://evil.example.com`.

### Folder `01_Auth_Session_Security`
Critical for FE auth context, token storage, duplicate-account UX, and logout cleanup (`HLD-FRONTEND.md`).
1. `POST /api/v1/auth/register` (User A: unique email, valid username `2..64`, password `8..128`) -> `201`, stores `user_a_email`, `user_a_id`, `user_a_token`, asserts `token_type: "bearer"`, `X-RateLimit-*` present.
2. `POST /api/v1/auth/register` (Duplicate User A email) -> `409`, `code: "CONFLICT"`, `detail`, `request_id`.
3. `POST /api/v1/auth/register` (Validation error: short password `< 8` / bad email) -> `422`, `code: "VALIDATION_ERROR"`, standard error envelope.
4. `POST /api/v1/auth/login` (Wrong password -> `401` exemption test for FE `apiClient`) -> `401`, `code: "UNAUTHORIZED"`, standard error envelope.
5. `POST /api/v1/auth/login` (Disabled user `newman-disabled@example.com` prepared by pre-hook) -> `403`, `code: "FORBIDDEN"`.
6. `POST /api/v1/auth/login` (Valid User A credentials) -> `200`, updates `user_a_token`.
7. `GET /api/v1/auth/me` (With `user_a_token`) -> `200`, matches `id`, `email`, `username`, `is_active: true`.
8. `GET /api/v1/auth/me` (Missing token) -> `401`, `code: "UNAUTHORIZED"`.
9. `POST /api/v1/auth/logout` (Throwaway logout token) -> `204` or `200` (check exact endpoint code first in `app/api/v1/endpoints/auth.py`!), then immediately `GET /api/v1/auth/me` with that **same** revoked JWT -> `401`, `code: "UNAUTHORIZED"` (proves Redis `v1:jwt:blacklist:{jti}` enforcement).
10. `POST /api/v1/auth/login` (Seeded `demo@example.com` / `DemoPass123!`) -> `200`, stores `demo_token`.

### Folder `02_Settings_Models`
Critical for FE sidebar model picker, temperature slider, system prompt drawer, and dark/light theme sync.
1. `GET /api/v1/models` (Authenticated User A) -> `200`, non-empty array with active model metadata (`name`/`id`, context/capability fields).
2. `GET /api/v1/settings` (User A right after register) -> `200`, validates default `theme_mode`, `temperature`, `selected_model`, `stream_responses`, `system_prompt`.
3. `PATCH /api/v1/settings` (Update `theme_mode: "dark"`, `temperature: 0.7`, `system_prompt: "Be concise."`, `stream_responses: false`) -> `200`, values persisted; verify via subsequent `GET /api/v1/settings`.
4. `PATCH /api/v1/settings` (Negative bounds: `temperature: 2.5`, `temperature: true`, `theme_mode: "purple"`, `system_prompt` > `4000` chars) -> `422`, `code: "VALIDATION_ERROR"`.
5. `PATCH /api/v1/settings` (Restore `stream_responses: true`, `temperature: 0.3` for User A).

### Folder `03_Conversations_Search_Export_And_DemoSeed`
Critical for FE sidebar history, search, auto-rename, deletion, export Blob download, and initial rich-content rendering.
1. `GET /api/v1/conversations` (Demo user `demo_token`) -> `200`, locates `"Platform Architecture & Rich Content Demo"`, stores `demo_conv_id`.
2. `GET /api/v1/conversations/{{demo_conv_id}}/messages` (Demo user) -> `200`, verifies seeded `rich_blocks` contain `chart`, `image` (SVG), and `choices` blocks matching FE `RichBlockRenderer` schemas.
3. `POST /api/v1/conversations` (User A creates conversation) -> `201`, stores `conv_id_1`.
4. `POST /api/v1/conversations` (User A creates 2nd conversation for delete/search coverage) -> `201`, stores `conv_id_2`.
5. `PATCH /api/v1/conversations/{{conv_id_1}}` (`{"title": "Alpha Searchable Topic"}`) -> `200`, verifies title updated and `updated_at` returned.
6. `GET /api/v1/conversations?q=Alpha` -> `200`, includes `conv_id_1` and excludes unrelated titles; also verify `limit`/`offset` & `from`/`to` date params return `200`.
7. `GET /api/v1/conversations/{{conv_id_1}}/export?format=md` -> `200`, `Content-Disposition` contains `attachment` + safe `.md` filename (no `..` traversal); response body is valid Markdown.
8. `GET /api/v1/conversations/{{conv_id_1}}/export?format=json` -> `200`, `Content-Disposition` contains `.json`; valid JSON export schema.
9. `DELETE /api/v1/conversations/{{conv_id_2}}` -> `204` (or exact route code), then `GET /api/v1/conversations/{{conv_id_2}}/messages` -> `404` (`code: "NOT_FOUND"`).

### Folder `04_Chat_SSE_Sync_Tools_Edit_Regen_Feedback`
Critical for FE chat workspace (`stream_responses=true` & `false`), Recharts charts, inline SVG diagrams, choice chips, message edit/branch, regenerate, and feedback.
1. **Sync Chat Turn (`POST /api/v1/conversations/{{conv_id_1}}/messages`)**:
   - Sends `"Hello from Newman sync check"` -> `200`, asserts `ChatTurnResponse` (`conversation_title`, `user_message`, `assistant_message`), `sequence` = 1 and 2, `token_usage` present; saves `sync_user_msg_id`, `sync_assistant_msg_id`.
2. **SSE Text Chat Turn (`POST /api/v1/conversations/{{conv_id_1}}/messages/stream`)**:
   - Sends `"Explain modular architecture briefly"` -> `200`, asserts `X-Accel-Buffering: no`, `Cache-Control: no-cache`, parses SSE stream: asserts `meta` -> `token`(s) -> `done`, saves `sse_user_msg_id`, `sse_assistant_msg_id`.
3. **SSE Chart Tool Turn (`POST .../messages/stream`)**:
   - Prompt `"Show a bar chart of latency metrics"` -> parses SSE, asserts `tool_call` (`render_chart`), `tool_result`, `rich_block` (`kind: "chart"`, Recharts-compatible payload), `done`.
4. **SSE Fenced Chart Fallback Turn (`POST .../messages/stream`)**:
   - Prompt `"Plot a fenced chart of throughput"` -> parses SSE, asserts `rich_block` (`kind: "chart"`), `done`.
5. **SSE SVG Diagram Turn (`POST .../messages/stream`)**:
   - Prompt `"Draw an architecture diagram in svg"` -> parses SSE, asserts `tool_call` (`render_diagram`), `tool_result`, `rich_block` (`kind: "image"`, `<svg` payload), `done`.
6. **SSE Choice Chips Turn (`POST .../messages/stream`)**:
   - Prompt `"Suggest next options with choices"` -> parses SSE, asserts `tool_call` (`present_choices`), `tool_result`, `choices` event with selectable options array, `done`.
7. **Sync Rich-Block Parity Check (`POST .../messages`)**:
   - Prompt `"Show a chart summary"` -> `200`, `assistant_message.rich_blocks` contains persisted `chart` block.
8. **Message Feedback (`PATCH /api/v1/conversations/{{conv_id_1}}/messages/{{sse_assistant_msg_id}}/feedback`)**:
   - Body `{"feedback": "up"}` -> `200`; `{"feedback": "down"}` -> `200`; `{"feedback": null}` -> `200`; invalid `{"feedback": "meh"}` -> `422`.
9. **Regenerate Sync (`POST /api/v1/conversations/{{conv_id_1}}/messages/{{sync_assistant_msg_id}}/regenerate`)**:
   - Asserts `200`, returns regenerated assistant turn.
10. **Regenerate SSE (`POST /api/v1/conversations/{{conv_id_1}}/messages/{{sse_assistant_msg_id}}/regenerate/stream`)**:
    - Asserts `200`, `meta` -> `token` -> `done`.
11. **Edit & Branch (`PUT /api/v1/conversations/{{conv_id_1}}/messages/{{sync_user_msg_id}}`)**:
    - Edits earlier user message content -> `200`, then `GET /messages` asserts subsequent turns after `sync_user_msg_id` were truncated/replaced cleanly (`sequence` strictly monotonic, no stale trailing turns).

### Folder `05_Security_Isolation_And_RateLimits`
Critical for multi-tenant security and FE `429` cooldown banner handling.
1. **Register User B (`POST /api/v1/auth/register`)** -> `201`, stores `user_b_token`.
2. **Cross-User Isolation (`user_b_token` accessing User A's `{{conv_id_1}}`):**
   - `GET /api/v1/conversations/{{conv_id_1}}` -> `404` (`NOT_FOUND`)
   - `PATCH /api/v1/conversations/{{conv_id_1}}` -> `404` (`NOT_FOUND`)
   - `DELETE /api/v1/conversations/{{conv_id_1}}` -> `404` (`NOT_FOUND`)
   - `GET /api/v1/conversations/{{conv_id_1}}/messages` -> `404` (`NOT_FOUND`)
   - `GET /api/v1/conversations/{{conv_id_1}}/export?format=md` -> `404` (`NOT_FOUND`)
   - `POST /api/v1/conversations/{{conv_id_1}}/messages` -> `404` (`NOT_FOUND`)
   - `POST /api/v1/conversations/{{conv_id_1}}/messages/stream` -> `404` (`NOT_FOUND`)
3. **Auth Rate-Limit `429` Trigger (Isolated IP / Loop via `postman.setNextRequest` or dedicated requests):**
   - Uses dedicated `X-Forwarded-For` header (if trusted) or tests configured limit (`20` reqs/60s -> `21st` req) against `/api/v1/auth/login` with dummy credentials -> asserts `429`, `Retry-After` > 0, `X-RateLimit-Remaining: 0`, `code: "RATE_LIMIT_EXCEEDED"`.
   - *(Note: Verify in `app/core/rate_limiter.py` whether rate limiter reads `request.client.host` directly or `X-Forwarded-For`; if it ignores `X-Forwarded-For`, see Section 4.2 & execute the `429` test at the very end using a transient rate-limit override or dedicated run so it cannot block normal runs.)*

---

## 6. Optional Live Ollama (`gemma4:e2b`) Verification Mode

In addition to deterministic `--mock` runs, provide `local-docker-ollama.postman_environment.json` where:
- Host Ollama runs with `OLLAMA_HOST=0.0.0.0:11434` (`gemma4:e2b` pulled) and Docker backend uses live Ollama (`--ollama` / `USE_MOCK_LLM=false`).
- SSE/Sync assertions relax exact canned `MockLLMProvider` strings and instead verify structural invariants: valid `meta` + `>= 1 token` + `done`, valid `token_usage` (> 0 prompt/completion tokens), latency bounds (`< 60s`), and DB persistence.

---

## 7. Acceptance & Exit Criteria for the Executing Agent

The Newman verification effort is complete **only** when the executing agent produces and verifies:
1. All deliverable files in `newman/` and `scripts/` pass syntax/lint checks (`jq` / JSON validation, `bash -n`, `ruff`/`py_compile` for Python verifier).
2. One command (`./scripts/run-newman-suite.sh`) runs end-to-end against live `http://localhost:8000` (`chatgpt_clone_backend`), outputting:
   - Newman CLI + JSON report with **0 failed assertions**.
   - Companion DB verification report with **all PostgreSQL invariants passing** (Argon2id hash, monotonic sequences, rich_blocks JSONB, token_usage, feedback, cascade delete, `is_stopped=true`).
   - Companion mid-stream TCP abort check passing against live SSE.
   - Structured Docker log correlation confirming **100% of sent `X-Request-ID`s** appear in `chatgpt_clone_backend` JSON logs with expected status codes and **0 unhandled `500` tracebacks**.
3. An execution summary / verification section is added to `newman/README.md` (without touching `PLANNING.md`, `TASK.md`, `backend/PLANNING.md`, or `backend/TASK.md`).
