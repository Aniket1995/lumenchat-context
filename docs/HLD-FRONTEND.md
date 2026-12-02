# Frontend High-Level Design (HLD) — ChatGPT Clone MVP

**Updated:** 2026-12-01  
**Target Service:** `frontend/` (React 18 + TypeScript + Vite + Material UI v6)  
**Backend Contract:** [HLD-BACKEND.md](./HLD-BACKEND.md) (`/api/v1/*` + typed SSE)  
**Dependency Gate:** Starts **only after** Backend E2E phases (`B1`–`B4`) pass all unit & integration tests with **>= 85% coverage**.

---

## 1. Frontend Tech Stack

| Component | Choice | Purpose & Rationale |
| :--- | :--- | :--- |
| **Core** | React 18, TypeScript (`strict: true`), Vite | Fast HMR, strict type safety across API/SSE DTOs |
| **Routing** | React Router v6 | `/login`, `/register`, `/chat`, `/chat/:conversationId` |
| **UI & Theming** | **Material UI (MUI v6)** (`@mui/material`, `@mui/icons-material`) | Custom `createTheme` Light/Dark palettes (defaults to `"dark"` on auth pages, synced with `user_settings.theme_mode` once authenticated) |
| **HTTP & SSE Client** | Unified native **`fetch` `apiClient`** | Single auth header, `401`/`429` error handling, Blob download, and `ReadableStream` SSE wrapper |
| **Server State** | **TanStack Query v5** | Caching & invalidation for `me`, `settings`, `models`, `conversations`, `messages` |
| **Client/Stream State** | **Zustand** | JWT token persistence, active SSE stream buffer scoped by `conversationId`, `AbortController`, edit state, drawer/modals |
| **Markdown & Sanitization** | `react-markdown`, `remark-gfm`, `rehype-highlight`, `rehype-sanitize`, `dompurify` | GFM tables/lists/images, safe HTML/SVG sanitization, syntax-highlighted code blocks |
| **Charts & Graphs** | **Recharts** | Responsive `BarChart`, `LineChart`, `AreaChart`, `PieChart` from `ChartBlock` & fenced ```` ```chart ```` |
| **Testing & Visual QA** | **Vitest** + **React Testing Library** + Browser Screenshots | Component/parser unit tests + desktop/mobile screenshot & user E2E verification |

---

## 2. Routing, Layout & Proxy Architecture

```text
frontend/src/
├── api/            # Unified fetch apiClient (Bearer, 401/429 handling, Blob export) & SSE stream reader
├── stores/         # Zustand stores: authStore.ts, chatStreamStore.ts, uiStore.ts
├── theme/          # MUI v6 Light/Dark createTheme tokens, highlight.js theme bridge
├── types/          # Exact TypeScript mirrors of BE Pydantic, RichBlock & SSE event schemas
├── components/
│   ├── auth/       # LoginForm, RegisterForm, ProtectedRoute (with auth-hydration gate)
│   ├── layout/     # AppShell (2-pane ChatGPT layout), Sidebar, ConversationItem, SearchFilterBar
│   ├── chat/       # ChatViewport, EmptyStatePrompts, MessageList, MessageBubble, MessageActions, Composer
│   ├── rich/       # MarkdownRenderer, CodeBlock (Copy), ChartBlock (Recharts), ImageBlock (DOMPurify SVG/img), ChoiceChips
│   └── settings/   # SettingsDialog (theme, model selector, temperature, system prompt, stream/thinking toggles)
└── pages/          # LoginPage, RegisterPage, ChatPage
```

### Responsive Layout & Nginx/Vite Proxy Rules
- **Desktop (`>= md`):** Persistent collapsible left sidebar (`280px`) + centered fluid chat column (`maxWidth: 820px` message stream, sticky bottom composer).
- **Mobile (`< md`):** Temporary MUI `Drawer` toggled from top app bar; full-width composer with keyboard-safe padding.
- **Dev & Docker Routing:**
  - Vite dev server proxies `/api` and `/health` to `http://localhost:8000`.
  - Docker Nginx (`F3.1`) proxies `/api` and `/health` to `http://backend:8000` with **`proxy_buffering off; proxy_cache off; proxy_read_timeout 300s; chunked_transfer_encoding on;`** (for unbuffered SSE streaming), **`proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for; proxy_set_header X-Real-IP $remote_addr;`** (for accurate IP rate limiting), and `try_files $uri /index.html` SPA fallback.

---

## 3. Unified `fetch` `apiClient`, Auth & State Boundaries

### Unified `apiClient` Rules
- **Single Auth/Error Path:** All REST requests, authenticated Blob downloads (`/export`), and SSE stream `fetch` calls go through `apiClient` injecting `Authorization: Bearer <token>`.
- **`401` Handling:** Only triggers sign-out + redirect to `/login` when the request is **not** `/api/v1/auth/login` or `/api/v1/auth/register` (so invalid credentials display inline errors on the login form).
- **`429` Rate-Limit Handling:** Both REST and pre-stream SSE `fetch` inspect HTTP `429`, read `X-RateLimit-Reset` (or `detail`), and surface a clear cooldown notice/Snackbar without crashing the stream state.
- **Ordered Sign-Out:** Clicking Logout runs `await apiClient.logout()` (revoking `jti` on BE while the Bearer token is still present) → `authStore.clearToken()` → `queryClient.clear()` → navigate to `/login`.

### TanStack Query v5 vs. Zustand Boundaries
| State Domain | Owner | Key Behaviors & Invalidation |
| :--- | :--- | :--- |
| **Auth Session** | `authStore` (Zustand) + `["me"]` Query | Stores JWT in `localStorage` (`auth_token`); `ProtectedRoute` renders a centered loading spinner during initial `["me"]` hydration |
| **Settings & Theme** | `["settings"]` Query + MUI `ThemeProvider` | Auth pages default to `"dark"`; once logged in, theme syncs with `user_settings.theme_mode`; header toggle optimistically updates UI & `PATCH /api/v1/settings` |
| **Models List** | `["models"]` Query | Fetches `GET /api/v1/models` for Settings model dropdown; displays subtle `"Mock LLM"` indicator badge if `provider === "mock"` |
| **Conversations Sidebar** | `["conversations", { q, from, to }]` Query | Debounced search (`300ms`) + `YYYY-MM-DD` date-range filter; grouped into `Pinned`, `Today`, `Yesterday`, `Previous 7 Days`, `Older`; inline Rename, Pin, Delete, and authenticated `fetch` + `Blob` Export (`.md`/`.json`); shows empty-search state when 0 matches |
| **Message History** | `["messages", conversationId]` Query | Fetches `GET /api/v1/conversations/{id}/messages` (`role` in `user`/`assistant`, ordered `sequence ASC`); handles `404` deleted/missing `:conversationId` with a clean empty/not-found state + "New Chat" action |
| **Live Stream Buffer** | `chatStreamStore` (Zustand) | Holds `{ isStreaming, conversationId, streamContent, streamThinking, richBlocks, choices, activeToolCall, abortController }` keyed by `conversationId`; switching routes aborts any active stream cleanly so tokens never bleed across conversations |

---

## 4. Exact Backend Integration Contracts

### A. Streaming vs. Non-Streaming Send & Regenerate Flows
1. Submitting from `/chat` (no `conversationId` yet) creates a conversation via `POST /api/v1/conversations`, navigates to `/chat/:id`, and dispatches the message. Send button disables while creating/sending (`isPending` / `isStreaming`) to prevent duplicate submits.
2. **When `settings.stream_responses === true` (default):**
   - **Send / Edit:** `POST /api/v1/conversations/{id}/messages/stream` (`{content, model?, edit_message_id?}`).
   - **Regenerate:** `POST /api/v1/conversations/{id}/messages/{msg_id}/regenerate/stream`.
   - **Events handled 1:1 with [HLD-BACKEND.md](./HLD-BACKEND.md#L130):**
     - `meta` → updates `conversation_title`, records `user_message_id` / `assistant_message_id` / `model`.
     - `thinking` → appends to collapsible thinking preview (when `enable_thinking` is active).
     - `token` → appends delta to `streamContent`.
     - `tool_call` / `tool_result` → displays brief status chip (e.g., *"Generating chart..."*, *"Rendering diagram..."*).
     - `rich_block` → appends canonical `ChartBlock` or `ImageBlock` to live `richBlocks`.
     - `choices` → sets `choices` chips from `{"items": [...]}`.
     - `done` → clears streaming buffer, invalidates `["messages", id]` and `["conversations"]`, stores `usage` (`ttft_ms`, `tokens_per_sec`, `cache_status`).
     - `error` → displays dismissible MUI Alert with retry action.
   - **Stop Generating:** Invokes `abortController.abort()`; BE persists partial content (`is_stopped: true`); FE invalidates `["messages", id]`. If `is_stopped && content === ""`, `MessageBubble` renders a muted *"Generation stopped"* indicator.
3. **When `settings.stream_responses === false`:**
   - **Send / Edit:** `POST /api/v1/conversations/{id}/messages` → shows loading skeleton bubble, updates `["messages", id]` and invalidates `["conversations"]` (for auto-title & `updated_at` order).
   - **Regenerate:** `POST /api/v1/conversations/{id}/messages/{msg_id}/regenerate` → updates `["messages", id]` and `["conversations"]`.

### B. Message Action Buttons & Choice Menus
- **Assistant Message Actions:** **Copy Message** (raw Markdown + MUI `Snackbar`), **Regenerate**, **Feedback (👍 / 👎)** (`PATCH .../feedback` toggling `"up" | "down" | null`).
- **User Message Actions:** **Copy** & **Edit & Resend** (inline editor dispatching `edit_message_id`, syncing BE truncate-and-replace).
- **Choice Menu Chips (`ChoiceChips`):** Reads persisted `messages.rich_blocks` entries where `type === "choices"` (`block.payload.items`) or live `choices` SSE events; clicking a chip sends `chip.prompt` (Shift+Click populates the composer).

### C. Canonical Rich Content Rendering & Sanitization Rules
- **Markdown (`MarkdownRenderer`):** `remark-gfm` renders responsive tables (horizontally scrollable MUI wrapper), ordered/unordered/task lists, and blockquotes. `rehype-highlight` styles code blocks with language header + **Copy Code** button. `rehype-sanitize` explicitly allows `https://`, `/assets/`, and raster `data:image/(png|jpeg|webp)` URIs on `img[src]` while blocking unsafe schemes and inline raw `<svg>`.
- **Images (`ImageBlock` — `type: "image"`):**
  - Renders `payload.svg` **only after sanitizing with `DOMPurify`** (`USE_PROFILES: { svg: true, svgFilters: false }`, forbidding `<script>`, `<foreignObject>`, and `on*` event attributes), or `<img src={payload.url} alt={payload.alt} />`, inside a themed card with optional `payload.caption`.
- **Charts (`ChartBlock` — `type: "chart"`):**
  - Consumes canonical `ChartPayload`: `{chart_type: "bar"|"line"|"area"|"pie", title, x_key, series: [{key, label, color?}], data}` (matching BE `render_chart` and extracted fenced ```` ```chart ```` JSON 1:1). Uses Recharts `ResponsiveContainer`, themed axes/grid, tooltip, and legend (for `pie`, `nameKey={x_key}` and `dataKey={series[0].key}`), falling back to a formatted code block if malformed.

---

## 5. FE Verification Gates

1. **Automated Unit/Component Tests (`vitest`):** Auth forms + `/login` `401` inline error + ordered logout, `429` handling, theme toggle, sidebar search/date-grouping/authenticated Blob export, SSE `ReadableStream` parser (partial chunks, `rich_block`, `choices`, `error`, `AbortController`), sync send & regenerate, `MarkdownRenderer` + `ChartBlock` + `ImageBlock` (`DOMPurify`) + `ChoiceChips`.
2. **Visual & Screenshot Verification:** Capture desktop (`1280x800`) and mobile (`390x844`) screenshots across Auth, Empty State, Active Streaming, Rich Content (Code, Table, List, SVG/Image, Recharts, Choice Chips), Dark/Light themes, and Settings Dialog.
3. **User In-Depth Verification Checkpoints:** Interactive walkthroughs with the user for live `gemma4:e2b` streaming + Stop Generating, Edit & Resend / Regenerate, Rich Charts/Diagrams/Tables, and Choice Menus.
