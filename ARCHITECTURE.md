# LumenChat — Architecture & Engineering Decisions

This document describes the system architecture, state boundaries, real-time streaming & tool protocols, hardware/latency trade-offs, security controls, known limitations, and Phase 2 expansion roadmap for **LumenChat**.

---

## 1. Backend Architecture (Strict 4-Layer Separation)

`backend/app/` enforces a strict dependency flow (`api` -> `services` -> `repositories` -> `models`), supported by dedicated `llm/` and `events/` modules:

| Layer | Directory | Responsibilities & Invariants |
| :--- | :--- | :--- |
| **HTTP / Transport** | `app/api/v1/endpoints/`, `app/api/health.py`, `app/main.py` | Thin FastAPI routers, Pydantic v2 validation, dependency injection, SSE `StreamingResponse` headers (`X-Accel-Buffering: no`, `Cache-Control: no-cache`), and global exception normalization (`{detail, code, request_id}`). **Zero SQLAlchemy queries.** |
| **Orchestration / Domain** | `app/services/` | Business logic, chat turn orchestration (`ChatStreamService`, `chat_turn_runner.py`, `chat_helpers.py`), cache-aside coordination, export formatting (`.md`/`.json`), and explicit `maybe_commit` transaction boundaries **before** cache invalidation. **No FastAPI `Request`/`Response` objects** (disconnect detection passes an async `DisconnectCheck` callback). |
| **Data Access** | `app/repositories/` | Async SQLAlchemy 2.0 repositories (`UserRepository`, `SettingsRepository`, `ConversationRepository`, `MessageRepository`). Every user-owned read/write scopes queries by `user_id`. |
| **Persistence & Schemas** | `app/models/`, `app/schemas/`, `alembic/` | ORM models (`User`, `UserSettings`, `Conversation`, `Message`) separated from Pydantic v2 I/O schemas (`app/schemas/`). `Message.sequence` (`BIGINT Identity`) + `(conversation_id, sequence ASC)` index guarantee deterministic chronological ordering without timestamp ties. |
| **LLM & Tooling** | `app/llm/`, `app/llm/tools/` | `BaseLLMProvider` abstraction with `OllamaProvider` (`httpx` NDJSON `/api/chat` & `/api/tags`) and `MockLLMProvider`, canonical tools (`render_chart`, `render_diagram`, `present_choices`), and `tool_parser.py`. |
| **Caching & Rate Limits** | `app/events/cache.py`, `app/core/rate_limiter.py`, `app/core/logging.py` | `CacheService` (Redis primary + bounded in-memory `TTLCache` fallback), JWT `jti` revocation blocklist, sliding-window Redis sorted-set rate limiter (`deque` fallback), and pure-ASGI `RequestIDMiddleware` wrapped inside `CORSMiddleware`. |

### Key Backend Invariants

- **Explicit Service-Boundary Commits (`maybe_commit`):** Write services commit the SQLAlchemy unit of work *before* invalidating Redis cache keys or returning responses, preventing read-after-write race conditions when the frontend immediately follows a write with a `GET`.
- **ASGI Middleware Ordering:** `RequestIDMiddleware` runs inside `CORSMiddleware` as a pure-ASGI middleware (rather than `BaseHTTPMiddleware`) so SSE streaming generators are never buffered and client TCP disconnects propagate cleanly to `request.is_disconnected()` -> `is_stopped = true`.

---

## 2. Frontend Architecture & State Boundaries

`frontend/src/` separates **server cache**, **ephemeral UI/stream state**, and **transport/theme concerns**:

### Server State vs. Client State (`TanStack Query v5` vs. `Zustand`)

- **TanStack Query v5 (`src/api/queryClient.ts`):** Owns persisted server state (`["me"]`, `["settings"]`, `["models"]`, `["conversations", filters]`, `["messages", conversationId]`). Mutations (`PATCH /settings`, `PATCH /conversations/{id}`, `PATCH .../feedback`, `done` SSE completion) invalidate or update the corresponding query keys.
- **Zustand Stores (`src/stores/`):**
  - `authStore.ts`: Persists Bearer JWT in `localStorage` (`auth_token`) with `setToken` / `clearToken` actions.
  - `chatStreamStore.ts`: Manages active SSE buffers (`streamContent`, `streamThinking`, `thinkingStartedAt`, `toolSteps`, `richBlocks`, `choices`, `lastUsage`), `isPendingSync`, `AbortController`, `editTarget`, `failedAction`, and in-session `reasoningMetaByMessageId`.
  - `uiStore.ts`: Manages `authThemeMode` (defaults `"dark"` on `/login` and `/register`), desktop/mobile sidebar drawer flags, `settingsOpen`, `snackbar`, and `rateLimitNotice`.

### Unified `fetch` Client & Route-Change Stream Isolation

- **Single HTTP/SSE Entry (`src/api/client.ts`):** `apiRequest<T>`, `apiDownloadBlob`, and `apiStreamFetch` inject `Authorization: Bearer <token>`, parse `{ detail, code, request_id }` into `ApiClientError`, exempt `/api/v1/auth/login` and `/api/v1/auth/register` from `401` redirects (preserving inline credential error alerts), extract `429` cooldowns (`Retry-After` or `X-RateLimit-Reset` epoch delta), and execute ordered logout (`POST /api/v1/auth/logout` in `try/finally` before `clearToken()` + `queryClient.clear()`).
- **Route-Change Isolation (`chatStreamStore.ts`):** Switching to a different thread aborts an active stream (`abortController.abort()`) **only when** `isStreaming && activeConversationId !== null && activeConversationId !== nextConversationId`. Newly created chats set `activeConversationId` before navigating from `/chat` -> `/chat/:id` so brand-new streams are never cancelled by their own redirect.

---

## 3. Real-Time SSE Protocol, Nginx Proxy & Bounded Tool Loop

### Typed 9-Event SSE Protocol vs. Sync Fallback

When `user_settings.stream_responses` is `true`, chat turns stream via `POST .../messages/stream` (and `.../regenerate/stream`) using `fetch` + `ReadableStream` (`src/api/sse.ts`) with a `TextDecoder({ stream: true })` line buffer handling split UTF-8 frames:

1. `meta` — `{ conversation_id, conversation_title, user_message_id, assistant_message_id, model }`
2. `thinking` — `{ delta }` (rendered separately in Zone 1 `ThinkingAccordion`)
3. `tool_call` — `{ id, name, arguments }` (adds running tool pill in `ThinkingAccordion`)
4. `tool_result` — `{ id, name, result, latency_ms }` (marks tool pill complete with latency)
5. `rich_block` — `{ type: "chart" | "image", payload }`
6. `token` — `{ delta }` (Markdown answer stream in Zone 2)
7. `choices` — `{ items }` (Zone 3 interactive `ChoiceChips`)
8. `done` — `{ message_id, is_stopped, usage }` (`ttft_ms`, `tokens_per_sec`, `cache_status`)
9. `error` — `{ code, message }` (surfaces dismissible Retry alert)

When `stream_responses` is `false`, `useChatActions` routes to synchronous JSON endpoints (`POST .../messages`, `POST .../regenerate`) and displays an assistant loading skeleton until `ChatTurnResponse` arrives.

### Nginx Unbuffered SSE Proxy (`frontend/nginx.conf`)

In Docker Compose, Nginx 1.27 Alpine serves compiled static assets (`expires 1y` for `/assets/`, `try_files $uri $uri/ /index.html;` for SPA routes) and proxies `/api/` and `/health/` to `http://backend:8000` (omitting trailing slashes to preserve full paths) with:
- `proxy_http_version 1.1` + `Connection ""`
- `proxy_buffering off`, `proxy_cache off`, `gzip off`, `chunked_transfer_encoding on` (ensuring SSE tokens flush immediately)
- `proxy_read_timeout 300s` (accommodating multi-step reasoning + local LLM generation)
- `X-Forwarded-For`, `X-Real-IP`, `Host`, and `X-Forwarded-Proto` (with Uvicorn `--proxy-headers --forwarded-allow-ips='*'`)

### Bounded Tool Loop & Self-Healing Parser (`app/llm/tool_parser.py`)

- `MAX_TOOL_ITERATIONS = 3` caps tool-call round-trips per turn to prevent runaway loops on smaller local models.
- `tool_parser.py` repairs stringified, markdown-fenced, trailing-comma, or single-quoted JSON tool arguments, extracts fenced ```` ```chart ```` blocks emitted inline in Markdown into canonical `ChartBlock` payloads on turn finalization, strips unsafe Markdown image schemes, and synthesizes a deterministic 3-chip `ChoicesBlock` fallback when `present_choices` is omitted.
- On the frontend, `ChartBlock.tsx` includes `normalizeChartPayload` to recover minor row-key nesting drift (`{ x_key, data }`) from `gemma4:e2b`, falling back to a formatted JSON `CodeBlock` if a payload remains invalid.

---

## 4. Hardware & Latency Design Trade-Offs (RTX 2060 6 GB VRAM)

| Decision | Configuration | Rationale |
| :--- | :--- | :--- |
| **Target Model** | `OLLAMA_DEFAULT_MODEL=gemma4:e2b` | Fits comfortably inside 6 GB VRAM alongside CUDA overhead while supporting tool calls and reasoning. |
| **Context Budget** | `OLLAMA_NUM_CTX=4096`, `MAX_HISTORY_MESSAGES=16` | Prevents VRAM spill to host RAM and bounds KV-cache growth; `build_llm_history` preserves any leading system prompt and slices the latest 16 messages. |
| **Thinking Default + Quick Toggle** | `OLLAMA_ENABLE_THINKING_DEFAULT=false` + Composer `Thinking` pill | Keeps default TTFT snappy on local hardware while allowing one-click per-user reasoning activation (`PATCH /api/v1/settings`). |
| **0ms Auto-Title** | `derive_conversation_title` | Derives initial conversation titles deterministically from the first prompt without spawning a second LLM completion call. |
| **Sticky Streaming Auto-Scroll** | `MessageList.tsx` (`SCROLL_BOTTOM_THRESHOLD_PX=80`) | Uses thresholded instant scrolling instead of smooth per-token scrolling so streaming charts/code stay steady and users can scroll upward mid-stream. |

---

## 5. Security Decisions

- **Passwords & Tokens:** Argon2id (`pwdlib[argon2]`) password hashing; HS256 JWTs (`PyJWT`) carrying unique `jti` claims checked against a Redis revocation blocklist (with in-memory fallback) on every authenticated request; non-`development`/`test` startup guard rejecting default or `< 32`-char `JWT_SECRET_KEY` values.
- **Tenant / Ownership Isolation:** Every conversation, message, feedback, and export operation filters by `user_id` and returns `404 NOT_FOUND` on cross-user access (`v1:conv:{user_id}:{conv_id}:msgs` cache keys are also user-scoped and checked after ownership validation).
- **Rate Limiting:** Atomic Redis sorted-set sliding windows (`20/60s` on `/auth/*`, `30/60s` on chat endpoints) returning `X-RateLimit-*` headers and `429 RATE_LIMIT_EXCEEDED` + `Retry-After` while failing open to a bounded in-memory `deque` tracker on Redis outage.
- **XSS / Injection Defense:**
  - `MarkdownRenderer.tsx` runs `remark-gfm` + `rehype-highlight` + `rehype-sanitize`, restricting `img[src]` to `https://`, `/assets/...`, and raster `data:image/(png|jpeg|webp);base64,...` while blocking raw inline `<svg>`, `javascript:`, and `data:image/svg+xml`.
  - `ImageBlock.tsx` sanitizes `render_diagram` SVGs with `DOMPurify` (`USE_PROFILES: { svg: true, svgFilters: false }`, forbidding `script`, `foreignObject`, and inline event attributes) alongside `html.escape` on the backend.
  - `ExportService` sanitizes `Content-Disposition` filenames against path traversal/header injection.

---

## 6. Assumptions & Known Limitations

- **Single-Tenant Workspace:** MVP accounts are isolated per `user_id`; there is no shared `tenant_id` organization workspace or role-based access control (`RBAC`) yet.
- **16-Message Sliding Context Window:** Conversations longer than `MAX_HISTORY_MESSAGES` (16) drop older middle turns from the LLM prompt (while keeping the system prompt and full PostgreSQL history intact) to fit `OLLAMA_NUM_CTX=4096`.
- **Linear Truncate-and-Replace History:** Inline **Edit & Resend** and **Regenerate** delete downstream `Message.sequence >= target.sequence` rows rather than storing multi-branch edit trees.
- **Transient Reasoning Duration & Tool Steps Across Reloads:** `MessageOut` persists `thinking` text, `rich_blocks`, and `token_usage`, not `thinking_duration_ms` or `tool_steps`. In-session streams display `"Thought for X.Xs · N actions"`, while reloaded or Sync messages display `"Thought process"` + `msg.thinking` + `msg.rich_blocks`.
- **Linux Docker -> Host Ollama Networking:** Because Docker bridge containers cannot reach host `127.0.0.1:11434`, Linux hosts must run Ollama with `OLLAMA_HOST=0.0.0.0:11434` so `host.docker.internal:11434` resolves cleanly.

---

## 7. Phase 2 Expansion Roadmap (Intentionally Deferred Post-MVP)

1. **Multi-Tenant Partitioning & RBAC (`tenant_id`):** Organization-scoped conversations, role-gated admin endpoints, and tenant-level rate-limit/model quotas.
2. **Context Engineering Presets & Domain Tools:** Reusable system-prompt templates, retrieval/RAG context connectors, and domain-specific tool packs (e.g., Supply Chain Copilot).
3. **Multimodal Vision Upload:** Persisted file/image attachments piped into Ollama multimodal `images` payloads.
4. **Redis Pub/Sub (`chat.events`) & Tool Trace Inspector:** Decoupled worker event bus supporting multi-tab stream synchronization and expandable raw tool-call traces.
5. **Multi-Branch Message Versioning (`parent_message_id`):** Non-destructive edit/regenerate version switcher (`< 1 / 2 >`) preserving alternative response branches.
