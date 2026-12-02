# Frontend Detailed Tasks, Subtasks, DevTools QA & User Sign-Off Plan

**Created:** 2026-12-02  
**Updated:** 2026-12-02  
**Target Directory:** `frontend/`  
**Phase Plan:** [./PLANNING.md](./PLANNING.md) | **Frontend HLD:** [../docs/HLD-FRONTEND.md](../docs/HLD-FRONTEND.md) | **Backend HLD:** [../docs/HLD-BACKEND.md](../docs/HLD-BACKEND.md) | **Rules:** [../AGENTS.md](../AGENTS.md)  
**Live Backend Target:** `http://localhost:8000` (verify `GET /health/ready` before DevTools verification)  
**Seeded Demo Account:** `demo@example.com` / `DemoPass123!` (`Platform Architecture & Rich Content Demo`)

> **Orchestrator & Agent Execution Rule:**  
> Every task (`F1.1`, `F1.2`, `F2.1`, `F2.2`, `F2.3`, `F3.1`, `F3.2`) MUST complete:
> 1. Implementation subtasks (`< 500` LOC/file, strict TypeScript, JSDoc + `// WHY:` comments)
> 2. Automated tests (`.T`: `npx tsc --noEmit`, `npx vitest run`, `npm run build`)
> 3. **Chrome DevTools MCP Verification (`.V`)** against the live backend (`1280x800` desktop & `390x844` mobile screenshots, DOM snapshot, 0 console errors, network check)
> 4. **User Manual Testing & Sign-Off Gate (`.U`)** — **STOP and wait for explicit user approval** before starting the next task.

---

## Phase F1 — FE Foundation, MUI v6 Charcoal Theme, Auth & Layout Shell

### Task F1.1 — Bootstrap Vite + React 18 + TS + MUI v6 Theme, `apiClient`, Stores & Auth Pages
- [x] **F1.1.1 Scaffold Vite React-TS Workspace & Proxy**
  - Initialize `frontend/package.json`, `tsconfig.json` (`"strict": true`, `"noUnusedLocals": true`, `"noUnusedParameters": true`), `vite.config.ts`, `vitest.config.ts`, and `index.html` (`<title>LumanChat</title>`).
  - Install dependencies: `react`, `react-dom`, `react-router-dom`, `@mui/material`, `@mui/icons-material`, `@emotion/react`, `@emotion/styled`, `@tanstack/react-query`, `zustand`, `react-markdown`, `remark-gfm`, `rehype-highlight`, `rehype-sanitize`, `highlight.js` *(direct dep for CSS theme stylesheet imports)*, `dompurify`, `recharts`; devDependencies: `vite`, `@vitejs/plugin-react`, `typescript`, `vitest`, `@testing-library/react`, `@testing-library/jest-dom`, `@testing-library/user-event`, `jsdom`, `@types/dompurify`. Ensure `package-lock.json` is generated and kept for `npm ci` in `F3.1.1`.
  - Configure Vite `server.proxy` forwarding `/api` and `/health` to `http://localhost:8000` (`changeOrigin: true`).
- [x] **F1.1.2 Define Exact Backend TypeScript Contracts (`src/types/`)**
  - `src/types/api.ts`: `UserOut`, `AuthTokenResponse`, `LoginRequest`, `RegisterRequest`, `LogoutResponse`, `SettingsOut`, `SettingsUpdate`, `ModelInfo`, `ModelsListResponse`, `ApiErrorEnvelope` (`{ detail, code, request_id }`).
  - `src/types/chat.ts`: `ConversationOut`, `PaginatedConversations`, `ConversationCreate`, `ConversationUpdate`, `MessageOut`, `PaginatedMessages`, `SendMessageRequest`, `RegenerateRequest`, `ChatTurnResponse`, `FeedbackUpdate`.
  - `src/types/rich.ts`: `ChartSeries`, `ChartPayload`, `ChartBlock`, `ImagePayload`, `ImageBlock`, `ChoiceItem`, `ChoicesPayload`, `ChoicesBlock`, `RichBlock`, `SSETokenUsage`, and all 9 SSE event payload interfaces (`SSEMetaData`, `SSEThinkingData`, `SSETokenData`, `SSEToolCallData`, `SSEToolResultData`, `SSERichBlockData`, `SSEChoicesData`, `SSEDoneData`, `SSEErrorData`).
- [x] **F1.1.3 Build Custom MUI v6 Charcoal Light/Dark Theme (`src/theme/palette.ts`)**
  - Create `buildLumanTheme(mode: "light" | "dark")` using recommended ChatGPT-style charcoal neutral dark defaults (`#0f1117` canvas, `#171717` sidebar, `#212121` elevated surfaces, `#ececf1` text) and clean light defaults (`#ffffff` canvas, `#f7f7f8` sidebar), paired with subtle teal/indigo accents (`#10a37f` primary, `#6366f1` secondary — tunable during UX sign-off).
- [x] **F1.1.4 Implement Zustand Stores & Unified `fetch` `apiClient`**
  - `src/stores/authStore.ts`: Persists JWT in `localStorage` (`auth_token`), tracks `token`, `setToken`, `clearToken`.
  - `src/stores/uiStore.ts`: Tracks `authThemeMode` (defaults `"dark"` on auth pages), `snackbar` (`message`, `severity`, `open`), `rateLimitNotice` (`retryAfterSec`, `detail`), `mobileSidebarOpen`, `desktopSidebarOpen`, `settingsOpen`.
  - `src/api/client.ts`: Single `fetch` wrapper (`apiRequest<T>`, `apiDownloadBlob`, `apiStreamFetch`) that:
    - Injects `Authorization: Bearer <token>` when present.
    - Parses `{ detail, code, request_id }` into typed `ApiClientError(status, detail, code, requestId)`.
    - **401 Handling (`// WHY:` comment):** On HTTP `401`, triggers `clearToken()` + `queryClient.clear()` + redirect to `/login` **only when** the path is NOT `/api/v1/auth/login` or `/api/v1/auth/register` (so bad credentials show inline form errors).
    - **429 Handling:** Prefer `Retry-After` (delta seconds), falling back to `X-RateLimit-Reset` (**UTC epoch seconds**, converted via `Math.max(1, resetEpochSec - Math.floor(Date.now() / 1000))`) + `detail`, and publish a cooldown notice via `uiStore`.
  - `src/api/auth.ts`: `registerUser`, `loginUser`, `logoutUser` (ordered logout: `await apiRequest("/api/v1/auth/logout", { method: "POST" })` in `try/finally` before `clearToken()` + `queryClient.clear()` + navigate `/login`), and `fetchCurrentUser`.
- [x] **F1.1.5 Build Login & Register Pages (`src/pages/`, `src/components/auth/`, `src/App.tsx`)**
  - Wire `QueryClientProvider`, `ThemeProvider`, `CssBaseline`, global Snackbar/Alert for `429`/errors, and `BrowserRouter` routes (`/login`, `/register`, `/chat`, `/chat/:conversationId`).
  - `LoginPage.tsx` / `LoginForm.tsx`: Email + password validation, password visibility toggle, inline server error alert (`401`/`403`/`422`), link to `/register`, and subtle `"Fill Demo Account"` button populating `demo@example.com` / `DemoPass123!`.
  - `RegisterPage.tsx` / `RegisterForm.tsx`: Username (2–64 chars), email, password (min 8 chars) + confirm password, inline `409` duplicate email / `422` validation alert, link to `/login`.
  - Temporary `/chat` placeholder showing authenticated user info + working Logout button for live round-trip testing.
- [x] **F1.1.T (Automated Unit & Component Tests — Vitest + RTL):**
  - `tests/api/client.test.ts`: Bearer header injection, `/auth/login` & `/auth/register` `401` exemption vs protected endpoint `401` redirect, `429` notice emission, ordered logout.
  - `tests/theme/palette.test.ts`: Dark/Light theme tokens & auth default `"dark"` mode.
  - `tests/components/auth/AuthForms.test.tsx`: Login validation, `"Fill Demo Account"` autofill, inline `401` error rendering, Register password mismatch & `409` error rendering.
  - Run `cd frontend && npx tsc --noEmit && npx vitest run && npm run build`.
- [x] **F1.1.V (Chrome DevTools Live Verification — Subtask 1):**
  - Verify `http://localhost:8000/health/ready` is healthy and run Vite dev server (`http://localhost:5173`).
  - Using `chrome-devtools` MCP:
    1. Open `http://localhost:5173/login` at `1280x800` & `390x844`; capture `take_snapshot` + `take_screenshot`.
    2. Submit invalid login -> verify inline `401` error stays on `/login`.
    3. Open `/register` -> capture desktop/mobile screenshots.
    4. Click `"Fill Demo Account"` -> Sign in -> verify `POST /api/v1/auth/login` (`200`) & `GET /api/v1/auth/me` (`200`) in `list_network_requests`, redirect to `/chat`, then Logout (`POST /api/v1/auth/logout` `200`).
    5. Confirm `list_console_messages` has **0 errors**.
- [x] **F1.1.U (User Manual Testing & UX Sign-Off Gate — Subtask 2):**
  - **PAUSE.** Present screenshots, `http://localhost:5173/login`, and demo credentials (`demo@example.com` / `DemoPass123!`). Wait for explicit user UX sign-off before starting `F1.2`.

---

### Task F1.2 — Auth Gate, 2-Pane Layout, Date-Grouped Sidebar (Search/Export), Settings Modal & Thread Preview Shell
- [x] **F1.2.1 Implement `ProtectedRoute` Auth-Hydration Gate & Theme Sync**
  - `src/components/auth/ProtectedRoute.tsx`: Redirects to `/login` if no token; fetches `["me"]` and `["settings"]`; renders a centered LumanChat loading spinner while `isLoading` (no unauthenticated UI flash), and syncs `ThemeProvider` mode with `settings.theme_mode`.
  - Add top-bar theme toggle (`LightMode` / `DarkMode`) optimistically updating UI & calling `PATCH /api/v1/settings` (`{ theme_mode }`).
- [x] **F1.2.2 Implement Settings & Models API + `SettingsDialog`**
  - `src/api/settings.ts` (`fetchSettings`, `updateSettings`) and `src/api/models.ts` (`fetchModels`).
  - `src/components/settings/SettingsDialog.tsx`:
    - Theme Mode toggle (`dark` / `light`).
    - Dynamic Model selector from `GET /api/v1/models` (`models[].name`, size in GB, unavailable badge if `!available`), plus subtle `"Mock LLM"` badge when `provider === "mock"`.
    - Temperature slider (`0.0`–`2.0`, step `0.1`).
    - System Prompt multiline input (`maxLength: 4000`, char counter, clearing sends `system_prompt: null`).
    - Switches for `stream_responses` and `enable_thinking`.
    - Save button triggering `PATCH /api/v1/settings`, invalidating `["settings"]`, and showing confirmation `Snackbar`.
- [x] **F1.2.3 Implement Conversations API & Authenticated Blob Export (`src/api/conversations.ts`)**
  - `listConversations({ q, from, to, limit, offset })`, `createConversation`, `getConversation`, `updateConversation`, `deleteConversation`.
  - `exportConversationBlob(id, format: "md" | "json")`: Calls `apiDownloadBlob` with Bearer token, extracts safe `Content-Disposition` filename (fallback `conversation.${format}`), triggers download, and revokes object URL.
- [x] **F1.2.4 Build Responsive 2-Pane `AppShell`, Collapsible Date-Grouped `Sidebar` & Search/Filter**
  - `src/components/layout/AppShell.tsx`: Persistent collapsible `280px` left sidebar on desktop (`>= md`), temporary MUI `Drawer` on mobile (`< md`), fluid chat column (`maxWidth: 820px`), and top bar (LumanChat title, active conversation title/model chip, theme toggle, Settings button, Logout menu).
  - `src/components/layout/SearchFilterBar.tsx`: Debounced (`300ms`) keyword `q` + collapsible `From`/`To` (`YYYY-MM-DD`) date filters + Clear Filters button.
  - `src/utils/groupConversations.ts`, `Sidebar.tsx`, `ConversationGroup.tsx`, `ConversationItem.tsx`:
    - `+ New Chat` button navigating to `/chat`.
    - Groups into **`Pinned`**, **`Today`**, **`Yesterday`**, **`Previous 7 Days`**, **`Older`**.
    - Per-item menu: **Pin/Unpin**, **Rename** dialog, **Export `.md`**, **Export `.json`**, **Delete** confirmation dialog (navigates to `/chat` if deleting active route).
    - Empty search state + `"Load more"` pagination if `items.length < total`.
- [x] **F1.2.5 Build `ChatPage` Empty State, `404` Missing Chat State, Visual `Composer` Shell & Plain Thread Preview**
  - `src/components/chat/EmptyStatePrompts.tsx`: LumanChat welcome hero + 4 clickable starter prompt cards (recommended default count) populating the `Composer` draft.
  - `src/components/chat/Composer.tsx` (visual shell ready for `F2.1` send wiring): Sticky bottom multiline input (`Enter` / `Shift+Enter` layout), model badge, disabled send tooltip/indicator until `F2.1` or clean draft editing.
  - `src/pages/ChatPage.tsx`: On `/chat/:conversationId`, fetches `getConversation(id)` + `listMessages(id)`; handles HTTP `404` with a friendly **"Conversation not found"** card + **"Start New Chat"** button; renders clean chronological plain-text message cards (`MessageList` preview, upgraded in `F2.1`–`F2.2`) so clicking the seeded demo conversation works visually with zero blank-screen gaps.
- [x] **F1.2.T (Automated Unit & Component Tests — Vitest + RTL):**
  - `tests/utils/groupConversations.test.ts`, `tests/components/layout/Sidebar.test.tsx`, `tests/components/settings/SettingsDialog.test.tsx`, `tests/components/auth/ProtectedRoute.test.tsx`.
  - Run `cd frontend && npx tsc --noEmit && npx vitest run && npm run build`.
- [x] **F1.2.V (Chrome DevTools Live Verification — Subtask 1):**
  - Log in as `demo@example.com` against live backend:
    1. Verify `"Platform Architecture & Rich Content Demo"` under `Pinned`, click it to verify thread preview + sticky composer shell (`1280x800` & `390x844` mobile drawer).
    2. Test search `q`, date filter, empty-search state, Rename, Pin/Unpin, `+ New Chat` create/delete, and `.md`/`.json` Export (`200`).
    3. Visit `/chat/00000000-0000-0000-0000-000000000000` -> verify `404` empty state + "Start New Chat".
    4. Open `SettingsDialog` -> toggle theme Light <-> Dark, inspect `/api/v1/models`, save `PATCH /api/v1/settings` -> reload to verify persistence.
    5. Capture screenshots + `take_snapshot`; confirm 0 console errors.
- [x] **F1.2.U (User Manual Testing & UX Sign-Off Gate — Subtask 2):**
  - **PAUSE.** Present screenshots (Empty Chat, Populated Sidebar + Thread Preview, Mobile Drawer, Settings Light/Dark, `404` State), live URL, and manual test steps. Wait for user UX sign-off before Phase F2.

---

## Phase F2 — Real-Time SSE Streaming, Thinking UX, Rich Content & Message Actions

### Task F2.1 — Core Chat & Reasoning Pipeline (SSE, Sync Fallback, Stop, Route-Abort & 3-Zone Thinking UX)
- [x] **F2.1.1 Implement Typed `fetch` + `ReadableStream` SSE Client (`src/api/sse.ts`)**
  - Stream `POST /api/v1/conversations/{id}/messages/stream` and `POST /api/v1/conversations/{id}/messages/{msg_id}/regenerate/stream` via `apiStreamFetch` + `AbortSignal`.
  - Parse multi-chunk UTF-8 SSE frames incrementally (`TextDecoder({ stream: true })`, buffering partial lines across chunks, splitting on `\n\n`, parsing `event:` / `data:`).
  - Dispatch strongly-typed callbacks for all 9 events (`meta`, `thinking`, `token`, `tool_call`, `tool_result`, `rich_block`, `choices`, `done`, `error`); throw `ApiClientError` on pre-stream `401`/`404`/`422`/`429`.
- [x] **F2.1.2 Implement `src/api/messages.ts`, `src/stores/chatStreamStore.ts` & `src/hooks/useChatActions.ts`**
  - `messages.ts`: `fetchMessages`, `sendMessageSync`, `regenerateMessageSync`, `updateMessageFeedback`.
  - `chatStreamStore.ts`: Stores `{ activeConversationId, isStreaming, isPendingSync, streamContent, streamThinking, thinkingStartedAt, toolSteps: ToolStep[], richBlocks, choices, error, abortController, editTarget, lastUsage }`.
    - **Route-change isolation (`// WHY:` comment):** Navigating away from an active stream aborts only when `isStreaming && activeConversationId !== null && activeConversationId !== nextConversationId` so tokens never bleed across threads—while `/chat` -> `/chat/:newId` creation transitions (`activeConversationId` set to `newId` prior to navigation) never cancel a brand-new stream.
  - `useChatActions.ts`: Handles creating a conversation (`POST /api/v1/conversations`) + navigating to `/chat/:id` when sending from `/chat`, choosing SSE vs Sync (`settings.stream_responses`), Stop Generating (`abortController.abort()` + invalidating `["messages", id]`), and `Composer` starter-prompt dispatch.
- [x] **F2.1.3 Build 3-Zone `MessageBubble.tsx`, `ThinkingAccordion.tsx`, `TelemetryCaption.tsx` & Wire `Composer.tsx`**
  - **Wire `Composer.tsx`:**
    - `Enter` sends (unless `Shift` held, IME composing, or `isPending`/`isStreaming`); `Shift+Enter` inserts newline.
    - Send button disabled while creating/sending; turns into **Stop** button during `isStreaming`.
    - Add quick **Thinking** toggle pill right in the Composer toolbar (`PATCH /api/v1/settings` `{ enable_thinking: !current }`) so users can toggle reasoning mode without opening Settings.
  - **Build `ThinkingAccordion.tsx` (Zone 1 — Separate Model Thinking & Actions):**
    - Sits above the response body in a distinct muted reasoning card when `streamThinking`, `toolSteps.length > 0`, or persisted `msg.thinking` is present.
    - While thinking/tools stream: displays live pulsing *"Thinking…"* (with elapsed seconds), live expandable `streamThinking` text, and ordered tool-call pills (`tool_call` -> `tool_result` with `latency_ms`, e.g. `render_chart · 12ms`).
    - Once response tokens stream / finish: cleanly toggleable header (*"Thought for X.Xs · N actions"* during active/in-session stream state; falling back to *"Thought process"* for persisted `msg.thinking` on reload or Sync replies, since backend `MessageOut` does not persist `thinking_duration_ms` or `tool_steps`).
  - **Build `MessageBubble.tsx` & `TelemetryCaption.tsx` (Zone 2 — Response & Telemetry):**
    - Clearly separates Zone 1 (`ThinkingAccordion`) from Zone 2 (`content` — plain/pre-wrapped here, upgraded to `MarkdownRenderer` + rich blocks in `F2.2`), plus `TelemetryCaption` (`TTFT: 142ms · 108.5 tok/s · Cache: miss`) and muted *"Generation stopped"* indicator when `msg.is_stopped && msg.content.trim() === ""`.
    - Shows loading skeleton assistant bubble when awaiting Sync mode (`stream_responses=false`).
- [x] **F2.1.T (Automated Unit & Component Tests — Vitest + RTL):**
  - `tests/api/sse.test.ts`: Chunk-split SSE parsing across partial UTF-8 boundaries, all 9 events, `429` pre-stream error, `AbortSignal` cleanup.
  - `tests/stores/chatStreamStore.test.ts`: Route-change abort isolation & `toolSteps`/`streamThinking` state resets.
  - `tests/components/chat/ChatPipeline.test.tsx`: `Enter` vs `Shift+Enter`, Composer `Thinking` toggle pill (`PATCH /settings`), `ThinkingAccordion` separate from response body + live tool steps, Stop Generating + empty `is_stopped` indicator, Sync fallback (`stream_responses=false`), `TelemetryCaption`.
  - Run `cd frontend && npx tsc --noEmit && npx vitest run && npm run build`.
- [x] **F2.1.V (Chrome DevTools Live Verification — Subtask 1):**
  - Against live backend + local `gemma4:e2b`:
    1. Toggle **Thinking** pill ON in Composer on `/chat`, send a reasoning prompt -> verify `0ms` auto-title updates sidebar, live `ThinkingAccordion` streams separately above the actual response, and `TelemetryCaption` renders on `done`.
    2. Start a second prompt and click **Stop Generating** mid-stream -> verify partial or `"Generation stopped"` state persists across reload.
    3. Switch conversations mid-stream -> verify stream aborts cleanly with 0 token bleed.
    4. Toggle `stream_responses = false` in Settings -> send a prompt -> verify skeleton + Sync `200` JSON turn, then restore `stream_responses = true` & `enable_thinking = false`.
    5. Capture desktop & mobile screenshots + `take_snapshot`; confirm 0 console errors.
- [x] **F2.1.U (User Manual Testing & UX Sign-Off Gate — Subtask 2):**
  - **PAUSE.** Present screenshots (Thinking card expanded vs collapsed above response, live streaming, stopped state, sync skeleton) and manual test steps. Ask user to evaluate the ChatGPT/Gemini **Thinking vs Response** separation and Composer ergonomics, and wait for sign-off before `F2.2`.

---

### Task F2.2 — Rich Content & Recommended Actions (`Markdown`, `CodeBlock`, `ImageBlock`, `ChartBlock`, `ChoiceChips`)
- [x] **F2.2.1 Implement `MarkdownRenderer.tsx` & `CodeBlock.tsx`**
  - `src/components/rich/MarkdownRenderer.tsx`: Uses `react-markdown` + `remark-gfm` + `rehype-highlight` + `rehype-sanitize`.
    - Customize `rehype-sanitize` schema to allow GFM tables/task-lists/code highlight classes (`hljs*`, `language-*`) and allow `img[src]` **only** for `https://`, `/assets/...`, and raster `data:image/(png|jpeg|webp);base64,...` (blocking `javascript:`, `http://`, `data:text/html`, `data:image/svg+xml`, and inline raw `<svg>`).
    - Wrap tables in horizontally scrollable MUI `TableContainer` (`Paper` bordered); style blockquotes and task checkboxes for Light/Dark modes; bridge Light/Dark `highlight.js` theme CSS (`src/theme/highlightTheme.css`).
  - `src/components/rich/CodeBlock.tsx`: Language header + **Copy Code** button (`navigator.clipboard.writeText` + `"Copied!"` state + `Snackbar`).
- [x] **F2.2.2 Implement `ImageBlock.tsx` (`DOMPurify` SVG + Safe `<img>` URLs)**
  - `src/components/rich/ImageBlock.tsx`: Consumes canonical `ImagePayload` (`{ svg?, url?, alt, caption? }`).
    - When `payload.svg` is present: sanitize with `DOMPurify.sanitize(payload.svg, { USE_PROFILES: { svg: true, svgFilters: false }, FORBID_TAGS: ["script", "foreignObject"], FORBID_ATTR: ["onerror", "onload", "onclick", "onmouseover"] })` and render responsively inside a themed card.
    - When `payload.url` is present: validate safe scheme (`https://`, `/assets/`, raster `data:image/(png|jpeg|webp)`) and render `<img src={payload.url} alt={payload.alt} />`, plus optional `payload.caption`.
- [x] **F2.2.3 Implement `ChartBlock.tsx` (Recharts)**
  - `src/components/rich/ChartBlock.tsx`: Consumes canonical `ChartPayload` (`{ chart_type: "bar"|"line"|"area"|"pie", title, x_key, series, data }`).
    - Renders `ResponsiveContainer` (`width="100%"`, `height={300}`) with themed axes/grid/Tooltip/Legend for `BarChart`, `LineChart`, `AreaChart`, and `PieChart` (`nameKey={x_key}`, `dataKey={series[0].key}`).
    - Malformed or empty payload falls back cleanly to a formatted JSON `CodeBlock`.
- [x] **F2.2.4 Implement `ChoiceChips.tsx` & Wire Rich Rendering into `MessageBubble.tsx`**
  - `src/components/rich/ChoiceChips.tsx`: Reads live stream `choices` or persisted `msg.rich_blocks` (`block.type === "choices"` -> `block.payload.items`), rendered in Zone 3 under a subtle *"Suggested next actions"* label.
    - Click immediately sends `chip.prompt`; **Shift+Click** populates the `Composer` input for editing; disabled while `isStreaming` / `isPending`.
  - Upgrade `MessageBubble.tsx` Zone 2 (`AssistantZoneLayout`, covering **both live streaming `StreamingAssistantBubble` as tokens arrive and persisted `MessageBubble`**) to render `MarkdownRenderer` + `ChartBlock` / `ImageBlock` cards (`rich_blocks` where `type === "chart" | "image"`). On SSE `done`, wait for/clear `chatStreamStore` live buffer cleanly as `["messages", id]` updates so fenced ```` ```chart ```` blocks stripped at backend finalization never render twice.
- [x] **F2.2.T (Automated Unit & Component Tests — Vitest + RTL):**
  - `tests/components/rich/MarkdownRenderer.test.tsx`: GFM table, task list, syntax-highlighted `CodeBlock` + Copy Code, unsafe `javascript:`/`data:image/svg+xml` image stripping vs safe `https://` image.
  - `tests/components/rich/ImageBlock.test.tsx`: `DOMPurify` strips `<script>`, `<foreignObject>`, `onload`/`onerror` while keeping safe SVG geometry; safe URL `<img>` + caption.
  - `tests/components/rich/ChartBlock.test.tsx`: `bar`, `line`, `area`, `pie` rendering + malformed fallback.
  - `tests/components/rich/ChoiceChips.test.tsx`: Click dispatches prompt; Shift+Click fills composer.
  - Run `cd frontend && npx tsc --noEmit && npx vitest run && npm run build`.
- [x] **F2.2.V (Chrome DevTools Live Verification — Subtask 1):**
  - Open seeded `"Platform Architecture & Rich Content Demo"` as `demo@example.com`:
    1. Verify GFM table, task checklist, Python `CodeBlock` + Copy Code, Recharts `ChartBlock`, inline SVG `ImageBlock`, and 3 `ChoiceChips` render cleanly in **both Dark & Light modes** (`1280x800` & `390x844`).
    2. Click a Choice Chip -> verify follow-up sends live; test Shift+Click filling composer.
    3. Prompt live `gemma4:e2b` for a table + chart (e.g., *"Compare FastAPI, Postgres, and Redis in a table and render a bar chart of sample latencies"*) -> verify live rich rendering.
    4. Capture desktop & mobile screenshots + `take_snapshot`; confirm 0 console errors.
- [x] **F2.2.U (User Manual Testing & UX Sign-Off Gate — Subtask 2):**
  - **PAUSE.** Present screenshots (Dark & Light rich demo, Recharts, SVG diagram, mobile table scroll, choice chips) and manual test checklist. Wait for explicit user UX sign-off before `F2.3`.

---

### Task F2.3 — Interactive Message Actions (`Edit & Resend`, `Regenerate`, `Feedback`, `Copy Message`, `Error Retry`)
- [x] **F2.3.1 Implement `MessageActions.tsx` (Copy, Regenerate & 👍/👎 Feedback)**
  - **Assistant messages:**
    - **Copy Message:** Copies raw `msg.content` Markdown + shows `"Message copied"` `Snackbar`.
    - **Regenerate:** Dispatches `POST .../messages/{msg.id}/regenerate/stream` (or sync `.../regenerate` when `stream_responses === false`), removing downstream turns in UI cleanly and streaming/loading the replacement reply.
    - **Feedback (👍 / 👎):** Calls `PATCH .../messages/{msg.id}/feedback` toggling `"up" | "down" | null`, highlighting active state and updating `["messages", conversationId]` cache.
  - **User messages:** **Copy** + **Edit & Resend** trigger.
- [x] **F2.3.2 Implement Inline Edit & Resend (`edit_message_id`) & Stream Error Retry**
  - Clicking **Edit & Resend** on a user message opens an inline multiline editor (`Save & Resend` / `Cancel`) pre-filled with `msg.content`.
  - Submitting dispatches `sendMessage` with `{ content: editedText, edit_message_id: msg.id }` (in active SSE or Sync mode), triggering backend `sequence >= target.sequence` truncation and fresh reply generation.
  - Disable Regenerate / Edit actions while `isStreaming` / `isPendingSync` to prevent race conditions.
  - On mid-stream `error` SSE event or sync failure, render a dismissible MUI `Alert` with a working **Retry** button.
- [x] **F2.3.T (Automated Unit & Component Tests — Vitest + RTL):**
  - `tests/components/chat/MessageActions.test.tsx`: Copy raw Markdown, Regenerate dispatch (SSE & sync), inline Edit & Resend (`edit_message_id` payload + Cancel), 👍/👎 toggle (`"up"` -> `null` -> `"down"`), and mid-stream error Retry.
  - Run `cd frontend && npx tsc --noEmit && npx vitest run && npm run build`.
- [x] **F2.3.V (Chrome DevTools Live Verification — Subtask 1):**
  - Against live backend + `gemma4:e2b`:
    1. Send 2 turns in a chat, then click **Edit & Resend** on Turn 1 -> verify Turn 2 truncates and Turn 1 regenerates cleanly.
    2. Click **Regenerate** on an assistant reply (test both SSE and Sync `stream_responses=false`).
    3. Toggle **👍 / 👎** feedback -> reload page -> verify persisted feedback highlight.
    4. Test **Copy Message** and verify `Snackbar`.
    5. Capture desktop & mobile screenshots + `take_snapshot`; confirm 0 console errors.
- [x] **F2.3.U (User Manual Testing & UX Sign-Off Gate — Subtask 2):**
  - **PAUSE.** Present screenshots (inline edit mode, regenerated response, feedback state) and manual test checklist. Wait for explicit user UX sign-off before Phase F3.
- [x] **F2.4 (Discovered During Work — Completed Spike: Steady Streaming Auto-Scroll & Chart Row Normalization):**
  - [x] Replaced per-token `scrollIntoView({ behavior: "smooth" })` in `src/components/chat/MessageList.tsx` with thresholded sticky-bottom instant scroll (`isNearBottomRef`, `SCROLL_BOTTOM_THRESHOLD_PX = 80`, `overflowAnchor: "none"`) so streaming code blocks/charts never jitter and users can scroll up freely while responses stream (`tests/components/chat/ThinkingAndComposer.test.tsx` + CDP verified).
  - [x] Added `normalizeChartPayload` in `src/components/rich/ChartBlock.tsx` to normalize minor local LLM row-key drift (`{ x_key, data }`) observed live with `gemma4:e2b` (`tests/components/rich/ChartBlock.test.tsx`).

---

## Phase F3 — Docker Packaging, CI & Submission Docs

### Task F3.1 — Frontend Dockerfile, Nginx SSE Proxy, Compose Integration & Containerized E2E
- [x] **F3.1.1 Create `frontend/Dockerfile`, `frontend/.dockerignore` & `frontend/nginx.conf`**
  - `frontend/Dockerfile`: Multi-stage `node:22-alpine` (`npm ci && npm run build`) -> `nginx:1.27-alpine` (recommended base tags) serving `dist/` with `nginx.conf`.
  - `frontend/nginx.conf`:
    - Serves SPA with `try_files $uri $uri/ /index.html;`.
    - Proxies `/api/` and `/health/` to `http://backend:8000` (**no trailing slash** on `proxy_pass http://backend:8000;` so `/api/...` and `/health/...` prefixes are preserved) with `proxy_http_version 1.1;`, `proxy_buffering off;`, `proxy_cache off;`, `proxy_read_timeout 300s;`, `chunked_transfer_encoding on;`, `proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;`, `proxy_set_header X-Real-IP $remote_addr;`, `proxy_set_header Host $host;`.
- [x] **F3.1.2 Wire `frontend` Service into Root `docker-compose.yml`**
  - Add `frontend` under `profiles: ["app"]` (`depends_on: backend: condition: service_healthy`), exposing `${FRONTEND_HOST_PORT:-3000}:80` with healthcheck on `http://127.0.0.1:80/`.
- [x] **F3.1.T (Container Build & Stack Health Gate):**
  - Run `cd frontend && npx tsc --noEmit && npx vitest run && npm run build`.
  - Build and boot full stack: `docker compose --profile app up --build -d` and verify `postgres`, `redis`, `backend`, and `frontend` containers are all healthy.
- [x] **F3.1.V (Chrome DevTools Live E2E Verification on `http://localhost:3000` — Subtask 1):**
  - Using `chrome-devtools` MCP against **`http://localhost:3000`** (Nginx -> Backend -> Postgres/Redis/Ollama):
    1. Walk through full E2E journey: Login -> Seeded Rich Demo -> Search/Filter -> Export `.md`/`.json` -> New Chat w/ Thinking ON (verify unbuffered SSE thinking + tool/token streaming through Nginx + `TelemetryCaption`) -> Stop Generating -> Edit & Resend -> Regenerate -> Feedback -> Logout.
    2. Capture polished desktop (`1280x800`) and mobile (`390x844`) screenshots saved to `docs/screenshots/` for `README.md`.
    3. Verify `list_console_messages` has **0 errors** and `/health/ready` returns `200`.
- [x] **F3.1.U (User Manual Testing & Full E2E Sign-Off Gate — Subtask 2):**
  - **PAUSE.** Present `http://localhost:3000`, final desktop & mobile screenshots, and E2E walkthrough checklist. Wait for explicit user sign-off before `F3.2`.

---

### Task F3.2 — CI Pipeline, Root `README.md`, `ARCHITECTURE.md` & Final Submission Polish
- [x] **F3.2.1 Create `.github/workflows/ci.yml`**
  - Backend job: Python 3.12 (`uv`), `ruff check app tests`, `pytest -m "not live_ollama" --cov=app --cov-fail-under=85`.
  - Frontend job: Node setup, `npm ci`, `npx tsc --noEmit`, `npx vitest run`, `npm run build`.
- [x] **F3.2.2 Author Root `README.md` & `ARCHITECTURE.md`**
  - `README.md`: Overview (`LumanChat`), architecture diagram, prerequisites (Docker, Node, `uv`, Ollama `gemma4:e2b` on RTX 2060 / `OLLAMA_HOST=0.0.0.0:11434`), quickstart (`docker compose --profile app up --build -d` + seed), env vars table, API summary, test commands, and embedded `docs/screenshots/` images.
  - `ARCHITECTURE.md`: 4-layer BE + FE state boundaries (`TanStack Query` vs `Zustand`), SSE vs sync trade-offs, RTX 2060 constraints, security decisions (Argon2id, JWT `jti` blocklist, `DOMPurify`, `rehype-sanitize`), **assumptions & known limitations**, and Phase 2 stretch roadmap.
- [x] **F3.2.3 Sync Checkboxes & `< 500` LOC Audit**
  - Update completed checkboxes in root `TASK.md` and `frontend/TASK.md`, and verify every source file in `backend/app/` and `frontend/src/` is `< 500` LOC.
- [x] **F3.2.T (Automated Full-Stack Gate):**
  - `cd backend && uv run ruff check app tests && uv run pytest -m "not live_ollama" --cov=app --cov-fail-under=85`
  - `cd frontend && npx tsc --noEmit && npx vitest run && npm run build`
- [x] **F3.2.V (Chrome DevTools Final Smoke Check — Subtask 1):**
  - Confirm `http://localhost:3000` renders cleanly (`take_snapshot` + `take_screenshot`), `/health/ready` returns `200`, and 0 console errors exist.
- [x] **F3.2.U (User Final Submission Sign-Off Gate — Subtask 2):**
  - **PAUSE.** Present `README.md`, `ARCHITECTURE.md`, `.github/workflows/ci.yml`, and full-stack verification summary for final submission sign-off.

---

## Phase F4 — Multimodal Image & PDF Chat UI (Post-MVP Feature Extension)

### Task F4.1 — Nginx Upload Limit, Attachment Contracts, Multipart API & `Composer` Attach / Drop / Paste
- [x] **F4.1.1 Update `frontend/nginx.conf` & TypeScript Contracts (`src/types/chat.ts`)**
  - Add `client_max_body_size 15m;` inside `location /api/` in `frontend/nginx.conf` so `10 MB` image/PDF multipart uploads do not hit Nginx's default `1 MB` `413` limit.
  - Add `AttachmentKind = "image" | "pdf"`, `AttachmentOut`, `AttachmentTextOut`, `DraftAttachment` in `src/types/chat.ts`; extend `SendMessageRequest` with `attachment_ids?: string[]` and `MessageOut` with `attachments?: AttachmentOut[]`.
- [x] **F4.1.2 Implement `apiUploadFile` (`src/api/client.ts`) & `src/api/attachments.ts`**
  - `apiUploadFile<T>(path, formData, signal?)`: Sends `FormData` with `Authorization: Bearer <token>` (without setting `Content-Type` so browser preserves multipart boundary) and shares `401` / `429` handling.
  - `src/api/attachments.ts`: `uploadAttachment(file, signal?)`, `deleteAttachment(id)`, `fetchAttachmentBlob(id)`, `fetchAttachmentText(id)`.
- [x] **F4.1.3 Build `AttachmentDraftStrip.tsx` & Wire `Composer.tsx` (Picker, Drag-Drop, Paste & Send)**
  - Add `AttachFileIcon` button (`accept="image/png,image/jpeg,image/webp,application/pdf"`), container drag-and-drop overlay, and clipboard `onPaste` image upload handling.
  - Render `AttachmentDraftStrip.tsx` above the composer input: image thumbnail preview (`URL.createObjectURL` revoked on remove/unmount), PDF chip (`filename · N pages`), `"Scanned / no selectable text"` warning badge when `is_scanned`, upload progress indicator, inline validation alert (`> 10 MB`, unsupported type, `> 4` files), and remove (`×`) calling `DELETE /api/v1/attachments/{id}`.
  - Disable Send while uploads are active; allow submitting when `draft.trim().length > 0 || uploadedAttachments.length > 0`.
- [x] **F4.1.T (Automated Unit & Component Tests — Vitest + RTL):**
  - `tests/api/attachments.test.ts` and `tests/components/chat/ComposerAttachments.test.tsx`: file picker upload, clipboard paste image, drag-and-drop, client-side size/count validation, remove draft attachment, attachment-only submit.

### Task F4.2 — Authenticated Message Attachment Previews, Lightbox, PDF Modal & Edit Retention
- [x] **F4.2.1 Build `AuthAttachmentImage.tsx`, `ImageLightboxDialog.tsx` & `PdfPreviewDialog.tsx`**
  - `AuthAttachmentImage.tsx`: Fetches `/api/v1/attachments/{id}/content` via `fetchAttachmentBlob` (with Bearer header), manages `ObjectURL` lifecycle cleanly, shows skeleton while loading, and opens `ImageLightboxDialog.tsx` on click.
  - `PdfPreviewDialog.tsx`: Triggered by clicking a PDF chip; loads `GET /api/v1/attachments/{id}/text` (showing page count, character count, scanned warning if empty, and scrollable extracted text) plus a `"Download PDF"` action via `fetchAttachmentBlob`.
- [x] **F4.2.2 Update `UserMessageBubble.tsx`, `useChatActions.ts`, `chatTurnExecutor.ts` & `ChatPage.tsx`**
  - Render `attachments` (`AuthAttachmentImage` thumbnails + PDF chips) inside `UserMessageBubble.tsx` (for both persisted messages and optimistic streaming user messages).
  - Pass `attachment_ids` through `useChatActions` -> `chatTurnExecutor` (`sendMessageSync` / `streamMessage`), clear draft attachments on send, and support retaining/removing/adding attachments during inline **Edit & Resend**.
- [x] **F4.2.T (Automated Unit & Component Tests — Vitest + RTL):**
  - `tests/components/chat/MessageAttachments.test.tsx`: authenticated Blob image rendering + lightbox open, PDF chip -> extracted text modal + download, optimistic attachment display during streaming, and Edit & Resend `attachment_ids` payload.
  - Run `cd frontend && npx tsc --noEmit && npx vitest run && npm run build`.

### Task F4.3 — Full-Stack Container Rebuild, Live CDP E2E Verification, User Sign-Off & Git Sync
- [x] **F4.3.T (Automated Full-Stack Gate):**
  - `cd backend && uv run ruff check app tests && uv run pytest -m "not live_ollama" --ignore=tests/integration/test_deployed_docker_api.py --cov=app --cov-report=term-missing --cov-fail-under=85`
  - `cd frontend && npx tsc --noEmit && npx vitest run && npm run build`
  - Rebuild & boot containers: `docker compose --profile app up --build -d` (verifying `uploads_data` volume & all 4 healthy containers).
- [x] **F4.3.V (Chrome DevTools Live E2E Verification on `http://localhost:3000` — Subtask 1):**
  - Upload a real PNG diagram/screenshot -> verify `POST /api/v1/attachments` (`201`), thumbnail preview, `gemma4:e2b` vision answer streaming through Nginx, lightbox zoom, and reload persistence.
  - Upload a multi-page PDF -> verify extracted page count, Q&A across Turn 1 & Turn 2, PDF text modal, Edit & Resend, Regenerate, `.md`/`.json` export, and `0` console errors.
  - Capture desktop & mobile screenshots in `docs/screenshots/qa/`.
- [ ] **F4.3.U (User Manual Testing, Sign-Off & Git Sync — Subtask 2):**
  - **PAUSE.** Present live `http://localhost:3000` verification, screenshots, and manual test checklist for user sign-off; upon approval, commit & push updates to `lumenchat-backend`, `lumenchat-frontend`, and `lumenchat-context`.
