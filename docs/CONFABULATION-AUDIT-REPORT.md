# Confabulation & Requirements Traceability Audit Report

**Date:** 2026-12-01  
**Audited Documents:** `PLANNING.md`, `TASK.md`, `AGENTS.md`, `docs/HLD-BACKEND.md`, `docs/HLD-FRONTEND.md`  
**Ground-Truth Inputs:**
1. `SRS/FullStack-Coding-Assignment-ChatGPT.pdf` (48-hour Homework Assignment)
2. `SRS/John Perona_Python Fullstack.pdf` / `.docx` (Role Job Description)
3. User prompts (Ollama `gemma4:e2b` on RTX 2060, BE-first E2E, `>= 85%` BE coverage, FE screenshots + user verification, Python commenting rules)

---

## 1. Executive Verdict

The core architecture (FastAPI + PostgreSQL + Redis + React + Material UI + Docker Compose + SSE streaming) **accurately covers every mandatory and bonus requirement** in the assignment.  
However, the current planning docs contain **several unrequested extrapolations ("confabulations")**, **one real requirement gap (assistant-generated images)**, **one unverified model claim (`gemma4:e4b`)**, and **scope bloat risk** against the **48-hour** timeline.

---

## 2. Requirements Traceability (Grounded vs. Extrapolated)

### A. Directly Required by Assignment PDF (`FullStack-Coding-Assignment-ChatGPT.pdf`)
| Requirement in PDF | Status in Current Plan | Notes |
| :--- | :--- | :--- |
| Conversational chatbot (messaging, conversations, users, settings) | **Covered** | `users`, `user_settings`, `conversations`, `messages` |
| RESTful API for chat operations | **Covered** | `/api/v1/*` |
| Auth & persistence | **Covered** | Argon2id + PyJWT + PostgreSQL |
| Message streaming | **Covered** | Typed SSE (`/messages/stream`) + Abort |
| Rich content (**images, tables, lists**) | **Partial Gap** | Tables/lists covered; **assistant image rendering source is unspecified** (only user vision upload was designed) |
| Action buttons or choice menus | **Covered (Over-engineered)** | Implemented via LLM `present_choices` tool + fallback, though simple UI actions + structured menus also suffice |
| React + state management + **Material UI theming** | **Covered (FE Phase)** | Exact versions/libs (`MUI v6`, `TanStack Query`, `Zustand`) are our choices |
| **BE Bonuses:** Redis/in-memory cache, Docker, DB migrations | **Covered** | Redis + in-memory fallback, Docker Compose, Alembic |
| **FE Bonuses:** Charts/graphs, code syntax highlighting, dark mode, search/filter, copy message, Markdown, export | **Covered (FE Phase)** | All 7 bonuses included |
| **Docs & Eval:** `README`, env vars, architecture/decisions, assumptions/limitations, coding agent usage | **Covered** | Planned for submission + `AGENTS.md` |

### B. Grounded in User Prompts (Not in PDFs)
- Local **Ollama `gemma4:e2b`** on **NVIDIA RTX 2060 (6 GB VRAM)** (`ollama-cuda` `0.40.7` verified at `3082 MiB` VRAM, `110.31 tok/s`, `default_num_ctx=4096`).
- **Backend E2E first**, unit + integration tests with **`>= 85%` coverage**, then **Frontend E2E** with **screenshots** and **user verification** for complex flows.
- Thorough Python docstrings/comments + `AGENTS.md`.

---

## 3. Identified Confabulations & Unrequested Extrapolations

These items were **invented or extrapolated** during planning without being requested in either SRS PDF:

| Item in Current Docs | Where It Appears | Why It Is Confabulated / Extrapolated | Recommendation |
| :--- | :--- | :--- | :--- |
| **"Blue Yonder" & "Supply Chain Copilot" tools** (`get_inventory_health`, `get_demand_forecast`, `analyze_shipment_delays`) | `PLANNING.md`, `TASK.md`, `HLD-BACKEND.md` | **Neither PDF mentions "Blue Yonder" or "Supply Chain".** Inferred solely from parent directory name `Blue-Yonder/`. | **Remove or make strictly optional** at the very end; replace with generic/useful ChatGPT tools (or keep core chat clean). |
| **Context Engineering Presets** (`general`, `supply_chain_copilot`, `code_reviewer`, `sql_helper`) | `PLANNING.md`, `TASK.md`, `HLD-BACKEND.md` | Not requested in assignment or JD; `user_settings.system_prompt` already covers custom prompts. | Optional minor feature, or simplify to user-editable system prompt + starter suggestions. |
| **Multimodal Vision Upload** | `PLANNING.md`, `TASK.md`, `HLD-BACKEND.md` | JD mentions *"familiarity with NLP, computer vision, and LLMs"* as a candidate skill, **not** as an assignment feature. | Keep out of core BE/FE critical path unless explicitly desired as a stretch goal. |
| **Collapsible Thinking & Tool Trace Inspector + Telemetry Pill (`ttft_ms`, `tokens_per_sec`)** | `PLANNING.md`, `TASK.md`, `HLD-BACKEND.md` | Extrapolated from `gemma4` internals & JD *"performance optimization"*; not requested in either PDF. | Telemetry (`token_usage`) is cheap in BE; UI accordion/pill is optional stretch. |
| **Sliding-Window Rate Limiter (`X-RateLimit-*`) & Redis Pub/Sub (`chat.events`)** | `PLANNING.md`, `TASK.md`, `HLD-BACKEND.md` | JD mentions `Redis` & `event-driven architecture (Kafka, Redis)` in their prod environment, not in the 48h assignment. | Keep simple or defer to optional Phase B4 if time permits. |
| **Multi-Tenant `tenant_id` Column & Edit-Message Tree (`parent_message_id`)** | `HLD-BACKEND.md`, `TASK.md` | `tenant_id` was extrapolated from JD's *"multi-tenant Microservices"*; `parent_message_id` branching is beyond basic CRUD. | `user_id` isolation is sufficient for a ChatGPT clone; simple edit-and-resend (truncate/replace or new message) avoids tree complexity. |
| **Specific Unmandated Libraries** (`PostgreSQL 16`, `MUI v6`, `TanStack Query v5`, `Zustand`, `Recharts`, `pwdlib`, `PyJWT`, `Alembic`, `httpx`, `ruff`, `mypy`) | `PLANNING.md`, `HLD-BACKEND.md`, `HLD-FRONTEND.md` | Valid engineering selections, **not** mandated by the PDFs (except FastAPI, Python, React, Material UI, Redis, Docker). | Acceptable choices—just label them clearly as **chosen stack**, not SRS mandates. |

---

## 4. Technical Contradictions, Gaps & Unverified Claims

1. **Unverified Model Claim (`gemma4:e4b`):**
   - `gemma4:e4b` (`6.6 GB` on disk) exists in `ollama list`, **but was never benchmarked or tested on the 6 GB RTX 2060** (only `gemma4:e2b` was verified at `3082 MiB` VRAM). Planning docs should not assume `e4b` runs at `100% GPU` without testing it first.
2. **Context Size Contradiction (`8192` vs `4096`):**
   - `PLANNING.md` / `HLD-BACKEND.md` reference `num_ctx=4096–8192`, while actual Ollama logs on RTX 2060 reported `default_num_ctx=4096`. Standardize on `4096` default (configurable via env).
3. **Missing Assistant-Image Display Mechanism (Real Assignment Gap):**
   - Assignment explicitly requires *"Display rich content (**images**, tables, lists etc)"*. Our `HLD-BACKEND.md` defines `"type": "image"` in `rich_blocks`, but **never specifies how an assistant response produces an image** (e.g., rendering Markdown `![alt](url)` with safe URL sanitization, inline SVG/diagram rendering, or curated static/API image blocks).
4. **Python Version Mismatch Risk (`3.14.8` host vs `3.12+` docs):**
   - Host runs Python `3.14.8` (with `uv` installed; no system `pip`/`pytest`/`ruff`), whereas `HLD-BACKEND.md` states `Python 3.12+`. Pin `python:3.12-slim` (or `3.13-slim`) in Docker and verify `uv` venv package wheel support (`asyncpg`, `pydantic-core`, `argon2-cffi`) before coding.
5. **48-Hour Timeline Risk:**
   - Combining Core + all 10 Bonuses + 6 unrequested JD extras + 85% BE coverage + FE screenshots/audits significantly inflates effort beyond a 48-hour assignment scope.
6. **JD Technologies Intentionally Omitted:**
   - JD lists `Node JS`, `Kafka`, `Elasticsearch`, `Kubernetes`, `Azure (AKS, Event Hub, Azure AD, Azure Foundry)`, and `GraphQL`. None are needed for the homework assignment, and omitting them is appropriate—just document why in `ARCHITECTURE.md` ("What we would expand if given more time").

---

## 5. Recommended Cleanup Before Phase B1

1. **Trim or Clearly Mark Optional Scope:** Separate **Assignment Core + Bonuses** (Must Build) from **Optional JD Extras** (Supply Chain tools, Presets, `tenant_id`, Vision, Pub/Sub, Rate Limiter) so Phase B1–B3 stay lean, fast, and clean.
2. **Fix the Assistant-Image Gap:** Explicitly support safe Markdown image rendering + structured `image` rich-block rendering (and/or inline SVG/chart previews) so the assignment's *"images, tables, lists"* requirement is genuinely satisfied.
3. **Remove Unverified `gemma4:e4b` Assumptions:** Target verified `gemma4:e2b` (`default_num_ctx=4096`) and discover other installed models dynamically via `/api/tags`.
4. **Pin Python Runtime:** Confirm `uv` virtual environment works with `pwdlib[argon2]`, `PyJWT`, `sqlalchemy`, `asyncpg`, and `fastapi` on local Python `3.14.8` (or use `uv python install 3.12` for clean wheel parity with Docker).
