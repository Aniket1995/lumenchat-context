# LumenChat Architecture Diagrams

Code-verified architecture, database, sequence, state, and error-recovery diagrams for **LumenChat** (Backend & Frontend).  
Each diagram is provided as both a GitHub-renderable **Draw.io editable SVG** (`*.drawio.svg`) and a **Mermaid source** (`*.mmd` for `Arrange -> Insert -> Advanced -> Mermaid...` in draw.io).

## Quick Index

| ID | Category | Diagram | Rendered SVG | Mermaid Source |
| :--- | :--- | :--- | :--- | :--- |
| **B1** | Backend | Topology, Containers & 4-Layer FastAPI Separation | [View SVG](./B1-backend-topology.mmd.drawio.svg) | [Source](./B1-backend-topology.mmd) |
| **B2** | Backend | PostgreSQL 16 Database Schema & Alembic Indexes | [View SVG](./B2-database-schema-er.mmd.drawio.svg) | [Source](./B2-database-schema-er.mmd) |
| **B3** | Backend | Auth, Sliding-Window Rate Limiting & Fail-Open Cache | [View SVG](./B3-auth-and-cache-sequence.drawio.svg) | [Source](./B3-auth-and-cache-sequence.mmd) |
| **B4** | Backend | Multimodal Attachments, Bounded Tool Loop & SSE Streaming | [View SVG](./B4-multimodal-streaming-sequence.mmd.drawio.svg) | [Source](./B4-multimodal-streaming-sequence.mmd) |
| **B5** | Backend | Edit & Resend, Regenerate, Delete Cleanup & Export | [View SVG](./B5-edit-regenerate-cleanup-activity.drawio.svg) | [Source](./B5-edit-regenerate-cleanup-activity.mmd) |
| **F1** | Frontend | React Router v6, AppShell & Component Hierarchy | [View SVG](./F1-ui-component-hierarchy.mmd.drawio.svg) | [Source](./F1-ui-component-hierarchy.mmd) |
| **F2** | Frontend | TanStack Query, Zustand Stores & Turn Orchestrator State Flow | [View SVG](./F2-state-management-flow.drawio.svg) | [Source](./F2-state-management-flow.mmd) |
| **F3** | Frontend | Upload Drafts, SSE vs Sync Streaming & Authenticated Blob Previews | [View SVG](./F3-upload-streaming-blob-sequence.drawio.svg) | [Source](./F3-upload-streaming-blob-sequence.mmd) |
| **F4** | Frontend | HTTP 401/429 Handling, Snapshot Rollback & Abort Lifecycle | [View SVG](./F4-error-recovery-lifecycle.drawio.svg) | [Source](./F4-error-recovery-lifecycle.mmd) |

---

## Backend (`BE`) Diagrams

### B1 — Backend Topology & 4-Layer Architecture
Docker containers (`frontend`, `backend`, `postgres`, `redis`), `uploads_data` volume, host Ollama (`gemma4:e2b`), ASGI middleware stack (`CORSMiddleware`, pure-ASGI `RequestIDMiddleware`), route-level `SlidingWindowRateLimiter`, `CacheService` (Redis + `TTLCache`), and 4-layer FastAPI separation.

> [Open full-size SVG](./B1-backend-topology.mmd.drawio.svg) · [Mermaid source](./B1-backend-topology.mmd)

![B1 Backend Topology](./B1-backend-topology.mmd.drawio.svg)

---

### B2 — PostgreSQL 16 Database Schema (ER Diagram)
Tables (`users`, `user_settings`, `conversations`, `messages`, `attachments`), `ON DELETE CASCADE` relationships, `BIGINT Identity()` monotonic `sequence`, `clock_timestamp()`, and Alembic `0001`–`0003` indexes (`pg_trgm`, partial & covering indexes).

> [Open full-size SVG](./B2-database-schema-er.mmd.drawio.svg) · [Mermaid source](./B2-database-schema-er.mmd)

![B2 Database Schema](./B2-database-schema-er.mmd.drawio.svg)

---

### B3 — Auth, Rate Limiting & Fail-Open Cache Sequence
IP-scoped `SlidingWindowRateLimiter` (`v1:ratelimit:*` Redis ZSET with in-memory `deque` fallback), Argon2id login + HS256 JWT issuance, dual-tier `jti` blocklist revocation (`v1:jwt:blacklist:{jti}`), and fail-open Redis -> `TTLCache` cache-aside reads.

> [Open full-size SVG](./B3-auth-and-cache-sequence.drawio.svg) · [Mermaid source](./B3-auth-and-cache-sequence.mmd)

![B3 Auth and Cache Sequence](./B3-auth-and-cache-sequence.drawio.svg)

---

### B4 — Multimodal Attachments, Bounded Tool Loop & SSE Streaming
Magic-byte upload validation (`Pillow`, `pypdf`), `build_llm_history()` (bounded PDF context + `<=1024px` vision resizing), local `execute_tool()` (`render_chart`, `render_diagram`, `present_choices`) inside `MAX_TOOL_ITERATIONS=3`, optional chart recovery, 9-event SSE stream, and disconnect/cancellation `is_stopped=true` persistence.

> [Open full-size SVG](./B4-multimodal-streaming-sequence.mmd.drawio.svg) · [Mermaid source](./B4-multimodal-streaming-sequence.mmd)

![B4 Multimodal Streaming Sequence](./B4-multimodal-streaming-sequence.mmd.drawio.svg)

---

### B5 — Edit & Resend, Regenerate, Delete Cleanup & Export
Sequence-based suffix truncation with attachment retention (`Edit & Resend`), `Regenerate`, SSE vs. Sync DB commit & post-commit disk cleanup order, `DELETE` conversation storage cleanup, and `.md`/`.json` export formatting.

> [Open full-size SVG](./B5-edit-regenerate-cleanup-activity.drawio.svg) · [Mermaid source](./B5-edit-regenerate-cleanup-activity.mmd)

![B5 Edit Regenerate Cleanup Activity](./B5-edit-regenerate-cleanup-activity.drawio.svg)

---

## Frontend (`FE`) Diagrams

### F1 — UI Component Hierarchy
React Router v6 routes, `ProtectedRoute` hydration gate, `AppShell` (`TopBar`, `Sidebar`, `SettingsDialog`), `ChatPage` empty/loading/error/thread states, `MessageList`, 3-zone assistant layout, `UserMessageBubble` modals (`ImageLightboxDialog`, `PdfPreviewDialog`), rich renderers, and `Composer`.

> [Open full-size SVG](./F1-ui-component-hierarchy.mmd.drawio.svg) · [Mermaid source](./F1-ui-component-hierarchy.mmd)

![F1 UI Component Hierarchy](./F1-ui-component-hierarchy.mmd.drawio.svg)

---

### F2 — State Management & Data Flow
Separation across TanStack Query server caches, Zustand auth/UI stores (`useAuthStore`, `useUiStore`), turn orchestrator hooks (`useChatActions`, `executeChatTurn`), Zustand transient streaming buffers (`useChatStreamStore`), and ephemeral component/hook state (`useDraftAttachments`, `AuthAttachmentImage`, `PdfPreviewDialog`).

> [Open full-size SVG](./F2-state-management-flow.drawio.svg) · [Mermaid source](./F2-state-management-flow.mmd)

![F2 State Management Flow](./F2-state-management-flow.drawio.svg)

---

### F3 — Upload, SSE vs Sync Streaming & Authenticated Blob Previews
Multipart attachment upload + optimistic `AttachmentDraftStrip`, SSE (`apiStreamFetch` + `readSSEStream`) vs. Sync (`sendMessageSync`) execution, and authenticated `/content` Blob image previews (`ImageLightboxDialog`) vs. on-click PDF `/text` preview & download (`PdfPreviewDialog`).

> [Open full-size SVG](./F3-upload-streaming-blob-sequence.drawio.svg) · [Mermaid source](./F3-upload-streaming-blob-sequence.mmd)

![F3 Upload Streaming Blob Sequence](./F3-upload-streaming-blob-sequence.drawio.svg)

---

### F4 — Error Recovery, Rollback & Abort Lifecycle
Centralized `executeFetch` handling of `401` session teardown vs. auth-form exemption, `429` cooldown banners, `readSSEStream` `event: error` handling, pre-stream/sync snapshot rollback vs. mid-stream cache invalidation, `Retry`, `AbortController` cancellation, and `DOMPurify` / `rehype-sanitize` safety.

> [Open full-size SVG](./F4-error-recovery-lifecycle.drawio.svg) · [Mermaid source](./F4-error-recovery-lifecycle.mmd)

![F4 Error Recovery Lifecycle](./F4-error-recovery-lifecycle.drawio.svg)
