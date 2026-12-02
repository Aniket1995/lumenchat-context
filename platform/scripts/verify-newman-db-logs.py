#!/usr/bin/env python3
"""Out-of-band PostgreSQL, mid-stream TCP SSE abort, and Docker log verifier for Newman."""

from __future__ import annotations

import argparse
import http.client
import itertools
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

DEFAULT_DISABLED_EMAIL = "newman-disabled@example.com"
DEFAULT_DISABLED_PASSWORD = "DisabledPass123!"
DEFAULT_DISABLED_USERNAME = "Newman Disabled"
PRE_PHASE_XFF_IP = "10.240.0.10"
RATELIMIT_CLEANUP_PATTERN = "v1:ratelimit:auth:ip:10.240.*"


@dataclass(slots=True)
class CheckResult:
    """Outcome of a single verification check."""

    name: str
    passed: bool
    detail: str


@dataclass(slots=True)
class TrackedRequest:
    """Metadata for an HTTP request expected in backend JSON logs."""

    request_id: str
    method: str
    path: str
    status_code: int
    source: str


def _sql_quote(value: str) -> str:
    """Return a single-quoted SQL string literal with escaped quotes."""
    return "'" + value.replace("'", "''") + "'"


def _validate_uuid(value: str, label: str) -> str:
    """Validate and normalize a UUID string."""
    try:
        return str(uuid.UUID(value.strip()))
    except (ValueError, AttributeError) as exc:
        raise ValueError(f"Invalid UUID for {label}: {value!r}") from exc


def _is_strictly_monotonic(values: list[int]) -> bool:
    """Return True when ``values`` is non-empty, positive, and strictly increasing."""
    return bool(values) and all(v > 0 for v in values) and len(values) == len(set(values)) and all(b > a for a, b in itertools.pairwise(values))


def _try_json(body: str) -> Any:
    """Decode JSON when valid, otherwise return raw text."""
    if not body:
        return None
    try:
        return json.loads(body)
    except json.JSONDecodeError:
        return body


def _load_postman_env(path: Path | None) -> dict[str, str]:
    """Load enabled variables from a Postman environment JSON file."""
    if path is None or not path.exists():
        return {}
    raw = json.loads(path.read_text(encoding="utf-8"))
    return {
        entry["key"]: ("" if entry.get("value") is None else str(entry["value"]))
        for entry in raw.get("values", [])
        if isinstance(entry, dict) and entry.get("enabled", True) is not False and isinstance(entry.get("key"), str) and entry["key"]
    }


def _run_cmd(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    """Execute a subprocess command capturing UTF-8 stdout and stderr."""
    return subprocess.run(cmd, capture_output=True, text=True, check=True)


def _psql_json(container: str, query: str, *, json_out: bool = True) -> Any:
    """Execute a PostgreSQL query via docker exec, optionally decoding JSON output."""
    flags = ["-At", "-c", query] if json_out else ["-c", query]
    out = _run_cmd(["docker", "exec", "-i", container, "psql", "-U", "postgres", "-d", "chatgpt_clone", "-v", "ON_ERROR_STOP=1", *flags]).stdout.strip()
    return json.loads(out) if (json_out and out) else None


def _http_json(method: str, url: str, *, payload: dict[str, Any] | None = None, headers: dict[str, str] | None = None, timeout: float = 10.0) -> tuple[int, Any]:
    """Perform an HTTP request returning ``(status_code, decoded_json_or_text)``."""
    req_headers = {"Accept": "application/json", **(headers or {})}
    data = json.dumps(payload).encode("utf-8") if payload is not None else None
    if payload is not None:
        req_headers.setdefault("Content-Type", "application/json")
    request = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as resp:
            return resp.status, _try_json(resp.read().decode("utf-8", errors="replace"))
    except urllib.error.HTTPError as exc:
        return exc.code, _try_json(exc.read().decode("utf-8", errors="replace"))


def run_pre_phase(args: argparse.Namespace) -> int:
    """Prepare the disabled test account and verify backend readiness."""
    env = _load_postman_env(args.env)
    base_url = (env.get("base_url") or args.base_url).rstrip("/")
    disabled_email = env.get("disabled_email") or DEFAULT_DISABLED_EMAIL
    disabled_password = env.get("disabled_password") or DEFAULT_DISABLED_PASSWORD
    if args.companion_ids.exists():
        args.companion_ids.unlink()

    status_code, ready_body = _http_json("GET", f"{base_url}/health/ready")
    if status_code != 200 or not isinstance(ready_body, dict) or ready_body.get("status") != "ready":
        raise RuntimeError(f"Backend readiness check failed at {base_url}/health/ready: status={status_code} body={ready_body}")
    print(f"[pre] /health/ready -> 200 {json.dumps(ready_body)}")

    existing = _psql_json(args.postgres_container, f"SELECT row_to_json(u) FROM (SELECT id::text, is_active FROM users WHERE email = {_sql_quote(disabled_email)}) u;")
    if existing is None:
        reg_status, reg_body = _http_json(
            "POST",
            f"{base_url}/api/v1/auth/register",
            payload={"email": disabled_email, "username": DEFAULT_DISABLED_USERNAME, "password": disabled_password},
            headers={"X-Forwarded-For": PRE_PHASE_XFF_IP, "X-Request-ID": f"newman-pre-disabled-reg-{int(time.time())}"},
        )
        if reg_status != 201:
            raise RuntimeError(f"Failed to register {disabled_email}: status={reg_status} body={reg_body}")
        print(f"[pre] Registered {disabled_email} via API (status=201)")
    else:
        print(f"[pre] Found existing account {disabled_email} (id={existing['id']}, is_active={existing['is_active']})")

    _psql_json(args.postgres_container, f"UPDATE users SET is_active = false WHERE email = {_sql_quote(disabled_email)};", json_out=False)
    updated = _psql_json(args.postgres_container, f"SELECT row_to_json(u) FROM (SELECT id::text, is_active FROM users WHERE email = {_sql_quote(disabled_email)}) u;")
    if not updated or updated.get("is_active") is not False:
        raise RuntimeError(f"Failed to set is_active=false for {disabled_email}: {updated}")
    print(f"[pre] Verified {disabled_email} has is_active=false in PostgreSQL")
    return 0


def _stream_and_abort(base_url: str, token: str, conv_id: str, request_id: str) -> str:
    """Open an SSE stream, read meta + first token, and close the TCP socket mid-stream."""
    parsed = urllib.parse.urlsplit(base_url)
    conn_cls = http.client.HTTPSConnection if parsed.scheme == "https" else http.client.HTTPConnection
    conn = conn_cls(parsed.hostname or "localhost", parsed.port or (443 if parsed.scheme == "https" else 80), timeout=30)
    stream_path = f"{parsed.path.rstrip('/')}/api/v1/conversations/{conv_id}/messages/stream"
    headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json", "Accept": "text/event-stream", "X-Request-ID": request_id}
    conn.request("POST", stream_path, body=json.dumps({"content": "Generate a slow abort test response"}).encode("utf-8"), headers=headers)
    resp = conn.getresponse()
    if resp.status != 200:
        err_body = resp.read().decode("utf-8", errors="replace")
        conn.close()
        raise RuntimeError(f"Expected 200 SSE stream for abort-check, got {resp.status}: {err_body}")

    current_event, assistant_msg_id, saw_token = "", "", False
    while raw_line := resp.readline():
        line = raw_line.decode("utf-8", errors="replace").rstrip("\r\n")
        if line.startswith("event:"):
            current_event = line.split(":", 1)[1].strip()
        elif line.startswith("data:") and current_event == "meta":
            assistant_msg_id = str(json.loads(line.split(":", 1)[1].strip()).get("assistant_message_id", ""))
        elif line.startswith("data:") and current_event == "token":
            saw_token = True
            conn.close()
            resp.close()
            break

    if not assistant_msg_id or not saw_token:
        conn.close()
        raise RuntimeError(f"Abort check missed meta/token before EOF (msg_id={assistant_msg_id!r}, saw_token={saw_token})")
    return assistant_msg_id


def run_abort_check_phase(args: argparse.Namespace) -> int:
    """Verify genuine mid-stream TCP disconnect persists ``is_stopped = true``."""
    env = _load_postman_env(args.env)
    base_url = (env.get("base_url") or args.base_url).rstrip("/")
    user_a_token = env.get("user_a_token", "").strip()
    if not user_a_token:
        raise RuntimeError(f"Missing user_a_token in {args.env}")

    run_id = env.get("run_id") or str(int(time.time()))
    create_req_id, abort_req_id, verify_req_id = f"newman-tcp-abort-conv-{run_id}", f"newman-tcp-abort-{run_id}", f"newman-tcp-abort-verify-{run_id}"
    status_code, conv_body = _http_json(
        "POST",
        f"{base_url}/api/v1/conversations",
        payload={"title": "TCP Abort Verification"},
        headers={"Authorization": f"Bearer {user_a_token}", "X-Request-ID": create_req_id},
    )
    if status_code != 201 or not isinstance(conv_body, dict) or not conv_body.get("id"):
        raise RuntimeError(f"Failed to create abort test conversation: status={status_code} body={conv_body}")
    abort_conv_id = _validate_uuid(str(conv_body["id"]), "abort_conv_id")

    assistant_msg_id = _validate_uuid(_stream_and_abort(base_url, user_a_token, abort_conv_id, abort_req_id), "assistant_msg_id")
    time.sleep(0.6)

    msgs_path = f"/api/v1/conversations/{abort_conv_id}/messages"
    get_status, msgs_body = _http_json("GET", f"{base_url}{msgs_path}", headers={"Authorization": f"Bearer {user_a_token}", "X-Request-ID": verify_req_id})
    if get_status != 200 or not isinstance(msgs_body, dict):
        raise RuntimeError(f"Failed to fetch abort messages via API: status={get_status} body={msgs_body}")
    matched_api = next((m for m in msgs_body.get("items", []) if str(m.get("id")) == assistant_msg_id), None)
    if matched_api is None or matched_api.get("is_stopped") is not True:
        raise RuntimeError(f"API message {assistant_msg_id} does not report is_stopped=true: {matched_api}")

    db_row = _psql_json(args.postgres_container, f"SELECT row_to_json(m) FROM (SELECT id::text, is_stopped, length(content) AS content_len FROM messages WHERE id = {_sql_quote(assistant_msg_id)}::uuid) m;")
    if not db_row or db_row.get("is_stopped") is not True:
        raise RuntimeError(f"PostgreSQL message {assistant_msg_id} lacks is_stopped=true: {db_row}")

    args.companion_ids.parent.mkdir(parents=True, exist_ok=True)
    companion_reqs = [
        {"request_id": create_req_id, "method": "POST", "path": "/api/v1/conversations", "status_code": 201, "source": "abort-check"},
        {"request_id": abort_req_id, "method": "POST", "path": f"{msgs_path}/stream", "status_code": 200, "source": "abort-check"},
        {"request_id": verify_req_id, "method": "GET", "path": msgs_path, "status_code": 200, "source": "abort-check"},
    ]
    args.companion_ids.write_text(json.dumps({"abort_conv_id": abort_conv_id, "abort_assistant_msg_id": assistant_msg_id, "requests": companion_reqs}, indent=2) + "\n", encoding="utf-8")
    print(f"[abort-check] PASS conv_id={abort_conv_id} msg_id={assistant_msg_id} is_stopped=true content_len={db_row.get('content_len')} request_id={abort_req_id}")
    return 0


def _extract_url_path(url_field: Any) -> str:
    """Extract clean ASGI path (without query string) from a Newman URL field."""
    if isinstance(url_field, str):
        return urllib.parse.urlsplit(url_field).path or "/"
    if isinstance(url_field, dict):
        if isinstance(segments := url_field.get("path"), list):
            return "/" + "/".join(str(seg).strip("/") for seg in segments if str(seg).strip("/"))
        if isinstance(raw := url_field.get("raw"), str):
            return urllib.parse.urlsplit(raw).path or "/"
    return "/"


def _header_value(headers: Any, target_name: str) -> str:
    """Find a header value case-insensitively from Newman's header list."""
    lowered = target_name.lower()
    if isinstance(headers, list):
        for item in headers:
            if isinstance(item, dict) and str(item.get("key", "")).lower() == lowered:
                return str(item.get("value", "")).strip()
    return ""


def _parse_newman_report(report_path: Path) -> tuple[dict[str, Any], list[TrackedRequest], int, list[str]]:
    """Parse Newman JSON report into summary stats, non-OPTIONS requests, OPTIONS count, and missing-id errors."""
    run = json.loads(report_path.read_text(encoding="utf-8")).get("run", {})
    executions, failures = run.get("executions", []), run.get("failures", [])
    assertions = (run.get("stats") or {}).get("assertions") or {}
    tracked: list[TrackedRequest] = []
    options_count, missing_ids = 0, []

    for idx, execution in enumerate(executions):
        req, resp = execution.get("request", {}), execution.get("response") or {}
        item_name = str((execution.get("item") or {}).get("name") or f"execution-{idx}")
        method, path = str(req.get("method", "")).upper(), _extract_url_path(req.get("url"))
        if method == "OPTIONS":
            options_count += 1
            continue
        req_id = _header_value(req.get("header"), "X-Request-ID")
        status_code = int(resp.get("code") or 0)
        if not req_id:
            missing_ids.append(f"{item_name} ({method} {path})")
        elif status_code:
            tracked.append(TrackedRequest(req_id, method, path, status_code, f"newman:{item_name}"))

    meta = {"executions": len(executions), "assertions_total": int(assertions.get("total", 0)), "assertions_failed": int(assertions.get("failed", 0)), "failures_count": len(failures)}
    return meta, tracked, options_count, missing_ids


def _check_postgres_state(container: str, env: dict[str, str], companion_meta: dict[str, Any]) -> list[CheckResult]:
    """Run all post-Newman PostgreSQL state and integrity assertions."""
    results: list[CheckResult] = []
    mode = env.get("mode", "mock")
    user_a_email = env.get("user_a_email", "").strip()

    if not user_a_email:
        results.extend([CheckResult("PG: User A Argon2id hash", False, "Missing user_a_email"), CheckResult("PG: UserSettings persistence", False, "Missing user_a_email")])
    else:
        user_row = _psql_json(container, f"SELECT row_to_json(u) FROM (SELECT id::text, hashed_password FROM users WHERE email = {_sql_quote(user_a_email)}) u;")
        hash_ok = bool(user_row and str(user_row.get("hashed_password", "")).startswith("$argon2id$"))
        results.append(CheckResult("PG: User A Argon2id hash", hash_ok, f"email={user_a_email} argon2id={hash_ok}"))
        s_row = _psql_json(container, f"SELECT row_to_json(s) FROM (SELECT us.theme_mode, us.default_model, us.temperature, us.stream_responses FROM user_settings us JOIN users u ON u.id = us.user_id WHERE u.email = {_sql_quote(user_a_email)}) s;")
        if not s_row:
            results.append(CheckResult("PG: UserSettings persistence", False, f"No user_settings row for {user_a_email}"))
        else:
            temp = float(s_row.get("temperature", -1))
            s_ok = s_row.get("theme_mode") == "dark" and abs(temp - 0.3) < 1e-6 and s_row.get("stream_responses") is True
            results.append(CheckResult("PG: UserSettings persistence", s_ok, f"theme={s_row.get('theme_mode')} temp={temp} stream={s_row.get('stream_responses')}"))

    conv_id_1 = env.get("conv_id_1", "").strip()
    if not conv_id_1:
        results.append(CheckResult("PG: conv_id_1 messages & JSONB", False, "Missing conv_id_1 in exported env"))
    else:
        cid1 = _validate_uuid(conv_id_1, "conv_id_1")
        msgs = _psql_json(container, f"SELECT COALESCE(json_agg(m ORDER BY m.sequence ASC), '[]'::json) FROM (SELECT id::text, sequence, role, content, rich_blocks, token_usage, feedback, is_stopped FROM messages WHERE conversation_id = {_sql_quote(cid1)}::uuid ORDER BY sequence ASC) m;") or []
        seqs = [int(m["sequence"]) for m in msgs]
        results.append(CheckResult("PG: conv_id_1 monotonic sequence", _is_strictly_monotonic(seqs), f"count={len(msgs)} sequences={seqs}"))
        assistant_msgs = [m for m in msgs if m.get("role") == "assistant"]
        token_ok = bool(assistant_msgs) and all(isinstance(m.get("token_usage"), dict) for m in assistant_msgs)
        results.append(CheckResult("PG: conv_id_1 assistant token_usage JSONB", token_ok, f"assistant_count={len(assistant_msgs)} all_have_token_usage={token_ok}"))
        block_types = {blk["type"] for m in assistant_msgs if isinstance(m.get("rich_blocks"), list) for blk in m["rich_blocks"] if isinstance(blk, dict) and isinstance(blk.get("type"), str)}
        results.append(CheckResult("PG: conv_id_1 rich_blocks JSONB", ("chart" in block_types and "image" in block_types) if mode == "mock" else True, f"mode={mode} found_types={sorted(block_types)}"))
        fb_id = (env.get("feedback_msg_id") or env.get("sse_assistant_msg_id") or "").strip()
        fb_vals = [m.get("feedback") for m in assistant_msgs if m.get("feedback") in ("up", "down")]
        target_row = next((m for m in assistant_msgs if m.get("id") == fb_id), None) if fb_id else None
        results.append(CheckResult("PG: conv_id_1 feedback persistence", bool(fb_vals) or (target_row is not None and target_row.get("feedback") in ("up", "down")), f"persisted_feedback={fb_vals}"))

    conv_id_2 = env.get("conv_id_2", "").strip()
    if not conv_id_2:
        results.append(CheckResult("PG: conv_id_2 ON DELETE CASCADE", False, "Missing conv_id_2 in exported env"))
    else:
        cid2 = _validate_uuid(conv_id_2, "conv_id_2")
        counts = _psql_json(container, f"SELECT json_build_object('conv_count', (SELECT COUNT(*) FROM conversations WHERE id = {_sql_quote(cid2)}::uuid), 'msg_count', (SELECT COUNT(*) FROM messages WHERE conversation_id = {_sql_quote(cid2)}::uuid));")
        results.append(CheckResult("PG: conv_id_2 ON DELETE CASCADE", bool(counts and counts.get("conv_count") == 0 and counts.get("msg_count") == 0), f"conv_id={cid2} counts={counts}"))

    if conv_id_branch := env.get("conv_id_branch", "").strip():
        cid_b = _validate_uuid(conv_id_branch, "conv_id_branch")
        b_msgs = _psql_json(container, f"SELECT COALESCE(json_agg(m ORDER BY m.sequence ASC), '[]'::json) FROM (SELECT id::text, sequence, role, content FROM messages WHERE conversation_id = {_sql_quote(cid_b)}::uuid ORDER BY sequence ASC) m;") or []
        b_seqs = [int(m["sequence"]) for m in b_msgs]
        exp_len, ed_txt = env.get("branch_expected_count", "").strip(), env.get("branch_edited_text", "").strip()
        len_ok = True if not exp_len else len(b_msgs) == int(exp_len)
        txt_ok = True if not ed_txt else any(ed_txt in str(m.get("content", "")) for m in b_msgs if m.get("role") == "user")
        results.append(CheckResult("PG: conv_id_branch edit & truncate", len(b_msgs) >= 2 and _is_strictly_monotonic(b_seqs) and len_ok and txt_ok, f"count={len(b_msgs)} sequences={b_seqs} len_ok={len_ok} text_ok={txt_ok}"))

    if conv_id_attach := env.get("conv_id_attach", "").strip():
        cid_a = _validate_uuid(conv_id_attach, "conv_id_attach")
        att_rows = _psql_json(container, f"SELECT COALESCE(json_agg(a ORDER BY a.created_at ASC), '[]'::json) FROM (SELECT id::text, kind, message_id::text, created_at FROM attachments WHERE conversation_id = {_sql_quote(cid_a)}::uuid ORDER BY created_at ASC) a;") or []
        att_ok = len(att_rows) == 2 and all(bool(a.get("message_id")) for a in att_rows) and {a.get("kind") for a in att_rows} == {"image", "pdf"}
        results.append(CheckResult("PG: conv_id_attach linked attachments", att_ok, f"conv_id={cid_a} count={len(att_rows)} kinds={[a.get('kind') for a in att_rows]}"))
    else:
        results.append(CheckResult("PG: conv_id_attach linked attachments", False, "Missing conv_id_attach in exported env"))

    if abort_msg_id := str(companion_meta.get("abort_assistant_msg_id") or "").strip():
        abort_uuid = _validate_uuid(abort_msg_id, "abort_assistant_msg_id")
        abort_row = _psql_json(container, f"SELECT row_to_json(m) FROM (SELECT id::text, is_stopped, length(content) AS content_len FROM messages WHERE id = {_sql_quote(abort_uuid)}::uuid) m;")
        results.append(CheckResult("PG: Mid-stream TCP abort is_stopped=true", bool(abort_row and abort_row.get("is_stopped") is True), f"msg_id={abort_uuid} row={abort_row}"))
    else:
        results.append(CheckResult("PG: Mid-stream TCP abort is_stopped=true", False, "No companion abort-check record found"))
    return results


def _check_docker_logs(container: str, since_ts: str, expected_requests: list[TrackedRequest]) -> list[CheckResult]:
    """Correlate expected X-Request-IDs, domain events, and error absence in backend logs."""
    proc = _run_cmd(["docker", "logs", "--since", since_ts, container])
    combined = proc.stdout + ("\n" + proc.stderr if proc.stderr else "")
    parsed_logs: list[dict[str, Any]] = []
    non_json_count = 0
    for line in (raw.strip() for raw in combined.splitlines() if raw.strip()):
        if isinstance(obj := _try_json(line), dict):
            parsed_logs.append(obj)
        else:
            non_json_count += 1

    by_req_id: dict[str, list[dict[str, Any]]] = {}
    for entry in parsed_logs:
        if (rid := str(entry.get("request_id") or "")) and rid != "-":
            by_req_id.setdefault(rid, []).append(entry)

    missing = [
        f"{req.request_id} (HTTP {req.method} {req.path} -> {req.status_code})"
        for req in expected_requests
        if not any(f"HTTP {req.method} {req.path} -> {req.status_code}" in str(e.get("message", "")) for e in by_req_id.get(req.request_id, []))
    ]
    results = [
        CheckResult(
            "Logs: 100% X-Request-ID HTTP correlation",
            bool(expected_requests) and not missing,
            f"matched={len(expected_requests) - len(missing)}/{len(expected_requests)} (non_json_lines={non_json_count})" + (f"; missing={missing[:5]}" if missing else ""),
        )
    ]

    messages_all = [str(e.get("message", "")) for e in parsed_logs]
    domain_markers = [
        ("JWT revocation", ("Revoked JWT", "Rejected revoked JWT")),
        ("Rate-limit 429", ("Rate limit exceeded",)),
        ("Conversation export", ("Exported conversation",)),
        ("Assistant persistence", ("Persisted assistant message",)),
    ]
    missing_domains = [lbl for lbl, needles in domain_markers if not any(any(n in m for n in needles) for m in messages_all)]
    results.append(CheckResult("Logs: Domain lifecycle markers", not missing_domains, "all 4 domain markers found" if not missing_domains else f"missing={missing_domains}"))

    tracked_ids = {item.request_id for item in expected_requests}
    error_hits = [
        f"{e.get('request_id')}:{e.get('level')}:{str(e.get('message', ''))[:80]}"
        for e in parsed_logs
        if str(e.get("request_id") or "") in tracked_ids
        and (str(e.get("level", "")).upper() in ("ERROR", "CRITICAL") or "INTERNAL_SERVER_ERROR" in str(e.get("message", "")) or "Unhandled server exception" in str(e.get("message", "")) or "Traceback (most recent call last)" in str(e.get("exception", "")))
    ]
    results.append(CheckResult("Logs: Zero 500/ERROR tracebacks on tracked IDs", not error_hits, "0 errors across tracked request IDs" if not error_hits else f"errors={error_hits[:5]}"))
    return results


def _cleanup_newman_redis_ratelimit(redis_container: str) -> CheckResult:
    """Delete only Newman's synthetic 10.240.* auth rate-limit keys in Redis."""
    scan = _run_cmd(["docker", "exec", "-i", redis_container, "redis-cli", "--scan", "--pattern", RATELIMIT_CLEANUP_PATTERN])
    keys = [line.strip() for line in scan.stdout.splitlines() if line.strip()]
    if keys:
        _run_cmd(["docker", "exec", "-i", redis_container, "redis-cli", "DEL", *keys])
    return CheckResult("Redis: Synthetic rate-limit key cleanup", True, f"deleted {len(keys)} key(s) matching {RATELIMIT_CLEANUP_PATTERN}")


def _write_summary(summary_path: Path, *, mode: str, since_ts: str, report_meta: dict[str, Any], options_count: int, checks: list[CheckResult]) -> None:
    """Write a concise Markdown verification scorecard."""
    summary_path.parent.mkdir(parents=True, exist_ok=True)
    overall = "PASS" if all(c.passed for c in checks) else "FAIL"
    lines = [
        "# Newman Live-Server Verification Summary", "",
        f"- **Overall Result:** **{overall}**",
        f"- **Generated (UTC):** {datetime.now(UTC).isoformat()}",
        f"- **Mode:** `{mode}`",
        f"- **Backend Log Window (`--since`):** `{since_ts}`",
        f"- **Newman Executions:** {report_meta['executions']} (CORS `OPTIONS` preflights excluded from `RequestIDMiddleware`: {options_count})",
        f"- **Newman Assertions:** {report_meta['assertions_total']} total, {report_meta['assertions_failed']} failed, {report_meta['failures_count']} run failures",
        "", "## Verification Scorecard", "", "| Check | Status | Details |", "|---|---|---|",
        *[f"| {c.name} | **{'PASS' if c.passed else 'FAIL'}** | {c.detail.replace('|', '\\|')} |" for c in checks], "",
    ]
    summary_path.write_text("\n".join(lines), encoding="utf-8")


def run_post_phase(args: argparse.Namespace) -> int:
    """Run Newman report, PostgreSQL, Docker log, and optional Redis verification."""
    env = _load_postman_env(args.env)
    mode = env.get("mode", "mock")
    since_ts = args.since_ts or (datetime.now(UTC) - timedelta(minutes=15)).strftime("%Y-%m-%dT%H:%M:%SZ")
    checks: list[CheckResult] = []
    tracked_requests: list[TrackedRequest] = []
    options_count = 0
    report_meta: dict[str, Any] = {"executions": 0, "assertions_total": 0, "assertions_failed": 0, "failures_count": 1}

    if args.report.exists():
        report_meta, newman_reqs, options_count, missing_ids = _parse_newman_report(args.report)
        tracked_requests.extend(newman_reqs)
        newman_ok = report_meta["failures_count"] == 0 and report_meta["assertions_failed"] == 0 and not missing_ids
        detail = f"executions={report_meta['executions']}, assertions={report_meta['assertions_total']}, failed={report_meta['assertions_failed']}, failures={report_meta['failures_count']}, options_skipped={options_count}"
        if missing_ids:
            detail += f", missing_X_Request_ID={missing_ids[:3]}"
        checks.append(CheckResult("Newman: HTTP/SSE assertions & X-Request-ID headers", newman_ok, detail))
    else:
        checks.append(CheckResult("Newman: HTTP/SSE assertions & X-Request-ID headers", False, f"Report file not found: {args.report}"))

    companion_meta: dict[str, Any] = {}
    if args.companion_ids.exists():
        companion_meta = json.loads(args.companion_ids.read_text(encoding="utf-8"))
        for entry in companion_meta.get("requests", []):
            tracked_requests.append(TrackedRequest(str(entry["request_id"]), str(entry["method"]), str(entry["path"]), int(entry["status_code"]), str(entry.get("source", "companion"))))

    checks.extend(_check_postgres_state(args.postgres_container, env, companion_meta))
    checks.extend(_check_docker_logs(args.backend_container, since_ts, tracked_requests))
    if args.cleanup_ratelimit:
        checks.append(_cleanup_newman_redis_ratelimit(args.redis_container))

    _write_summary(args.summary, mode=mode, since_ts=since_ts, report_meta=report_meta, options_count=options_count, checks=checks)
    for check in checks:
        print(f"[post] [{'PASS' if check.passed else 'FAIL'}] {check.name}: {check.detail}")
    print(f"[post] Scorecard written to {args.summary}")
    return 0 if all(c.passed for c in checks) else 1


def build_parser() -> argparse.ArgumentParser:
    """Construct the CLI argument parser."""
    parser = argparse.ArgumentParser(description="Verify Newman live-server runs against PostgreSQL, TCP SSE abort, Redis, and Docker JSON logs.")
    parser.add_argument("--phase", required=True, choices=["pre", "abort-check", "post"])
    parser.add_argument("--base-url", default=os.environ.get("BASE_URL", "http://localhost:8000"))
    parser.add_argument("--env", type=Path, default=None, help="Path to Postman environment JSON.")
    parser.add_argument("--report", type=Path, default=Path("newman/reports/run-report.json"), help="Path to Newman JSON report (--phase post).")
    parser.add_argument("--since-ts", default=None, help="UTC ISO8601 timestamp for docker logs --since.")
    parser.add_argument("--companion-ids", type=Path, default=Path("newman/reports/companion-request-ids.json"), help="Path to companion request ID tracking JSON.")
    parser.add_argument("--summary", type=Path, default=Path("newman/reports/verification-summary.md"), help="Output Markdown scorecard path (--phase post).")
    parser.add_argument("--cleanup-ratelimit", action="store_true", help="Remove Newman synthetic 10.240.* rate-limit keys from Redis after verification.")
    parser.add_argument("--postgres-container", default="chatgpt_clone_postgres")
    parser.add_argument("--backend-container", default="chatgpt_clone_backend")
    parser.add_argument("--redis-container", default="chatgpt_clone_redis")
    return parser


def main() -> int:
    """Dispatch CLI phase execution."""
    args = build_parser().parse_args()
    handlers = {"pre": run_pre_phase, "abort-check": run_abort_check_phase, "post": run_post_phase}
    try:
        return handlers[args.phase](args)
    except (RuntimeError, ValueError, OSError, json.JSONDecodeError, subprocess.SubprocessError) as exc:
        print(f"[{args.phase}] ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
