# Newman Live-Server Verification Summary

- **Overall Result:** **PASS**
- **Generated (UTC):** 2026-12-02T07:12:00.886734+00:00
- **Mode:** `live_ollama`
- **Backend Log Window (`--since`):** `2026-12-02T07:11:43Z`
- **Newman Executions:** 87 (CORS `OPTIONS` preflights excluded from `RequestIDMiddleware`: 2)
- **Newman Assertions:** 264 total, 0 failed, 0 run failures

## Verification Scorecard

| Check | Status | Details |
|---|---|---|
| Newman: HTTP/SSE assertions & X-Request-ID headers | **PASS** | executions=87, assertions=264, failed=0, failures=0, options_skipped=2 |
| PG: User A Argon2id hash | **PASS** | email=newman-a-1796195504118-428af4@example.com argon2id=True |
| PG: UserSettings persistence | **PASS** | theme=dark temp=0.3 stream=True |
| PG: conv_id_1 monotonic sequence | **PASS** | count=14 sequences=[108, 109, 110, 111, 112, 113, 114, 115, 116, 117, 118, 119, 120, 121] |
| PG: conv_id_1 assistant token_usage JSONB | **PASS** | assistant_count=7 all_have_token_usage=True |
| PG: conv_id_1 rich_blocks JSONB | **PASS** | mode=live_ollama found_types=['choices'] |
| PG: conv_id_1 feedback persistence | **PASS** | persisted_feedback=['up'] |
| PG: conv_id_2 ON DELETE CASCADE | **PASS** | conv_id=0be7b876-49a2-4891-b8cb-5436dffc6ee5 counts={'conv_count': 0, 'msg_count': 0} |
| PG: conv_id_branch edit & truncate | **PASS** | count=2 sequences=[128, 129] len_ok=True text_ok=True |
| PG: Mid-stream TCP abort is_stopped=true | **PASS** | msg_id=6d2b9949-b673-4aba-af15-d796dfd6fe24 row={'id': '6d2b9949-b673-4aba-af15-d796dfd6fe24', 'is_stopped': True, 'content_len': 1} |
| Logs: 100% X-Request-ID HTTP correlation | **PASS** | matched=88/88 (non_json_lines=0) |
| Logs: Domain lifecycle markers | **PASS** | all 4 domain markers found |
| Logs: Zero 500/ERROR tracebacks on tracked IDs | **PASS** | 0 errors across tracked request IDs |
| Redis: Synthetic rate-limit key cleanup | **PASS** | deleted 2 key(s) matching v1:ratelimit:auth:ip:10.240.* |
