# LumenChat — Context Engineering & Agentic SDLC Archive

This repository preserves the **spec-driven context engineering, planning, verification audits, and testing harness** behind **LumenChat** ([lumenchat-backend](https://github.com/Aniket1995/lumenchat-backend) & [lumenchat-frontend](https://github.com/Aniket1995/lumenchat-frontend)).

Structured for transparent technical walkthroughs alongside the assignment submission.

---

## Repository Contents

| Directory / File | Purpose |
|---|---|
| `AGENTS.md` | Agent guardrails: 4-layer architecture, `<500` LOC file cap, local RTX 2060 6 GB VRAM bounds (`OLLAMA_NUM_CTX=4096`, `MAX_HISTORY_MESSAGES=16`), and verification standards |
| `PLANNING.md`, `TASK.md` | Top-level architecture roadmap and tracked full-stack delivery milestones |
| `docs/` | High-Level Designs (`HLD-BACKEND.md`, `HLD-FRONTEND.md`), `CONFABULATION-AUDIT-REPORT.md`, `HLD-ALIGNMENT-VERIFICATION-REPORT.md`, `INTEGRATION-TEST-REPORT.md`, and `PHASE-B4-REVIEW-REPORT.md` |
| `backend-context/` | Backend implementation planning/tasks (`PLANNING.md`, `TASK.md`), live integration test plans (`INTEGRATION_*`), and Postman/Newman live verification plans (`NEWMAN_SUIT_*`) |
| `platform/` | Orchestration (`docker-compose.yml`), deployment/verification scripts (`scripts/`), and FE-critical Postman/Newman suite (`newman/` excluding `node_modules/` and raw JSON reports) |
| `verification-evidence/` | Latest passing live-Ollama + PostgreSQL + mid-stream TCP-abort + Docker-log correlation scorecard (`verification-summary.md`) |
| `SRS/` | Original assignment requirements and role expectations |

---

## Key Engineering Highlights Documented Here

1. **Contract-First HLDs Before Code:** Defined exact PostgreSQL schema, 9-event SSE framing, canonical `rich_blocks` (`chart`, `image`, `choices`), Redis keyspaces, and FE state contracts before implementation.
2. **Real Live-Server Verification (Zero Mock-Only Blind Spots):**
   - Paired pytest (`269` unit/integration + `4` live Docker API tests) with a `67`-request (`87`-execution, `264`-assertion) Newman suite, out-of-band PostgreSQL integrity SQL checks, genuine mid-stream TCP socket abort verification (`is_stopped=true`), and `100%` `X-Request-ID` structured JSON Docker log correlation.
3. **Production Bug Caught by Live Suite & Fixed:**
   - Live TCP abort testing uncovered an `8ms` FastAPI post-`yield` transaction commit race (`POST /conversations -> 201` followed immediately by `404 Conversation not found` on `/messages/stream`). Resolved cleanly across all write services via shared `maybe_commit` before cache invalidation/DTO return, with regression tests added.
