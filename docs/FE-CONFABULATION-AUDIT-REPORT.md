# Frontend Planning Confabulation & Contract Alignment Report

**Date:** 2026-12-02  
**Audited Documents:**
- [frontend/PLANNING.md](../frontend/PLANNING.md)
- [frontend/TASK.md](../frontend/TASK.md)
- [PLANNING.md](../PLANNING.md) (Part B updates)
- [TASK.md](../TASK.md) (Part B updates)

**Ground-Truth References Verified Against:**
1. [SRS/FullStack-Coding-Assignment-ChatGPT.pdf](../SRS/FullStack-Coding-Assignment-ChatGPT.pdf)
2. [docs/HLD-FRONTEND.md](./HLD-FRONTEND.md) & [docs/HLD-BACKEND.md](./HLD-BACKEND.md)
3. [AGENTS.md](../AGENTS.md)
4. Live Backend Implementation: `backend/app/schemas/*.py`, `backend/app/api/v1/endpoints/*.py`, `backend/app/api/health.py`, `backend/app/core/{config,dependencies,exceptions,rate_limiter}.py`, `backend/app/services/{chat_stream_service,chat_turn_runner,chat_helpers,export_service}.py`, `backend/app/llm/{ollama_provider,tool_parser}.py`, `backend/app/db/seed.py`, and `docker-compose.yml`
5. Explicit User Instructions & Clarifications (`LumanChat` branding, `"Fill Demo Account"` helper, Charcoal Light/Dark palette + teal/indigo accents, per-task Chrome DevTools + manual sign-off gates, ChatGPT/Gemini separate Thinking vs. Response UX, and task rearrangement approval)

---

## 1. Executive Verdict

- **Overall Alignment:** **HIGH (No Blockers against BE contracts; 1 Medium schema-persistence over-claim, 4 Important integration edge-case gaps, and 2 Minor chosen-detail labels).**
- Every REST endpoint path, HTTP status code, Pydantic request/response DTO, 9-event typed SSE schema, `RichBlock` union (`chart`, `image`, `choices`), CORS exposure list, and seeded demo credential (`demo@example.com` / `DemoPass123!`) in `frontend/PLANNING.md` and `frontend/TASK.md` matches the live backend code.
- However, auditing line-by-line against the actual backend code surfaced **one real confabulation around persisted Thinking metadata** (`C1` below) and **four technical edge cases (`G1`–`G4`)** that could trip up an autonomous task-specific agent if left unclarified.

---

## 2. Grounded Traceability Check (Verified Clean)

| Planned FE Feature / Detail | Ground-Truth Source | Verification Status |
| :--- | :--- | :--- |
| `LumanChat` branding, `"Fill Demo Account"` (`demo@example.com` / `DemoPass123!`), Charcoal palette + `Enter`/`Shift+Enter` | User prompts + `backend/app/db/seed.py#L24-L27` | **Grounded** |
| React 18, TS (`strict: true`), Vite, React Router v6, MUI v6, TanStack Query v5, Zustand, Recharts, `react-markdown`, `remark-gfm`, `rehype-highlight`, `rehype-sanitize`, `dompurify`, Vitest + RTL | `docs/HLD-FRONTEND.md#L12-L22` | **Grounded** |
| `401` `/auth/login` & `/auth/register` exemption, ordered logout (`POST /logout` -> `clearToken` -> `queryClient.clear()`), `/api` + `/health` proxy | `docs/HLD-FRONTEND.md#L46-L58` | **Grounded** |
| Date-grouped sidebar (`Pinned`, `Today`, `Yesterday`, `Previous 7 Days`, `Older`), `q`/`from`/`to` filters, `.md`/`.json` Blob export, `404` state, `SettingsDialog` w/ `"Mock LLM"` badge | `docs/HLD-FRONTEND.md#L61-L68`, `backend/app/api/v1/endpoints/conversations.py#L33-L135`, `models.py#L16-L40` | **Grounded** |
| 9-event SSE protocol (`meta`, `thinking`, `token`, `tool_call`, `tool_result`, `rich_block`, `choices`, `done`, `error`) + Sync fallback (`POST .../messages`, `POST .../regenerate`) | `backend/app/schemas/sse.py#L19-L103`, `backend/app/api/v1/endpoints/messages.py#L89-L192` | **Grounded** |
| `ChartPayload`, `ImagePayload` (`svg` + `https://`/`/assets/`/`data:image/(png\|jpeg\|webp)`), `ChoicesBlock` (`items`), `edit_message_id` truncation | `backend/app/schemas/rich_block.py#L23-L153`, `backend/app/services/chat_stream_service.py#L180-L201` | **Grounded** |
| Per-task Chrome DevTools verification + User manual sign-off pause gates | User prompt + `AGENTS.md#L17` | **Grounded** |

---

## 3. Identified Confabulations & Extrapolations

| ID | Severity | Claim in FE Plan | Ground-Truth Reality | Action Required |
| :--- | :--- | :--- | :--- | :--- |
| **C1** | **Medium** | `frontend/PLANNING.md` (Section 2, Zone 1) & `frontend/TASK.md` (`F2.1.3`) describe `ThinkingAccordion` showing *"Thought for X.Xs · N actions"* and state *"Also renders for persisted `msg.thinking` on reload."* | Verified in `backend/app/schemas/message.py#L23-L39` and `backend/app/services/chat_stream_service.py#L318-L328`: `MessageOut` persists **only** `thinking: str \| null`, `rich_blocks`, `is_stopped`, and `token_usage`. **Neither `thinking_duration_ms` nor `tool_steps` (`tool_call`/`tool_result`) are persisted in PostgreSQL** (`role == "tool"` rows are filtered out by `MessageRepository`). Moreover, Sync mode (`stream_responses=false`) never emits `tool_call`/`tool_result` or thinking timing to the client. | Clarify in `frontend/PLANNING.md` & `frontend/TASK.md` (`F2.1.3`): live `X.Xs` timer & tool-step pills apply to **active/in-session SSE turns** (optionally cached in `chatStreamStore` by `message_id` for the current tab), whereas **persisted DB messages on reload or Sync replies** fall back cleanly to `"Thought process"` + `msg.thinking` + `msg.rich_blocks`. |
| **C2** | **Minor** | Exact Charcoal/Teal/Indigo hex codes (`#0f1117`, `#171717`, `#212121`, `#ececf1`, `#10a37f`, `#6366f1`), `4` starter prompt cards, and Docker image tags (`node:22-alpine`, `nginx:1.27-alpine`). | Neither SRS nor `HLD-FRONTEND.md` specifies exact hex values, starter card count, or Docker image patch versions (only MUI v6 Light/Dark theme + Charcoal palette selected in `ask_question` A3 + Nginx container). | Mark these explicitly as **recommended implementation defaults** (not fixed SRS/HLD constraints) so agents/users know they can tune them freely during UX sign-off. |
| **C3** | **Minor** | `frontend/TASK.md` (`F1.1.1`) adds `highlight.js` directly to `package.json` dependencies. | `HLD-FRONTEND.md#L20` lists `rehype-highlight` (which already depends on `lowlight`/`highlight.js`). Adding `highlight.js` directly is only needed to import `highlight.js/styles/*.css` cleanly under strict package managers. | Acceptable engineering choice—note why (`CSS theme stylesheet import`) so it isn't mistaken for an unused dep. |

---

## 4. Contract Edge-Case Gaps Found During Audit (Important for Task Agents)

1. **G1 — `429` `Retry-After` (Delta Seconds) vs. `X-RateLimit-Reset` (UTC Epoch Timestamp):**
   - **Backend Reality (`backend/app/core/rate_limiter.py#L46-L58`, `dependencies.py#L301-L305`):** `Retry-After` is delta seconds (e.g., `"42"`), whereas `X-RateLimit-Reset` is a **UTC epoch timestamp in seconds** (e.g., `"1764662400"`).
   - **Current FE Task Text (`F1.1.4`):** Says *"Reads `Retry-After` / `X-RateLimit-Reset` + `detail`"* without distinguishing their units. If an agent treats `X-RateLimit-Reset` as delta seconds, the UI countdown would display ~55 years.
   - **Fix:** Specify in `F1.1.4`: prefer `Retry-After` (seconds), and only derive seconds from `X-RateLimit-Reset` via `Math.max(1, resetEpochSec - Math.floor(Date.now() / 1000))`.

2. **G2 — Live Streaming Fenced ```` ```chart ```` Deduplication & Transition:**
   - **Backend Reality (`backend/app/services/chat_turn_runner.py#L301-L305`, `chat_helpers.py#L161-L166`):** When the LLM emits a fenced ```` ```chart ```` block in Markdown text rather than calling `render_chart`, raw ```` ```chart ... ``` ```` tokens stream through `event: token`, and at turn completion the backend extracts valid charts, emits `event: rich_block`, strips the fenced chart from persisted `content`, and emits `event: done`.
   - **Current FE Task Text (`F2.1`/`F2.2`):** `frontend/PLANNING.md` mentions this, but `frontend/TASK.md` (`F2.2.4`) doesn't explicitly warn about duplicate rendering if both `streamContent` and `richBlocks` are shown right before `done` query invalidation settles.
   - **Fix:** Note in `F2.2.4` that `done` clears `chatStreamStore` buffer once `["messages", id]` refetches/updates, or `MessageBubble` suppresses duplicate `richBlocks` by switching cleanly to persisted `MessageOut` on `done`.

3. **G3 — Nginx `proxy_pass` Trailing-Slash Hazard & `package-lock.json` Requirement (`F3.1.1`):**
   - **Current FE Task Text (`F3.1.1`):** States *"Proxies `/api/` and `/health/` to `http://backend:8000`"* and `npm ci && npm run build`.
   - **Risk:**
     1. Writing `proxy_pass http://backend:8000/;` (with a trailing `/`) causes Nginx to strip `/api/` or `/health/`, causing `404` on FastAPI. It **must** be `proxy_pass http://backend:8000;` (no trailing slash).
     2. Running `npm ci` inside `frontend/Dockerfile` fails if `package-lock.json` was not generated and committed in `F1.1.1`.
   - **Fix:** Explicitly warn in `F1.1.1` to commit `package-lock.json` and in `F3.1.1` to omit the trailing slash on `proxy_pass http://backend:8000;`.

4. **G4 — `/chat` -> `/chat/:newId` Creation Transition vs. Route-Change Abort (`F2.1.2`):**
   - **Current FE Task Text (`F2.1.2`):** States *"Navigating to a different `conversationId` aborts any active stream and resets live buffers"*.
   - **Risk:** When submitting the first prompt from `/chat` (where `conversationId` is `undefined`), `useChatActions` creates a conversation (`POST /api/v1/conversations`), gets `newId`, navigates to `/chat/:newId`, and begins streaming. A naive `useEffect` that aborts on any route param change or unmount could cancel the brand-new stream if `activeConversationId` is not set to `newId` prior to navigation (or if `useEffect` aborts when `activeConversationId === newId`).
   - **Fix:** Specify in `F2.1.2` that route-change cleanup aborts only when `isStreaming && activeConversationId !== null && activeConversationId !== nextConversationId`.

5. **G5 — Root `PLANNING.md` Section 2 Folder Tree Drift (Trivial):**
   - Root [PLANNING.md](../PLANNING.md#L95-L99) still shows a minimal `frontend/` stub tree (`package.json`, `Dockerfile`, `src/`), whereas [frontend/PLANNING.md](../frontend/PLANNING.md#L69-L118) holds the authoritative full `frontend/` tree (including `PLANNING.md`, `TASK.md`, `nginx.conf`, `tests/`). Harmless, just cross-referenced.

---

## 5. Recommended Remediation (Applied)

- **Status:** **Resolved (2026-12-02)** — Applied clarifications `C1`–`C3` and `G1`–`G4` to [frontend/PLANNING.md](../frontend/PLANNING.md) and [frontend/TASK.md](../frontend/TASK.md) so autonomous Phase `F1`–`F3` task agents have exact contract alignment.
