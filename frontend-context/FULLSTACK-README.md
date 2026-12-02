# LumenChat

Full-stack ChatGPT-style conversational AI workspace powered by **React 18 + TypeScript + Material UI v6** on the frontend and **FastAPI + async SQLAlchemy 2.0 + PostgreSQL 16 + Redis 7 + Ollama (`gemma4:e2b`)** on the backend.

Designed for responsive real-time SSE streaming (with non-streaming sync fallback), clean **3-zone Thinking vs. Response UX**, interactive **Recharts** visualizations, `DOMPurify`-sanitized inline **SVG diagrams**, clickable **follow-up choice chips**, and deterministic offline testability via `MockLLMProvider`.

---

## Key Features

- **Real-Time SSE Streaming & Sync Parity:** Typed 9-event `fetch` + `ReadableStream` SSE pipeline (`meta`, `thinking`, `token`, `tool_call`, `tool_result`, `rich_block`, `choices`, `done`, `error`), plus non-streaming JSON fallback (`stream_responses=false`), **Stop Generating** abort handling (`is_stopped=true`), and route-change stream isolation.
- **3-Zone Assistant UX:** Separates model reasoning and tool execution (`ThinkingAccordion`) above the formatted response body (`MarkdownRenderer` + `ChartBlock` + `ImageBlock` + `TelemetryCaption`) and interactive follow-up `ChoiceChips` (Click sends immediately; `Shift+Click` loads into the composer).
- **Rich Content & Self-Healing Tool Pipeline:** Bounded tool loop (`MAX_TOOL_ITERATIONS=3`) supporting `render_chart` (Recharts Bar/Line/Area/Pie + fenced ```` ```chart ```` extraction), `render_diagram` (`html.escape` + `DOMPurify` inline SVG), `present_choices`, GFM tables/task lists, and `rehype-highlight` code blocks with one-click Copy Code.
- **Conversation Lifecycle & Actions:** Chronological `Message.sequence` ordering supporting inline **Edit & Resend** (`edit_message_id` truncation), **Regenerate** (SSE & sync), thumbs **up/down** feedback, **Copy Message**, pinning, renaming, debounced keyword/date-range search, and `.md`/`.json` transcript export.
- **Auth, Caching & Production Hardening:** Argon2id password hashing (`pwdlib[argon2]`), HS256 PyJWT with Redis `jti` logout revocation, `404` ownership isolation, Redis sliding-window rate limiting (`X-RateLimit-*` + `429` + `Retry-After`) with automatic fail-open in-memory `TTLCache` fallback, structured JSON logs with `X-Request-ID`, and `/health/live` + `/health/ready` probes.
- **Responsive Charcoal Light/Dark UI:** Custom MUI v6 Light/Dark theme (`#0f1117` / `#171717` / `#212121` dark, `#ffffff` / `#f7f7f8` light) synced with `user_settings.theme_mode` and accessible via desktop persistent sidebar or mobile drawer.

---

## System Architecture

```mermaid
flowchart LR
    Browser["Browser (React 18 + MUI v6 + Zustand + TanStack Query)"]
    Nginx["Nginx 1.27 (:3000) / SPA + Unbuffered SSE Proxy"]
    API["FastAPI + Uvicorn (:8000) / 4-Layer Backend"]
    PG[("PostgreSQL 16 (:5433)")]
    Redis[("Redis 7 (:6379) + TTLCache Fallback")]
    Ollama["Ollama (:11434) gemma4:e2b (RTX 2060) / MockLLMProvider"]

    Browser -->|"HTTP / SSE (X-Forwarded-For)"| Nginx
    Nginx -->|"proxy_buffering off (/api/*, /health/*)"| API
    API -->|"asyncpg + Alembic"| PG
    API -->|"Cache-aside, JWT jti blocklist, Rate limits"| Redis
    API -->|"NDJSON /api/chat + /api/tags"| Ollama
```

> Deeper design trade-offs, security boundaries, known limitations, and the Phase 2 roadmap are documented in [ARCHITECTURE.md](./ARCHITECTURE.md).

### Architecture & Design Diagrams (`docs/diagrams/`)

Browse the full visual gallery of exported Draw.io SVGs and Mermaid sources in **[docs/diagrams/README.md](./docs/diagrams/README.md)**:

| Area | Diagram | Rendered SVG | Mermaid |
| :--- | :--- | :--- | :--- |
| **Backend** | Topology, Containers & 4-Layer Separation (`B1`) | [B1 SVG](./docs/diagrams/B1-backend-topology.mmd.drawio.svg) | [`.mmd`](./docs/diagrams/B1-backend-topology.mmd) |
| **Backend** | PostgreSQL 16 Schema & Indexes (`B2`) | [B2 SVG](./docs/diagrams/B2-database-schema-er.mmd.drawio.svg) | [`.mmd`](./docs/diagrams/B2-database-schema-er.mmd) |
| **Backend** | Auth, Rate Limiting & Fail-Open Cache (`B3`) | [B3 SVG](./docs/diagrams/B3-auth-and-cache-sequence.drawio.svg) | [`.mmd`](./docs/diagrams/B3-auth-and-cache-sequence.mmd) |
| **Backend** | Multimodal Attachments, Tools & SSE Loop (`B4`) | [B4 SVG](./docs/diagrams/B4-multimodal-streaming-sequence.mmd.drawio.svg) | [`.mmd`](./docs/diagrams/B4-multimodal-streaming-sequence.mmd) |
| **Backend** | Edit, Regenerate, Delete Cleanup & Export (`B5`) | [B5 SVG](./docs/diagrams/B5-edit-regenerate-cleanup-activity.drawio.svg) | [`.mmd`](./docs/diagrams/B5-edit-regenerate-cleanup-activity.mmd) |
| **Frontend** | UI Component Hierarchy (`F1`) | [F1 SVG](./docs/diagrams/F1-ui-component-hierarchy.mmd.drawio.svg) | [`.mmd`](./docs/diagrams/F1-ui-component-hierarchy.mmd) |
| **Frontend** | State Management & Data Flow (`F2`) | [F2 SVG](./docs/diagrams/F2-state-management-flow.drawio.svg) | [`.mmd`](./docs/diagrams/F2-state-management-flow.mmd) |
| **Frontend** | Upload, Streaming & Blob Previews (`F3`) | [F3 SVG](./docs/diagrams/F3-upload-streaming-blob-sequence.drawio.svg) | [`.mmd`](./docs/diagrams/F3-upload-streaming-blob-sequence.mmd) |
| **Frontend** | Error Recovery, Rollback & Abort (`F4`) | [F4 SVG](./docs/diagrams/F4-error-recovery-lifecycle.drawio.svg) | [`.mmd`](./docs/diagrams/F4-error-recovery-lifecycle.mmd) |

<details>
<summary>Preview Backend & Frontend Architecture Diagrams inline</summary>

#### Backend Topology (`B1`)
![Backend Topology](docs/diagrams/B1-backend-topology.mmd.drawio.svg)

#### Frontend Component Hierarchy (`F1`)
![Frontend Component Hierarchy](docs/diagrams/F1-ui-component-hierarchy.mmd.drawio.svg)

#### Frontend State Management (`F2`)
![Frontend State Management](docs/diagrams/F2-state-management-flow.drawio.svg)

</details>

---

## Prerequisites

- **Docker & Docker Compose v2** (`docker compose version`)
- **Ollama** running `gemma4:e2b` (benchmarked on **NVIDIA RTX 2060 6 GB VRAM**, `OLLAMA_NUM_CTX=4096`) — *optional if running with `LLM_PROVIDER=mock`*
- **Local Dev Tools (optional outside Docker):**
  - **Python 3.12** + [`uv`](https://docs.astral.sh/uv/)
  - **Node.js 22+** & `npm`

### Linux Docker Note for Host Ollama (`host.docker.internal`)

When running the backend inside Docker on Linux while Ollama runs on the host GPU, the backend container connects to `http://host.docker.internal:11434`. Ensure host Ollama is bound to all interfaces rather than loopback only:

```bash
# Pull target model once
ollama pull gemma4:e2b

# Expose host Ollama to Docker bridge network on Linux
OLLAMA_HOST=0.0.0.0:11434 ollama serve
```

If host Ollama runs as a `systemd` service, add `Environment="OLLAMA_HOST=0.0.0.0:11434"` via `sudo systemctl edit ollama` and restart the service.

---

## Quickstart

### Option 1: Full Docker Compose Stack (Recommended)

1. **Build and start PostgreSQL, Redis, FastAPI backend, and Nginx frontend:**

   ```bash
   docker compose --profile app up --build -d
   ```

   *(To run without a local GPU/Ollama daemon, set `LLM_PROVIDER=mock docker compose --profile app up --build -d`.)*

2. **Seed the demo account and rich sample conversation (idempotent):**

   ```bash
   docker compose exec backend python -m app.db.seed
   ```

3. **Open LumenChat:**
   - **Web App (Nginx):** `http://localhost:3000`
   - **Backend OpenAPI Docs:** `http://localhost:8000/docs`
   - **Readiness Probe:** `curl -fsS http://localhost:3000/health/ready`
   - **Demo Credentials:** `demo@example.com` / `DemoPass123!` (or click **"Fill Demo Account"** on `/login`)

### Option 2: Local Development Mode (Vite HMR + Uvicorn Reload)

1. **Start infrastructure services (Postgres on `:5433`, Redis on `:6379`):**

   ```bash
   docker compose up -d postgres redis
   ```

2. **Configure & run the backend (`:8000`):**

   ```bash
   cd backend
   cp .env.example .env
   uv sync --dev
   uv run alembic upgrade head
   uv run python -m app.db.seed
   uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
   ```

3. **Run the frontend dev server (`:5173`, proxies `/api` & `/health` to `:8000`):**

   ```bash
   cd frontend
   npm ci
   npm run dev
   ```

---

## Environment Variables (`backend/.env.example` & `docker-compose.yml`)

| Variable | Default | Purpose |
| :--- | :--- | :--- |
| `APP_ENV`, `APP_NAME`, `LOG_LEVEL` | `development`, `"ChatGPT Clone API"`, `INFO` | Runtime environment (`production`/`staging` enforce strong `JWT_SECRET_KEY`), title, JSON log level |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | `chatgpt_clone`, `postgres`, `postgres` | PostgreSQL 16 database credentials |
| `POSTGRES_HOST_PORT`, `DATABASE_URL` | `5433`, `postgresql+asyncpg://postgres:postgres@localhost:5433/chatgpt_clone` | Host port (`5433` avoids host `5432` collisions) and async SQLAlchemy DSN |
| `REDIS_HOST_PORT`, `REDIS_URL` | `6379`, `redis://localhost:6379/0` | Redis 7 endpoint (Docker internal: `redis://redis:6379/0`) |
| `CACHE_FALLBACK_MAXSIZE`, `CACHE_FALLBACK_TTL_SECONDS` | `2048`, `3600` | Bounded in-memory `TTLCache` settings when Redis is unavailable |
| `JWT_SECRET_KEY`, `JWT_ALGORITHM`, `ACCESS_TOKEN_EXPIRE_MINUTES` | `dev-only-...`, `HS256`, `60` | Bearer JWT signing secret (>= 32 chars outside `development`/`test`) and TTL |
| `CORS_ORIGINS` | `["http://localhost:5173","http://localhost:3000"]` | Allowed browser origins (JSON list or comma-separated) |
| `LLM_PROVIDER` | `ollama` | `"ollama"` for live GPU/CPU inference or `"mock"` for deterministic offline mode |
| `OLLAMA_BASE_URL`, `DOCKER_OLLAMA_BASE_URL` | `http://localhost:11434`, `http://host.docker.internal:11434` | Native vs. containerized backend URL to Ollama |
| `OLLAMA_DEFAULT_MODEL`, `OLLAMA_NUM_CTX`, `OLLAMA_TIMEOUT_SECONDS` | `gemma4:e2b`, `4096`, `120` | Default model, context window size, and request timeout |
| `OLLAMA_ENABLE_THINKING_DEFAULT`, `MAX_HISTORY_MESSAGES`, `MAX_TOOL_ITERATIONS` | `false`, `16`, `3` | Default reasoning mode, sliding history cap, and bounded tool-call loop |
| `RATE_LIMIT_ENABLED`, `RATE_LIMIT_AUTH_*`, `RATE_LIMIT_CHAT_*` | `true`, `20/60s`, `30/60s` | Sliding-window request quotas for `/auth/*` and chat endpoints |
| `BACKEND_HOST_PORT`, `FRONTEND_HOST_PORT` | `8000`, `3000` | Published Docker Compose host ports |

---

## REST & SSE API Summary

| Domain | Endpoints | Notes |
| :--- | :--- | :--- |
| **Health** | `GET /health/live`, `GET /health/ready` | Liveness `200`; readiness checks Postgres, Redis (`ok`/`fallback`), LLM (`ok`/`mock`/`unreachable`) |
| **Auth** | `POST /api/v1/auth/register`, `POST /api/v1/auth/login`, `POST /api/v1/auth/logout`, `GET /api/v1/auth/me` | Argon2id + HS256 JWT; `logout` revokes token `jti` in Redis |
| **Settings & Models** | `GET /api/v1/models`, `GET /api/v1/settings`, `PATCH /api/v1/settings` | Live Ollama `/api/tags` (or Mock) discovery; `theme_mode`, `default_model`, `system_prompt`, `temperature`, `stream_responses`, `enable_thinking` |
| **Conversations** | `GET /api/v1/conversations` (`q`, `from`, `to`, `limit`, `offset`), `POST /api/v1/conversations`, `GET/PATCH/DELETE /api/v1/conversations/{id}`, `GET /api/v1/conversations/{id}/export?format=md\|json` | Scoped strictly by `user_id` (`404` on cross-user access); safe `Content-Disposition` downloads |
| **Messages & Chat** | `GET /api/v1/conversations/{id}/messages`, `PATCH .../messages/{msg_id}/feedback`, `POST .../messages`, `POST .../messages/stream`, `POST .../messages/{msg_id}/regenerate`, `POST .../messages/{msg_id}/regenerate/stream` | `sequence`-ordered pagination; `edit_message_id` truncate-and-resend; 9-event SSE stream with `X-Accel-Buffering: no` |

---

## Testing & Verification

### Backend Lint, Unit & Integration Suite (>= 85% Coverage Gate)

```bash
cd backend
uv run ruff check app tests
uv run pytest -m "not live_ollama" --ignore=tests/integration/test_deployed_docker_api.py --cov=app --cov-report=term-missing --cov-fail-under=85
```

### Frontend Typecheck, Vitest & Production Build

```bash
cd frontend
npx tsc --noEmit
npx vitest run
npm run build
```

### Optional Live Docker & Newman API E2E Suite

```bash
# Runs Newman collection + PostgreSQL/request-id log audit against live Docker backend (:8000)
./scripts/run-newman-suite.sh --env mock

# Or run live Docker pytest integration spec
cd backend && uv run pytest tests/integration/test_deployed_docker_api.py -v
```

---

## Demo Video

* **Full-Stack Feature Walkthrough (Google Drive):** [Watch Demo Recording](https://drive.google.com/file/d/1WogAp7oa1xggCR3m440CNTRuqplLGWRz/view?usp=sharing) *(screen recording without audio)*

---

## Screenshots (`docs/screenshots/`)

| Login (Dark Default + Demo Fill) | Empty Chat & Starter Prompts |
| :---: | :---: |
| ![LumenChat Desktop Login](docs/screenshots/desktop-login.png) | ![LumenChat Empty Chat](docs/screenshots/desktop-empty-chat.png) |

| Rich Demo: GFM Table, Code & Recharts | Rich Demo: SVG Diagram & Choice Chips |
| :---: | :---: |
| ![LumenChat Rich Demo Top](docs/screenshots/desktop-rich-demo-top.png) | ![LumenChat Rich Demo Bottom](docs/screenshots/desktop-rich-demo-bottom.png) |

| Live Streamed Thinking vs. Response & Telemetry | Mobile Rich Demo & Navigation Drawer |
| :---: | :---: |
| ![LumenChat Thinking Streamed](docs/screenshots/desktop-thinking-streamed.png) | ![LumenChat Mobile Rich Demo](docs/screenshots/mobile-rich-demo.png) ![LumenChat Mobile Drawer](docs/screenshots/mobile-drawer.png) |
