# Frontend Phase Plan & Architecture Blueprint (`LumanChat`)

**Created:** 2026-12-02  
**Updated:** 2026-12-02  
**Target Directory:** `frontend/` (React 18 + TypeScript + Vite + Material UI v6)  
**Brand Identity:** **LumanChat** (`lumanChat` in UI headings, `<title>`, auth screens, and empty chat welcome)  
**Source Contracts:**
- Frontend HLD: [../docs/HLD-FRONTEND.md](../docs/HLD-FRONTEND.md)
- Backend HLD: [../docs/HLD-BACKEND.md](../docs/HLD-BACKEND.md)
- SRS Spec: [../SRS/FullStack-Coding-Assignment-ChatGPT.pdf](../SRS/FullStack-Coding-Assignment-ChatGPT.pdf)
- Repo Coding Rules: [../AGENTS.md](../AGENTS.md)
- Detailed Task Tracker: [./TASK.md](./TASK.md)

---

## 1. Execution Context & Live Backend Baseline

Backend Phases `B1`–`B4` are **complete and running live**:
- **Live Services:** `chatgpt_clone_backend` (`http://localhost:8000`), `chatgpt_clone_postgres` (`5433`), `chatgpt_clone_redis` (`6379`), and host Ollama (`gemma4:e2b`).
- **Health Checks:** `GET /health/live` -> `{"status":"ok"}`, `GET /health/ready` -> `{"status":"ready","postgres":true,"redis":"ok","llm":"ok"}`.
- **Seeded Demo Account (`backend/app/db/seed.py`):**
  - Email: `demo@example.com` | Password: `DemoPass123!` | Username: `Demo User`
  - Includes pinned conversation `"Platform Architecture & Rich Content Demo"` containing GFM table, task checklist, syntax-highlighted Python code, `ChartBlock` bar chart, `ImageBlock` inline SVG diagram, `ChoicesBlock` 3 chips, and `token_usage` telemetry.
- **CORS (`backend/app/core/config.py`):** Already allows `http://localhost:5173` (Vite dev) and `http://localhost:3000` (Docker Nginx), exposing `X-Request-ID`, `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`, `Retry-After`, and `Content-Disposition`.

---

## 2. Tech Stack, UI/UX Guidelines & Code Rules

| Layer | Choice | Key Requirements |
| :--- | :--- | :--- |
| **Core** | React 18 + TypeScript (`strict: true`) + Vite | Relative `/api` & `/health` proxy in dev (`http://localhost:8000`) |
| **Routing** | React Router v6 | `/login`, `/register`, `/chat`, `/chat/:conversationId`, fallback `*` -> `/chat` |
| **UI & Theme** | MUI v6 (`@mui/material`, `@mui/icons-material`) | Charcoal ChatGPT-style Light/Dark palettes + subtle teal/indigo accents (recommended defaults: `#10a37f` / `#6366f1`, tunable at sign-off), auth pages default `"dark"`, post-login synced with `user_settings.theme_mode` |
| **HTTP & SSE** | Native `fetch` `apiClient` + `ReadableStream` | Single auth header, `/auth/login` & `/auth/register` `401` exemption, `429` cooldown notice, Blob export, ordered logout |
| **Server State** | TanStack Query v5 | Query keys: `["me"]`, `["settings"]`, `["models"]`, `["conversations", filters]`, `["messages", conversationId]` |
| **Client State** | Zustand (`authStore`, `chatStreamStore`, `uiStore`) | JWT in `localStorage` (`auth_token`), `conversationId`-scoped stream buffer + `AbortController`, edit state, drawer/dialog state |
| **Markdown & Safety** | `react-markdown`, `remark-gfm`, `rehype-highlight`, `rehype-sanitize`, `dompurify` | GFM tables/lists, syntax highlight + Copy Code, `rehype-sanitize` safe image URIs (`https://`, `/assets/`, raster `data:image/(png|jpeg|webp)`), `DOMPurify` SVG sanitization |
| **Charts** | Recharts | `ResponsiveContainer` + `BarChart`, `LineChart`, `AreaChart`, `PieChart` consuming canonical `ChartPayload` |
| **Tests** | Vitest + React Testing Library + jsdom | Unit/component tests mirrored in `frontend/tests/` |

### ChatGPT / Gemini Assistant Response UX (3-Zone Layout)
Assistant messages must cleanly separate **model reasoning & actions** from the **actual response** and **recommended next steps**:
1. **Zone 1 — Collapsible Thinking & Tool Actions Card (`ThinkingAccordion`):**
   - Positioned **above** the response body in a muted, bordered reasoning container with a brain/sparkle icon and subtle status indicator.
   - While `thinking` or `tool_call` events stream: displays live pulsing *"Thinking…"* (with elapsed seconds) + live streaming `streamThinking` text + ordered tool-execution steps (`render_chart`, `render_diagram`, `present_choices` with status/latency ms).
   - Once `token` response begins/completes: stays cleanly toggleable (*"Thought for X.Xs · N actions"* while in-session stream state/cache is present) so users can inspect or collapse reasoning on demand.
   - **Persisted Reload / Sync Fallback:** Because backend `MessageOut` persists `thinking: string | null` and `rich_blocks` (without `thinking_duration_ms` or `tool_steps`), persisted messages on reload or Sync (`stream_responses=false`) turns fall back cleanly to *"Thought process"* + `msg.thinking` + `msg.rich_blocks`.
2. **Zone 2 — Actual Response Body (`MarkdownRenderer` + `ChartBlock` / `ImageBlock` + `TelemetryCaption`):**
   - Clearly separated below the reasoning panel: formatted GFM Markdown (`content`), syntax-highlighted code blocks, Recharts charts, and `DOMPurify`-sanitized inline SVG/raster images, plus muted `TelemetryCaption` (`ttft_ms`, `tokens_per_sec`, `cache_status`, or `"Generation stopped"` badge).
3. **Zone 3 — Recommended Follow-Up Actions (`ChoiceChips`) & `MessageActions`:**
   - Anchored at the bottom of the assistant card under a subtle *"Suggested next actions"* label (Click sends `chip.prompt`; Shift+Click populates composer), paired with Copy Message, Regenerate, and 👍/👎 feedback controls.
4. **Quick Thinking Toggle in `Composer`:**
   - Because `user_settings.enable_thinking` defaults to `false` for fast RTX 2060 TTFT, `Composer.tsx` includes a quick **Thinking** toggle pill synced via `PATCH /api/v1/settings` alongside `SettingsDialog`.

### Engineering Guardrails
1. **Strict `< 500` LOC per file:** Split components, hooks, parsers, and tests cleanly before approaching ~350–400 LOC.
2. **TypeScript Strictness:** No `any` leaks; all API/SSE/RichBlock DTOs in `src/types/` must mirror `backend/app/schemas/*.py` 1:1.
3. **Documentation Comments:** Every exported module/component/function must have concise JSDoc comments, plus inline `// WHY:` comments on non-obvious invariants (e.g., `/login` `401` exemption, ordered logout `jti` revocation, SSE partial-frame buffering, route-change stream abort, `DOMPurify` SVG rules, `rehype-sanitize` image URI allowlist).
4. **Composer & UX Conventions:**
   - `Enter` submits prompt; `Shift+Enter` inserts newline (respect `isComposing` for IME input).
   - Send button disabled during conversation creation (`isPending`) or active streaming (`isStreaming`) to prevent duplicate requests.
   - Login form includes a subtle `"Fill Demo Account"` helper button populating `demo@example.com` / `DemoPass123!`.

---

## 3. Directory Blueprint (`frontend/`)

```text
frontend/
├── PLANNING.md
├── TASK.md
├── package.json
├── tsconfig.json
├── vite.config.ts
├── vitest.config.ts
├── index.html
├── Dockerfile                  # Phase F3.1
├── nginx.conf                  # Phase F3.1
├── src/
│   ├── main.tsx
│   ├── App.tsx
│   ├── types/
│   │   ├── api.ts              # UserOut, AuthTokenResponse, SettingsOut/Update, ModelsListResponse, ErrorEnvelope
│   │   ├── chat.ts             # ConversationOut, PaginatedConversations, MessageOut, PaginatedMessages, ChatTurnResponse
│   │   └── rich.ts             # ChartBlock, ImageBlock, ChoicesBlock, RichBlock, SSEEvent payloads
│   ├── api/
│   │   ├── client.ts           # Unified fetch apiClient (Bearer, 401/429 handling, Blob download, ordered logout)
│   │   ├── auth.ts             # register, login, logout, fetchMe
│   │   ├── settings.ts         # fetchSettings, updateSettings
│   │   ├── models.ts           # fetchModels
│   │   ├── conversations.ts    # list, create, get, patch, delete, exportBlob
│   │   ├── messages.ts         # listMessages, sendMessageSync, regenerateSync, updateFeedback
│   │   └── sse.ts              # fetch + ReadableStream typed 9-event SSE reader & parser
│   ├── stores/
│   │   ├── authStore.ts        # token persistence + hydrate/clear helpers
│   │   ├── chatStreamStore.ts  # conversationId-keyed stream, thinking, toolSteps, AbortController, editTarget, telemetry
│   │   └── uiStore.ts          # sidebar open/mobile drawer, settings modal open, active snackbar/rate-limit notice
│   ├── theme/
│   │   ├── palette.ts          # Charcoal Light/Dark MUI v6 createTheme definitions
│   │   └── highlightTheme.css  # Light/Dark syntax-highlighting CSS scoped to theme mode
│   ├── utils/
│   │   └── groupConversations.ts # Pinned / Today / Yesterday / Previous 7 Days / Older grouping
│   ├── hooks/
│   │   ├── useDebouncedValue.ts
│   │   └── useChatActions.ts   # Orchestrates new-chat creation, SSE vs Sync send, edit, regenerate, stop
│   ├── components/
│   │   ├── auth/               # LoginForm, RegisterForm, ProtectedRoute
│   │   ├── layout/             # AppShell, TopBar, Sidebar, SearchFilterBar, ConversationGroup, ConversationItem
│   │   ├── chat/               # EmptyStatePrompts, MessageList, MessageBubble, ThinkingAccordion, TelemetryCaption, MessageActions, Composer
│   │   ├── rich/               # MarkdownRenderer, CodeBlock, ChartBlock, ImageBlock, ChoiceChips
│   │   └── settings/           # SettingsDialog
│   └── pages/
│       ├── LoginPage.tsx
│       ├── RegisterPage.tsx
│       └── ChatPage.tsx
└── tests/                      # Mirrors src/ structure (Vitest + RTL)
```

---

## 4. Exact Backend Integration Summary

### REST Endpoints (`/api/v1/*` & `/health/*`)
- **Auth:** `POST /api/v1/auth/register` (`201`, `409`, `422`), `POST /api/v1/auth/login` (`200`, `401`, `403`), `POST /api/v1/auth/logout` (`200`), `GET /api/v1/auth/me` (`200`, `401`).
- **Settings & Models:** `GET /api/v1/settings`, `PATCH /api/v1/settings` (note: only `system_prompt` accepts `null` to clear; other fields omit if unchanged), `GET /api/v1/models` (`provider: "ollama"|"mock"`).
- **Conversations:** `GET /api/v1/conversations?q=&from=&to=&limit=20&offset=0`, `POST /api/v1/conversations`, `GET/PATCH/DELETE /api/v1/conversations/{id}`, `GET /api/v1/conversations/{id}/export?format=md|json`.
- **Messages & Chat:** `GET /api/v1/conversations/{id}/messages?limit=100&offset=0`, `PATCH .../messages/{msg_id}/feedback` (`{"feedback": "up" | "down" | null}`), Sync `POST .../messages` & `POST .../messages/{msg_id}/regenerate`, SSE `POST .../messages/stream` & `POST .../messages/{msg_id}/regenerate/stream`.
- **Errors:** Always `{detail, code, request_id}`. `429` includes `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`, `Retry-After`.

### Typed 9-Event SSE Protocol & `RichBlock` Contract
- **SSE Events:** `meta`, `thinking`, `token`, `tool_call`, `tool_result`, `rich_block` (`chart` | `image`), `choices` (`{items}`), `done` (`{message_id, is_stopped, usage}`), `error` (`{code, message}`).
- **Persisted `rich_blocks`:** Array of `{type: "chart", payload: ChartPayload} | {type: "image", payload: ImagePayload} | {type: "choices", payload: {items}}`.
- **Note on Fenced ```` ```chart ```` During Live Streaming:** During streaming, tokens inside a fenced ```` ```chart ```` block arrive via `event: token`; at turn completion, the backend extracts valid fenced charts, emits `event: rich_block`, strips the raw chart fence in PostgreSQL, and emits `event: done`. Invalidating `["messages", conversationId]` on `done` transitions cleanly to the persisted `ChartBlock` + cleaned Markdown.

---

## 5. High-Level Phases & Mandatory Per-Task Verification Cadence

Every implementation task in [./TASK.md](./TASK.md) follows a strict **4-stage execution loop** by the task agent:
1. **Implement** cleanly within `< 500` LOC/file and strict TypeScript.
2. **Automated Verification (`.T`):** `npx tsc --noEmit`, `npx vitest run`, and `npm run build` pass with zero errors.
3. **Chrome DevTools Live Verification (`.V`):** Start/connect Vite (or Docker Nginx in `F3.1`) against the **live running backend (`http://localhost:8000`)**, use `chrome-devtools` MCP tools (`new_page`/`navigate_page`, `resize_page` at `1280x800` & `390x844`, `click`/`fill_form`, `list_console_messages`, `list_network_requests`, `take_snapshot`, `take_screenshot`) to verify zero console errors, healthy API/SSE calls, and clean responsive rendering.
4. **User Manual Testing & Sign-Off Gate (`.U`):** **MANDATORY PAUSE.** Present captured screenshots, live URL, demo credentials (`demo@example.com` / `DemoPass123!`), and a concise manual verification checklist. Do **not** proceed to the next task until the user confirms UX sign-off or requests adjustments.

### Rearranged Efficient Phase Breakdown (`F1.1`–`F3.2`)
- **Phase F1 — Foundation, Theme, Auth & Layout Shell:**
  - `Task F1.1`: Vite + React 18 + TS + MUI v6 Charcoal Theme, TypeScript DTOs, `apiClient`, Zustand Stores & Auth Pages (`/login`, `/register`).
  - `Task F1.2`: Auth-Hydration Gate, 2-Pane Responsive ChatGPT Layout, Collapsible Date-Grouped Sidebar (Search/Date-Filter, Pin/Rename/Delete, Blob Export), `SettingsDialog`, `404` Missing Chat State & Visual `Composer`/Thread Preview Shell.
- **Phase F2 — Streaming Chat, Thinking UX, Rich Content & Message Actions:**
  - `Task F2.1`: Core Chat & Reasoning Pipeline — `fetch` + `ReadableStream` SSE Client, Sync Fallback (`stream_responses=false`), Stop Generating, Route-Switch Abort Isolation, Composer `Thinking` Toggle, **3-Zone `MessageBubble` (`ThinkingAccordion` + Tool Steps vs Actual Response + `TelemetryCaption`)**.
  - `Task F2.2`: Rich Content & Recommended Actions — GFM Markdown Renderer, Syntax-Highlighted `CodeBlock` + Copy Code, Tables/Lists, `ImageBlock` (`DOMPurify` SVG + Safe URLs), Recharts `ChartBlock` (`bar|line|area|pie`), and Interactive `ChoiceChips`.
  - `Task F2.3`: Interactive Message Actions — Inline Edit & Resend (`edit_message_id`), Regenerate (SSE & Sync), 👍/👎 Feedback, Copy Raw Markdown + `Snackbar`, and Stream Error Retry.
- **Phase F3 — Docker Packaging, CI & Submission Docs:**
  - `Task F3.1`: `frontend/Dockerfile` + Nginx SSE Proxy (`proxy_buffering off`), `docker-compose.yml` Wiring, Full Containerized Live E2E (`http://localhost:3000`) & Presentation Screenshots.
  - `Task F3.2`: `.github/workflows/ci.yml`, Root `README.md`, `ARCHITECTURE.md` & Final Submission Sign-Off.
- **Phase F4 — Multimodal Image & PDF Chat UI (Post-MVP Extension):**
  - `Task F4.1`: Nginx `client_max_body_size 15m;`, Attachment TypeScript DTOs (`AttachmentOut`), Multipart `apiUploadFile` + `src/api/attachments.ts`, `Composer` Attach / Drag-Drop / Clipboard Paste, `AttachmentDraftStrip`, & Attachment-Only Dispatch.
  - `Task F4.2`: Authenticated Blob Image Thumbnails (`AuthAttachmentImage` + `ImageLightboxDialog`), PDF Chips + Extracted Text Modal (`PdfPreviewDialog`), Inline Edit & Resend Attachment Retention, & Vitest Coverage.
  - `Task F4.3`: Full-Stack Container Rebuild (`http://localhost:3000`), Chrome DevTools Live `gemma4:e2b` Vision & Multi-Page PDF E2E Verification, User Sign-Off, & Repo Sync (`lumenchat-backend`, `lumenchat-frontend`, `lumenchat-context`).

---

## 6. Module-to-Phase Ownership Map

| Module (`frontend/src/`) | Introduced / Completed In | Core Responsibilities |
| :--- | :--- | :--- |
| `types/*`, `theme/*`, `api/client.ts`, `api/auth.ts`, `stores/authStore.ts` | Phase F1 (`F1.1`) | Strict DTOs, Light/Dark Charcoal MUI theme, `apiClient` (`401`/`429`/logout), Auth session |
| `pages/{Login,Register}Page.tsx`, `components/auth/*` | Phase F1 (`F1.1`–`F1.2`) | Login (with Demo Fill), Register, `ProtectedRoute` hydration gate |
| `api/{settings,models,conversations}.ts`, `stores/uiStore.ts`, `utils/groupConversations.ts`, `components/layout/*`, `components/settings/*`, `Composer` & thread preview shell | Phase F1 (`F1.2`) | 2-pane responsive shell, date-grouped sidebar, search/filter, Blob export, Settings modal, empty/404/thread preview |
| `api/{messages,sse}.ts`, `stores/chatStreamStore.ts`, `hooks/useChatActions.ts`, `Composer.tsx` (live + Thinking toggle), `ThinkingAccordion.tsx`, `TelemetryCaption.tsx`, `MessageList.tsx`, `MessageBubble.tsx` | Phase F2 (`F2.1`) | SSE `ReadableStream` + sync fallback, Stop Generating, route-switch abort, 3-zone Thinking/Tool/Response/Telemetry UX |
| `components/rich/*` (`MarkdownRenderer`, `CodeBlock`, `ChartBlock`, `ImageBlock`, `ChoiceChips`) | Phase F2 (`F2.2`) | GFM tables/lists, `rehype-highlight`, `rehype-sanitize`, `DOMPurify` SVG, Recharts, choice chips |
| `components/chat/MessageActions.tsx` & inline edit/retry wiring | Phase F2 (`F2.3`) | Inline Edit & Resend (`edit_message_id`), Regenerate, 👍/👎 feedback, Copy Message, stream error retry |
| `frontend/Dockerfile`, `nginx.conf`, root `docker-compose.yml` | Phase F3 (`F3.1`) | Multi-stage Nginx build, unbuffered SSE proxy, forwarded IP headers, containerized E2E |
| `api/attachments.ts`, `AttachmentDraftStrip.tsx`, `AuthAttachmentImage.tsx`, `ImageLightboxDialog.tsx`, `PdfPreviewDialog.tsx` | Phase F4 (`F4.1`–`F4.2`) | Multipart upload, drag-drop/paste, authenticated Blob thumbnails, lightbox, PDF text inspection, Edit retention |
