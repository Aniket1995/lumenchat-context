# ChatGPT Clone — FE-Critical Postman & Newman Verification Suite

Live-server HTTP, SSE, CORS, auth/JWT revocation, rich-content, isolation, and rate-limit verification suite targeting the Dockerized FastAPI backend at `http://localhost:8000`.

---

## 1. Directory Layout

```text
newman/
├── README.md
├── package.json                                   # Local Newman v6.2.3 dependency
├── ChatGPT-Clone-FE-Critical.postman_collection.json
├── environments/
│   ├── local-docker-mock.postman_environment.json   # Deterministic MockLLMProvider (default)
│   └── local-docker-ollama.postman_environment.json # Live Ollama (gemma4:e2b) verification
└── reports/                                       # Generated per run (cli/json/junit/exported-env)
```

---

## 2. Prerequisites

1. **Docker Backend Stack Running:**
   - Start PostgreSQL, Redis, and FastAPI backend in mock mode (recommended for deterministic CI/QA):
     ```bash
     ./scripts/deploy-backend.sh --mock
     ```
   - Or in live Ollama mode (with host Ollama running `gemma4:e2b` bound to `0.0.0.0:11434`):
     ```bash
     ./scripts/deploy-backend.sh --ollama
     ```
   - Verify readiness:
     ```bash
     curl -fsS http://localhost:8000/health/ready
     ```
2. **Node.js & Newman:**
   - `newman` (`^6.2.3`) is pre-installed locally at `newman/node_modules/.bin/newman`.
   - If `node_modules/` is missing on a fresh checkout:
     ```bash
     cd newman && npm ci
     ```

---

## 3. Running Headless (Recommended)

Use the end-to-end orchestrator script from the project root (`ChatGPT-App-Cluster-Context-Engineering/`):

```bash
# Deterministic Mock LLM mode (default)
./scripts/run-newman-suite.sh --env mock

# Live Ollama mode
./scripts/run-newman-suite.sh --env ollama
```

This script handles:
1. Checking `/health/ready`.
2. Running `scripts/verify-newman-db-logs.py --phase pre` to prepare the disabled account (`newman-disabled@example.com` with `is_active = false`) for the `403 FORBIDDEN` login test.
3. Executing `newman run` with CLI, JSON, and JUnit reporters plus `--export-environment newman/reports/exported-env.json`.
4. Running `scripts/verify-newman-db-logs.py --phase abort-check` to test genuine mid-stream TCP disconnect (`is_stopped = true`).
5. Running `scripts/verify-newman-db-logs.py --phase post` to audit PostgreSQL persistence and correlate every `X-Request-ID` in `docker logs chatgpt_clone_backend`.

### Running Newman Directly (Without Companion DB/Abort Hooks)

If `newman-disabled@example.com` is already prepared via `--phase pre`, you can invoke Newman directly:

```bash
./newman/node_modules/.bin/newman run \
  newman/ChatGPT-Clone-FE-Critical.postman_collection.json \
  -e newman/environments/local-docker-mock.postman_environment.json \
  --reporters cli,json,junit \
  --reporter-json-export newman/reports/run-report.json \
  --reporter-junit-export newman/reports/junit-report.xml \
  --export-environment newman/reports/exported-env.json
```

---

## 4. Importing into Postman GUI

1. Open Postman Desktop / Web Agent.
2. Click **Import** and select:
   - `newman/ChatGPT-Clone-FE-Critical.postman_collection.json`
   - `newman/environments/local-docker-mock.postman_environment.json` (and/or `local-docker-ollama.postman_environment.json`)
3. Select the imported environment in the top-right environment picker.
4. Before running `01.5 POST /api/v1/auth/login (Disabled User -> 403)`, ensure `python3 scripts/verify-newman-db-logs.py --phase pre` has been run once so `newman-disabled@example.com` has `is_active = false`.
5. Run folders in strict order (`00` through `05`) using Postman Collection Runner so dynamic variables (`run_id`, tokens, conversation IDs, and message IDs) flow cleanly and `05.9` rate-limit exhaustion runs last.

---

## 5. Collection Structure (`00` through `05`)

- **`00_Gateway_CORS_Health`**:
  - `GET /health/live`, `GET /health/ready`, CORS exposed headers check (`Origin: http://localhost:5173`), allowed `OPTIONS` preflight (`200`), and disallowed `OPTIONS` preflight (`400`).
- **`01_Auth_Session_Security`**:
  - Register User A (`201`, `X-RateLimit-*` headers), duplicate email (`409 CONFLICT`), invalid payload (`422 VALIDATION_ERROR`), wrong password (`401 UNAUTHORIZED`), disabled user (`403 FORBIDDEN`), valid login (`200`), `/auth/me` (`200` & unauthenticated `401`), JWT logout (`200`) + Redis blacklist verification (`401`), and seeded demo login (`200`).
  - Uses per-run synthetic `X-Forwarded-For` (`{{xff_auth_01}}`) so repeated runs do not collide with the `20/60s` auth rate limit.
- **`02_Settings_Models`**:
  - `GET /api/v1/models`, auto-created `GET /api/v1/settings` (`default_model`, `theme_mode`, `temperature`, `stream_responses`, `enable_thinking`), `PATCH /api/v1/settings` persistence round-trip, negative validation (`temperature: 2.5`, `temperature: true`, `theme_mode: "purple"`, `system_prompt` > 4000 chars -> `422`), and restoring `stream_responses: true`, `temperature: 0.3`.
- **`03_Conversations_Search_Export_And_DemoSeed`**:
  - Seeded `"Platform Architecture & Rich Content Demo"` verification (`chart`, inline SVG `image`, `choices`, `token_usage`), creating `conv_id_1` and `conv_id_2`, renaming `conv_id_1`, search/pagination/UTC date-range filtering, `.md` and `.json` exports (`Content-Disposition` traversal safety), and `DELETE` `conv_id_2` (`204`) + post-delete `404`.
- **`04_Chat_SSE_Sync_Tools_Edit_Regen_Feedback`**:
  - Populates `conv_id_1` with 7 turns (14 messages) kept intact for post-run DB audit: sync text, SSE text (`meta` -> `token` -> `choices` -> `done`), SSE `render_chart` tool, SSE fenced chart fallback, SSE `render_diagram` inline SVG, SSE `present_choices` tool, and sync chart parity.
  - Feedback cycle (`up`, `down`, `null`, invalid `422`, final `up` persisted on `{{sse_assistant_msg_id}}`).
  - Isolated `conv_id_branch` for sync regenerate, SSE regenerate, Edit & Branch (`POST .../messages` with `edit_message_id`), branch truncation verification (`total === 2`), and negative `422`/`404` edit cases.
- **`05_Security_Isolation_And_RateLimits`**:
  - Registers User B (`201`) and verifies cross-user `404 NOT_FOUND` across all conversation, message, export, sync chat, and SSE chat endpoints on `conv_id_1`.
  - Runs an isolated `pm.execution.setNextRequest` loop against `POST /api/v1/auth/login` using `X-Forwarded-For: {{xff_rate_limit_05}}` until request `21` triggers `429 RATE_LIMIT_EXCEEDED` with `X-RateLimit-Remaining: 0` and `Retry-After > 0`.

---

## 6. Exported Environment Variables (For DB & Log Audit)

When run with `--export-environment newman/reports/exported-env.json`, the collection exports:

| Variable | Description |
| :--- | :--- |
| `run_id` | Unique per-run identifier embedded in `X-Request-ID` headers (`newman-<run_id>-...`) |
| `user_a_email`, `user_a_id`, `user_a_token` | Primary test user credentials, UUID, and active Bearer JWT |
| `user_b_email`, `user_b_id`, `user_b_token` | Secondary isolation test user |
| `demo_conv_id` | Seeded `"Platform Architecture & Rich Content Demo"` conversation UUID |
| `conv_id_1` | Intact 14-message conversation containing `chart`, `image`, `choices`, `token_usage`, and `feedback="up"` |
| `conv_id_2` | Deleted conversation UUID (`0` rows expected in DB via `ON DELETE CASCADE`) |
| `conv_id_branch` | Post-edit/regenerate branched conversation UUID (`2` messages remaining) |
| `sse_assistant_msg_id` | Assistant message ID in `conv_id_1` with persisted `feedback = "up"` |
| `edited_user_msg_id`, `edited_assistant_msg_id` | Final 2 message IDs in `conv_id_branch` |

---

## 7. Interpreting Reports (`newman/reports/`)

- `run-report.json`: Full Newman execution trace including every injected `X-Request-ID`, response status, headers, and assertion outcome.
- `junit-report.xml`: JUnit XML test report for CI integration.
- `exported-env.json`: Post-run environment snapshot consumed by `scripts/verify-newman-db-logs.py`.
- `verification-summary.md`: Combined scorecard across Newman HTTP/SSE assertions, PostgreSQL checks, mid-stream TCP abort persistence (`is_stopped=true`), and Docker backend structured log correlation.
