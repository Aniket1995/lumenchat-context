# Postman / Newman Live-Server Test Suite Tasks (`NEWMAN_SUIT_TASKS.md`)

**Date:** 2026-12-02  
**Plan Reference:** [NEWMAN_SUIT_PLANNING.md](./NEWMAN_SUIT_PLANNING.md)  
**Target Workspace:** `/home/aniketb/workspace/Company-Assignments/Blue-Yonder/ChatGPT-App-Cluster-Context-Engineering`  
**Strict Rules for Executing Agent:**
- **DO NOT** edit `PLANNING.md`, `TASK.md`, `backend/PLANNING.md`, or `backend/TASK.md`.
- **DO NOT** modify `pm.test` assertions to "make a failing backend pass" if a real backend bug is uncovered—document any real bug clearly and fix/escalate at the source.
- Inspect exact backend implementation details (e.g., `app/core/rate_limiter.py`, `app/api/v1/endpoints/auth.py` logout status code, `app/schemas/*.py` exact field names) before writing assertions so there is zero schema guesswork.

---

## Milestone 1: Environment & Contract Pre-Flight

- [ ] **NM-001: Verify Live Backend & Tooling Prerequisites**
  - Confirm Docker containers `chatgpt_clone_backend`, `chatgpt_clone_postgres`, and `chatgpt_clone_redis` are running and healthy (`docker ps`, `curl -fsS http://localhost:8000/health/ready`).
  - Confirm Node.js + `newman` CLI (`npx newman --version` or global `newman --version`) and `newman-reporter-htmlextra` (optional) or built-in `cli,json,junit` reporters are available; install locally or globally if missing without polluting `backend/`.
  - Verify `psql` is reachable via `docker exec -i chatgpt_clone_postgres psql -U postgres -d chatgpt_clone -c '\dt'`.

- [ ] **NM-002: Inspect Exact Wire Details Before Authoring Collection**
  - Read `backend/app/core/rate_limiter.py` to confirm exact client key derivation (`client.host` vs `X-Forwarded-For` vs `user_id`) and exact HTTP headers emitted (`X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`, `Retry-After`).
  - Verify exact HTTP status codes & response payloads for:
    - `POST /api/v1/auth/logout` (`204` vs `200`)
    - `DELETE /api/v1/conversations/{id}` (`204` vs `200`)
    - `GET /api/v1/models` response shape
    - `GET /api/v1/conversations/{id}/export?format=json` JSON structure
    - `PUT /api/v1/conversations/{id}/messages/{msg_id}` request & response shape
    - `POST /api/v1/conversations/{id}/messages/{msg_id}/regenerate` request body (optional vs `{}`) & response shape.

---

## Milestone 2: Postman Environments & Shared Sandbox Helpers

- [ ] **NM-003: Create `newman/` Directory & Environment JSON Files**
  - Create `newman/environments/local-docker-mock.postman_environment.json` with variables:
    - `base_url = "http://localhost:8000"`
    - `origin_allowed = "http://localhost:5173"`
    - `origin_disallowed = "http://evil.example.com"`
    - `demo_email = "demo@example.com"`
    - `demo_password = "DemoPass123!"`
    - `disabled_email = "newman-disabled@example.com"`
    - `disabled_password = "DisabledPass123!"`
    - `rate_limit_auth_max = "20"`
    - `mode = "mock"`
    - Placeholders: `run_id`, `user_a_email`, `user_a_password`, `user_a_token`, `user_a_logout_token`, `user_b_email`, `user_b_password`, `user_b_token`, `demo_token`, `demo_conv_id`, `conv_id_1`, `conv_id_2`, `sync_user_msg_id`, `sync_assistant_msg_id`, `sse_user_msg_id`, `sse_assistant_msg_id`.
  - Create `newman/environments/local-docker-ollama.postman_environment.json` (`mode = "live_ollama"`, relaxed LLM content expectations, extended timeout expectations).

- [ ] **NM-004: Author Collection-Level Pre-Request & Global Assertion Scripts**
  - In `newman/ChatGPT-Clone-FE-Critical.postman_collection.json`:
    - Collection **Pre-request Script**:
      - Initialize `run_id` once if unset (`Date.now()`).
      - Generate a unique per-request `X-Request-ID`: `newman-<run_id>-<sanitized_request_name>-<uuid_slice>` and upsert header `X-Request-ID`.
      - Store the generated `X-Request-ID` in console / request header so Newman's JSON reporter logs it deterministically.
    - Collection **Test Script**:
      - Assert `pm.response.headers.get("X-Request-ID")` equals the exact sent `X-Request-ID` (across REST, SSE, `OPTIONS`, and `4xx` responses).
      - Provide reusable collection variable helper (`parseSseScript`) that parses `pm.response.text()` into `[{ event, id, data }]` objects cleanly.

---

## Milestone 3: Postman Collection Folders (`00` through `05`)

- [ ] **NM-005: Build Folder `00_Gateway_CORS_Health`**
  - `00.1 GET /health`: Assert `200`, `json.status === "ok"`.
  - `00.2 GET /health/ready`: Assert `200`, database and redis readiness fields healthy.
  - `00.3 OPTIONS /api/v1/auth/login (Allowed Origin)`: Send `Origin: {{origin_allowed}}`, `Access-Control-Request-Method: POST`, `Access-Control-Request-Headers: Content-Type, Authorization, X-Request-ID`. Assert `200`/`204`, `Access-Control-Allow-Origin === {{origin_allowed}}`, and `Access-Control-Expose-Headers` contains `X-Request-ID`, `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`, `Retry-After`, `Content-Disposition`.
  - `00.4 OPTIONS /api/v1/conversations (Disallowed Origin)`: Send `Origin: {{origin_disallowed}}`, `Access-Control-Request-Method: GET`. Assert `Access-Control-Allow-Origin` does not match `{{origin_disallowed}}`.

- [ ] **NM-006: Build Folder `01_Auth_Session_Security`**
  - `01.1 POST /api/v1/auth/register (User A)`: Pre-request generates unique `user_a_email` (`newman-a-{{run_id}}@example.com`) and password. Assert `201`, capture `user_a_token`, `user_a_id`, assert `token_type`, assert `X-RateLimit-*` headers present.
  - `01.2 POST /api/v1/auth/register (Duplicate Email -> 409)`: Re-send `user_a_email`. Assert `409`, `code === "CONFLICT"`, `detail`, `request_id`.
  - `01.3 POST /api/v1/auth/register (Invalid Payload -> 422)`: Short password `"123"`. Assert `422`, `code === "VALIDATION_ERROR"`, standard error envelope.
  - `01.4 POST /api/v1/auth/login (Wrong Password -> 401)`: Assert `401`, `code === "UNAUTHORIZED"`, error envelope.
  - `01.5 POST /api/v1/auth/login (Disabled User -> 403)`: Login as `{{disabled_email}}` (toggled `is_active = false` by pre-hook). Assert `403`, `code === "FORBIDDEN"`, error envelope.
  - `01.6 POST /api/v1/auth/login (User A Valid)`: Assert `200`, refresh `user_a_token`.
  - `01.7 GET /api/v1/auth/me (Authenticated)`: Assert `200`, `email === user_a_email`, `is_active === true`.
  - `01.8 GET /api/v1/auth/me (Unauthenticated -> 401)`: No `Authorization` header. Assert `401`, `code === "UNAUTHORIZED"`.
  - `01.9 POST /api/v1/auth/login (Token for Logout Test)`: Login User A, save `user_a_logout_token`.
  - `01.10 POST /api/v1/auth/logout (Revoke JWT)`: Send `user_a_logout_token`. Assert expected `204`/`200`.
  - `01.11 GET /api/v1/auth/me (Revoked JWT -> 401)`: Send `user_a_logout_token`. Assert `401`, `code === "UNAUTHORIZED"`.
  - `01.12 POST /api/v1/auth/login (Demo Account)`: Login `{{demo_email}}` / `{{demo_password}}`. Assert `200`, save `demo_token`.

- [ ] **NM-007: Build Folder `02_Settings_Models`**
  - `02.1 GET /api/v1/models`: Assert `200`, non-empty model list containing active configured model.
  - `02.2 GET /api/v1/settings (Initial Auto-Created)`: Assert `200`, verify default fields (`theme_mode`, `temperature`, `selected_model`, `stream_responses`, `system_prompt`).
  - `02.3 PATCH /api/v1/settings (Valid Update)`: Set `theme_mode: "dark"`, `temperature: 0.7`, `system_prompt: "Respond concisely."`, `stream_responses: false`. Assert `200` and returned updated values.
  - `02.4 GET /api/v1/settings (Verify Persistence)`: Assert updated values match `02.3`.
  - `02.5 PATCH /api/v1/settings (Negative: Out-of-Range Temp 2.5 -> 422)`: Assert `422`, `code === "VALIDATION_ERROR"`.
  - `02.6 PATCH /api/v1/settings (Negative: Boolean Temp true -> 422)`: Assert `422`, `code === "VALIDATION_ERROR"`.
  - `02.7 PATCH /api/v1/settings (Negative: Invalid Theme "purple" -> 422)`: Assert `422`, `code === "VALIDATION_ERROR"`.
  - `02.8 PATCH /api/v1/settings (Negative: Oversized System Prompt > 4000 -> 422)`: Pre-request builds 4005-char string; assert `422`, `code === "VALIDATION_ERROR"`.
  - `02.9 PATCH /api/v1/settings (Restore Stream Defaults)`: Set `stream_responses: true`, `temperature: 0.3`, assert `200`.

- [ ] **NM-008: Build Folder `03_Conversations_Search_Export_DemoSeed`**
  - `03.1 GET /api/v1/conversations (Demo Account)`: Using `demo_token`, assert `200`, locate title `"Platform Architecture & Rich Content Demo"`, store `demo_conv_id`.
  - `03.2 GET /api/v1/conversations/{{demo_conv_id}}/messages (Demo Rich Content)`: Assert `200`, verify `rich_blocks` across seeded assistant messages contain `chart`, `image` (SVG), and `choices`.
  - `03.3 POST /api/v1/conversations (Create Primary Conv)`: User A -> Assert `201`, store `conv_id_1`.
  - `03.4 POST /api/v1/conversations (Create Secondary Conv)`: User A -> Assert `201`, store `conv_id_2`.
  - `03.5 PATCH /api/v1/conversations/{{conv_id_1}} (Rename)`: Set title `"Alpha Newman Topic"`, assert `200`.
  - `03.6 GET /api/v1/conversations?q=Alpha (Search + Pagination Params)`: Test `q=Alpha&limit=10&offset=0`; assert `conv_id_1` returned and `conv_id_2` excluded.
  - `03.7 GET /api/v1/conversations/{{conv_id_1}}/export?format=md`: Assert `200`, `Content-Disposition` starts with `attachment`, ends safely in `.md`, contains no `..`, body contains `"Alpha Newman Topic"`.
  - `03.8 GET /api/v1/conversations/{{conv_id_1}}/export?format=json`: Assert `200`, `Content-Disposition` contains `.json`, body parses as valid JSON with conversation metadata & messages array.
  - `03.9 DELETE /api/v1/conversations/{{conv_id_2}}`: Assert expected `204`/`200`.
  - `03.10 GET /api/v1/conversations/{{conv_id_2}}/messages (Post-Delete -> 404)`: Assert `404`, `code === "NOT_FOUND"`.

- [ ] **NM-009: Build Folder `04_Chat_SSE_Sync_Tools_Edit_Regen_Feedback`**
  - `04.1 POST /api/v1/conversations/{{conv_id_1}}/messages (Sync Turn)`: Prompt `"Hello from Newman sync path"`. Assert `200`, `user_message` (`sequence === 1`), `assistant_message` (`sequence === 2`, non-empty `content`, `token_usage`), `X-RateLimit-*` headers; store `sync_user_msg_id`, `sync_assistant_msg_id`.
  - `04.2 POST /api/v1/conversations/{{conv_id_1}}/messages/stream (SSE Text)`: Prompt `"Explain clean architecture briefly"`. Assert `200`, `Content-Type` includes `text/event-stream`, `X-Accel-Buffering === "no"`, `Cache-Control` contains `no-cache`, parse SSE: assert `meta` first, `>= 1` `token`, `done` last; capture `sse_user_msg_id`, `sse_assistant_msg_id` from `meta`/`done`.
  - `04.3 POST /api/v1/conversations/{{conv_id_1}}/messages/stream (SSE Chart Tool)`: Prompt `"Show a chart of monthly latency"`. In `mock` mode assert `tool_call`, `tool_result`, `rich_block` (`kind === "chart"`), `done`.
  - `04.4 POST /api/v1/conversations/{{conv_id_1}}/messages/stream (SSE Fenced Chart Fallback)`: Prompt `"Render a fenced chart of throughput"`. In `mock` mode assert `rich_block` (`kind === "chart"`), `done`.
  - `04.5 POST /api/v1/conversations/{{conv_id_1}}/messages/stream (SSE SVG Diagram Tool)`: Prompt `"Draw a system diagram in svg"`. In `mock` mode assert `tool_call`, `tool_result`, `rich_block` (`kind === "image"`, contains `<svg`), `done`.
  - `04.6 POST /api/v1/conversations/{{conv_id_1}}/messages/stream (SSE Choices Tool)`: Prompt `"Suggest follow-up options with choices"`. In `mock` mode assert `tool_call`, `tool_result`, `choices` event with non-empty options, `done`.
  - `04.7 POST /api/v1/conversations/{{conv_id_1}}/messages (Sync Chart Parity)`: Prompt `"Show a chart summary"`. Assert `200`, in `mock` mode assert `assistant_message.rich_blocks` includes `chart`.
  - `04.8 PATCH /api/v1/conversations/{{conv_id_1}}/messages/{{sse_assistant_msg_id}}/feedback`:
    - Send `{"feedback": "up"}` -> `200`, `feedback === "up"`.
    - Follow-up request `{"feedback": "down"}` -> `200`, `feedback === "down"`.
    - Follow-up request `{"feedback": null}` -> `200`, `feedback === null`.
    - Follow-up negative request `{"feedback": "invalid"}` -> `422`, `code === "VALIDATION_ERROR"`.
  - `04.9 POST /api/v1/conversations/{{conv_id_1}}/messages/{{sync_assistant_msg_id}}/regenerate (Sync)`: Assert `200`, returns updated assistant response. *(Note: execute before `04.11` truncates later messages, or verify exact truncation rules in `messages.py` first!)*
  - `04.10 POST /api/v1/conversations/{{conv_id_1}}/messages/{{sse_assistant_msg_id}}/regenerate/stream (SSE)`: Assert `200`, valid SSE `meta` -> `token` -> `done`.
  - `04.11 PUT /api/v1/conversations/{{conv_id_1}}/messages/{{sync_user_msg_id}} (Edit & Branch)`: Update content to `"Edited prompt from Newman"`. Assert `200`; then `04.12 GET /api/v1/conversations/{{conv_id_1}}/messages` asserts messages are strictly ordered with monotonic `sequence` and post-edit branch length matches backend contract.

- [ ] **NM-010: Build Folder `05_Security_Isolation_And_RateLimits`**
  - `05.1 POST /api/v1/auth/register (User B)`: Unique `newman-b-{{run_id}}@example.com`, store `user_b_token`.
  - `05.2`–`05.8` **Cross-User Isolation Suite (User B accessing User A's `{{conv_id_1}}`):**
    - `GET /api/v1/conversations/{{conv_id_1}}` -> `404` (`NOT_FOUND`)
    - `PATCH /api/v1/conversations/{{conv_id_1}}` -> `404` (`NOT_FOUND`)
    - `DELETE /api/v1/conversations/{{conv_id_1}}` -> `404` (`NOT_FOUND`)
    - `GET /api/v1/conversations/{{conv_id_1}}/messages` -> `404` (`NOT_FOUND`)
    - `GET /api/v1/conversations/{{conv_id_1}}/export?format=md` -> `404` (`NOT_FOUND`)
    - `POST /api/v1/conversations/{{conv_id_1}}/messages` -> `404` (`NOT_FOUND`)
    - `POST /api/v1/conversations/{{conv_id_1}}/messages/stream` -> `404` (`NOT_FOUND`)
  - `05.9` **Rate-Limit `429` Quota Exhaustion Check**:
    - Respect `app/core/rate_limiter.py` key strategy found in `NM-002`:
      - If keyed by IP/header: isolate via dedicated `X-Forwarded-For` header or run loop at end of suite using `postman.setNextRequest(...)` until `20`+ requests trigger `429` (`code: "RATE_LIMIT_EXCEEDED"`, `Retry-After > 0`, `X-RateLimit-Remaining: 0`), and flush Redis rate-limit keys in post-hook (`docker exec chatgpt_clone_redis redis-cli ...`) if needed so immediate re-runs aren't blocked.

---

## Milestone 4: Out-of-Band DB, TCP Abort & Log Verifier + Runner Script

- [ ] **NM-011: Create `scripts/verify-newman-db-logs.py`**
  - Implement CLI flags: `--phase pre`, `--phase abort-check`, `--phase post --report newman/reports/run-report.json --since-ts <ISO8601>`.
  - **`--phase pre`**:
    - Ensure `newman-disabled@example.com` exists (via `/api/v1/auth/register` if absent) and update `users SET is_active = false WHERE email = 'newman-disabled@example.com'` via `docker exec -i chatgpt_clone_postgres psql -U postgres -d chatgpt_clone`.
  - **`--phase abort-check`**:
    - Using User A's token + `conv_id_1` (or a dedicated test conversation), open a streaming HTTP request to `POST /api/v1/conversations/{conv_id}/messages/stream` with prompt `"Generate a slow abort test response"` and custom `X-Request-ID: newman-tcp-abort-<run_id>`.
    - Read until `meta` and first `token` chunk arrive, intentionally close the socket (`response.close()`), wait `0.5s`, then assert:
      1. `GET /api/v1/conversations/{conv_id}/messages` contains the persisted assistant message with `is_stopped: true`.
      2. PostgreSQL `messages` table has `is_stopped = true` for that message.
  - **`--phase post`**:
    - Parse `newman/reports/run-report.json` to extract all executed `X-Request-ID` headers, HTTP methods/paths/statuses, `user_a_email`, `conv_id_1`, `conv_id_2`, `sse_assistant_msg_id`.
    - Run **PostgreSQL checks** via `psql`:
      - `users.hashed_password LIKE '$argon2id$%'` for `user_a_email`.
      - `user_settings` row matches User A's final `PATCH` state.
      - `messages` for `conv_id_1` have strictly increasing `sequence` (`1..N`) with no duplicates/gaps.
      - `messages.rich_blocks` JSONB contains `chart` & `image` blocks and `token_usage` JSONB is non-null for assistant messages.
      - `messages` rows for deleted `conv_id_2` count `= 0` (`ON DELETE CASCADE` verified).
    - Run **Docker Log Correlation checks** via `docker logs --since <start_ts> chatgpt_clone_backend`:
      - Parse JSON log lines cleanly.
      - Assert **every** `X-Request-ID` from the Newman report + `abort-check` appears in backend JSON logs with matching status code.
      - Assert presence of structured domain log markers (JWT revocation warning, rate-limit `429` warning, export completion log, assistant persistence log).
      - Fail if any Newman `X-Request-ID` triggered `level == "ERROR"` / unhandled `500` / traceback.
    - Clean up test-run Redis rate-limit keys (for isolated IP/test user only) if `--cleanup-ratelimit` is set, and write human-readable + JSON summary to `newman/reports/verification-summary.md`.

- [ ] **NM-012: Create `scripts/run-newman-suite.sh`**
  - Executable Bash script (`set -euo pipefail`) accepting optional `--env mock|ollama` (default `mock`).
  - Steps automated in order:
    1. Record UTC timestamp `RUN_START_TS` before starting requests.
    2. Check `/health/ready` == `200`; fail fast with actionable message if Docker backend is down (suggesting `./scripts/deploy-backend.sh --mock`).
    3. Run `python3 scripts/verify-newman-db-logs.py --phase pre`.
    4. Run `newman run newman/ChatGPT-Clone-FE-Critical.postman_collection.json -e newman/environments/local-docker-<mode>.postman_environment.json --reporters cli,json,junit --reporter-json-export newman/reports/run-report.json --reporter-junit-export newman/reports/junit-report.xml --export-environment newman/reports/exported-env.json`.
    5. Run `python3 scripts/verify-newman-db-logs.py --phase abort-check --env newman/reports/exported-env.json`.
    6. Run `python3 scripts/verify-newman-db-logs.py --phase post --report newman/reports/run-report.json --env newman/reports/exported-env.json --since-ts "$RUN_START_TS"`.
    7. Print combined pass/fail scorecard across Newman HTTP assertions, PostgreSQL checks, mid-stream TCP abort check, and Docker log correlation.

- [ ] **NM-013: Create `newman/README.md`**
  - Document exact prerequisites (`node`, `newman`, running Docker backend), how to import collection + environments into Postman GUI, how to run headless via `./scripts/run-newman-suite.sh`, and how to interpret reports in `newman/reports/`.

---

## Milestone 5: End-to-End Dry Run & Verification Gate (Execution Agent Final Step)

- [ ] **NM-014: Syntax, Lint & Live Execution Proof**
  - Validate JSON collection & environments (`jq empty ...` or `python3 -m json.tool`).
  - Validate `bash -n scripts/run-newman-suite.sh` and Python syntax/lint on `scripts/verify-newman-db-logs.py`.
  - Execute `./scripts/run-newman-suite.sh` against live `http://localhost:8000` (`--mock` mode).
  - Verify **zero failed assertions** in Newman CLI/JSON output, **all SQL checks green**, **mid-stream TCP abort `is_stopped=true` green**, and **100% `X-Request-ID` log correlation green** in `newman/reports/verification-summary.md`.
  - Do **not** modify backend application code unless an authentic API/DB/logging bug is uncovered—and if one is uncovered, report exact `X-Request-ID`, HTTP trace, SQL output, and log snippet clearly.
