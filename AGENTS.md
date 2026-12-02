# Project Coding Context & AI Agent Rules (`AGENTS.md`)

**Project:** Full-Stack ChatGPT Clone MVP (`ChatGPT-App-Cluster-Context-Engineering/`)  
**Sources:** `SRS/FullStack-Coding-Assignment-ChatGPT.pdf` & `SRS/John Perona_Python Fullstack.pdf`

All AI coding agents and contributors working in this repository MUST follow these rules in addition to global engineering standards:

---

## 1. Execution Order & Verification Gates
1. **Backend MVP E2E First (`Phase B1` -> `Phase B4`):** Complete, unit-test, and integration-test the entire backend before starting `frontend/`.
2. **Backend Coverage Gate (>= 85%):** Every backend phase MUST pass:
   ```bash
   pytest --cov=app --cov-report=term-missing --cov-fail-under=85
   ```
   Do not advance phases or start Frontend work with `< 85%` coverage.
3. **Frontend MVP E2E Second (`Phase F1` -> `Phase F3`):** Build React + TypeScript + MUI v6 against the verified backend APIs. Every FE task requires Vitest unit tests, browser **screenshots** verifying rendering, and **in-depth user verification** for complex interactive features.
4. **Scope Discipline:** Deliver **MVP + All Assignment Bonuses** cleanly first. Optional JD stretch items (Phase 2) are only added after MVP E2E passes and if time permits.

---

## 2. Python Code Style, Type Safety & Commenting Rules
- **Thorough Explanatory Comments:**
  - Every module MUST start with a concise module docstring explaining its architectural role and responsibilities.
  - Every public class, method, and function MUST have a clear docstring describing purpose, parameters, return values, and raised domain exceptions.
  - Add inline `# WHY:` / `# NOTE:` comments for all non-obvious logic (e.g., JWT `jti` revocation checks, Redis fail-open/in-memory fallback, RTX 2060 `num_ctx=4096`/`think=false` tuning, `MAX_TOOL_ITERATIONS` guardrails, self-healing JSON parsing, SSE abort/disconnect cleanup, SVG/Markdown image sanitization, and SQLAlchemy `user_id` ownership scoping).
  - Write comments so a reviewer or new engineer immediately understands *both* the architectural intent and subtle edge-case handling.
- **Explicit Type Hints:** All Python functions, methods, and Pydantic/SQLAlchemy structures must carry full static type annotations (`ruff` gated in CI; `mypy` advisory).
- **File Size & Modularity:** Keep every source file focused and strictly **< 500 lines of code**. Split cleanly when approaching ~350–400 LOC.
- **Strict 4-Layer Separation (`backend/app/`):**
  - `api/v1/endpoints/` — Thin HTTP routers & Pydantic validation only; **zero SQLAlchemy queries**.
  - `services/` — Business rules, orchestration, caching, SSE coordination; **no FastAPI `Request`/`Response` objects** (accept primitives/schemas/async cancel callbacks).
  - `repositories/` — Async SQLAlchemy 2.0 data access; every user-owned read/write MUST filter by `user_id`.
  - `models/` & `schemas/` — ORM entities separated from Pydantic v2 I/O schemas.

---

## 3. MVP Requirements & Architecture Checklist
- **Core Features:** Messaging, conversations, users, settings; RESTful API (`/api/v1/*`); Auth (Argon2id + PyJWT with `jti` revocation) & PostgreSQL persistence; real-time SSE streaming + non-streaming fallback + Stop Generating; rich content (**images via safe Markdown + `render_diagram` SVG blocks, tables, lists**); interactive **action buttons & choice menus**.
- **Backend Bonuses:** Two-tier caching (**Redis 7 + in-memory TTL/LRU fallback**), **Docker Compose**, **Alembic** async migrations + seed script.
- **Frontend Bonuses (Post-BE):** Charts & graphs (**Recharts**), code syntax highlighting + copy code/message, dark mode toggle, conversation search/filter, GFM Markdown rendering, conversation export (`.md`/`.json`).
- **High-Signal Production Engineering:** Sliding-window rate limiter (`X-RateLimit-*`), structured JSON logs + `X-Request-ID`, `/health/live` & `/health/ready`, and `token_usage` telemetry (`ttft_ms`, `tokens_per_sec`, `cache_status`).
- **Phase 2 Stretch ("If Time Permits"):** Multi-tenant `tenant_id`, context presets & domain-specific tools, multimodal vision upload, Redis Pub/Sub (`chat.events`), multi-branch `parent_message_id` history.

---

## 4. Local Environment & Hardware Notes
- **Local LLM:** Ollama `0.40.7` (`ollama-cuda`) running `gemma4:e2b` on **NVIDIA RTX 2060 (6 GB VRAM)**. Default `think=false`, `OLLAMA_NUM_CTX=4096`, `MAX_HISTORY_MESSAGES=16`, and `MockLLMProvider` for deterministic CI/unit/integration tests.
- **Python Runtime:** Pin Python `3.12` via `uv` locally and `python:3.12-slim` in Docker for consistent binary wheel parity (`asyncpg`, `pydantic-core`, `pwdlib[argon2]`, `PyJWT`).
- **Testing:** Mirror `app/` inside `backend/tests/unit/` and `backend/tests/integration/api/v1/`. Mock external network/Ollama calls in default test runs; gate live Ollama smoke tests behind `@pytest.mark.live_ollama`.
