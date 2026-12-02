# Phase B4 & Backend MVP Verification Report

**Date:** 2026-12-02  
**Scope:** Backend Phase B4 (`B4.1`, `B4.2`, `B4.3`) and full Backend MVP guardrails (`AGENTS.md`, `PLANNING.md`, `TASK.md`, `backend/PLANNING.md`, `backend/TASK.md`, `docs/HLD-BACKEND.md`).  
**Status:** **PASS (Backend MVP Complete; Docker-to-Host Ollama Note on Linux)**

---

## 1. Task-by-Task Summary

| Task | Deliverables | Status | Notes |
| :--- | :--- | :--- | :--- |
| **B4.1** Hybrid Cache & JWT Blocklist | `app/events/cache.py`, `app/core/dependencies.py`, `app/services/{auth,settings,conversation,message,chat_stream}_service.py`, `tests/unit/events/test_cache_service.py`, `tests/unit/services/test_service_caching.py`, `tests/integration/api/v1/test_cache_and_revocation.py` | **PASS** | Canonical keys (`v1:settings:{user_id}`, `v1:convs:{user_id}:default`, `v1:conv:{user_id}:{conv_id}:msgs`, `v1:jwt:blacklist:{jti}`), fail-open `TTLCache` fallback, non-blocking Redis `SCAN`, PostgreSQL ownership check prior to message cache read (`404` IDOR), dual-tier JWT `jti` revocation. |
| **B4.2** Sliding-Window Rate Limiter & Telemetry | `app/core/rate_limiter.py`, `app/core/dependencies.py`, `app/api/v1/endpoints/{auth,messages}.py`, `app/main.py`, `app/services/chat_helpers.py`, `tests/unit/core/test_rate_limiter.py`, `tests/integration/api/v1/test_rate_limit_and_telemetry.py` | **PASS** | Atomic Redis ZSET sliding window (`ZREMRANGEBYSCORE` + `ZADD` + `ZCARD` + `ZRANGE` + `EXPIRE`, `ZREM` on reject) + bounded in-memory fallback, `X-Forwarded-For` / `X-Real-IP` extraction, `X-RateLimit-*` on JSON, SSE `StreamingResponse`, and error envelopes, `429` `RATE_LIMIT_EXCEEDED`, `RATE_LIMIT_ENABLED=False` bypass, and `token_usage` telemetry. |
| **B4.3** Health Probes, Dockerfile & Gate | `app/api/health.py`, `app/db/session.py`, `backend/Dockerfile`, `backend/.env.example`, `docker-compose.yml`, `tests/unit/api/test_health.py`, `tests/integration/api/v1/test_health_api.py` | **PASS (with Linux Docker host-bind note)** | `/health/live` (`200`), `/health/ready` (`200`/`503` on PG failure, `redis="ok"\|"fallback"`, `llm="mock"\|"ok"\|"unreachable"`), multi-stage `python:3.12-slim` + `uv` Dockerfile with `alembic upgrade head && exec uvicorn ... --proxy-headers`. |

---

## 2. External Reviewer Findings & Applied Patches

1. **[Patched — MINOR] Direct SQLAlchemy query in `app/api/health.py`:**
   - Extracted `ping_database(session, timeout_seconds=2.0)` into `backend/app/db/session.py` and updated `backend/app/api/health.py` so the entire `app/api/` package has zero direct SQLAlchemy imports.
2. **[Patched — MINOR] `test_chat_stream_api.py` at 500 LOC (`< 500` LOC guardrail):**
   - Split `test_live_ollama_gemma4_smoke_streaming_and_sync` into `backend/tests/integration/api/v1/test_live_ollama_api.py`. Every `.py` file across `backend/app/` (max `466` LOC) and `backend/tests/` (max `495` LOC) is strictly `< 500` LOC.
3. **[Patched — INFO] Duplicated settings cache-aside & fallback TTL alignment:**
   - Updated `ChatStreamService._load_conversation_and_settings` (`backend/app/services/chat_stream_service.py`) to delegate to `SettingsService.get_settings_with_status`.
   - Updated `CacheService.from_settings` (`backend/app/events/cache.py`) to size `fallback_ttl_seconds = max(settings.CACHE_FALLBACK_TTL_SECONDS, settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60)` so fallback JWT `jti` revocations cannot evict earlier than token expiration.
4. **[Documented — MAJOR Operational Note] Docker Container -> Host Ollama (`host.docker.internal:11434`):**
   - On this Linux host, Ollama listens on `127.0.0.1:11434`. As a result, `host.docker.internal:11434` from inside the `backend` container timed out (`2s` probe cap -> `/health/ready` reported `"llm": "unreachable"`), whereas host-side `pytest -m live_ollama` against `http://localhost:11434` (`gemma4:e2b`) passed.
   - Documented in `docker-compose.yml` and `backend/.env.example` that Linux Docker deployments targeting host Ollama via `host.docker.internal:11434` require binding host Ollama to `0.0.0.0:11434` (`OLLAMA_HOST=0.0.0.0:11434`).
