#!/usr/bin/env bash
# Stream live formatted JSON logs from the Python backend container only.
set -euo pipefail

CONTAINER_NAME="${BACKEND_CONTAINER:-chatgpt_clone_backend}"
TAIL_LINES="0"
FOLLOW=true
FILTER=""

usage() {
  cat <<'EOF'
Usage: ./scripts/stream-backend-logs.sh [options]

Streams structured JSON logs from chatgpt_clone_backend only, formatting
level, request_id, logger, and message in real time.

Options:
  --tail <N>        Show last N lines before streaming (default: 0)
  --filter <TEXT>   Only print lines matching TEXT (e.g. "newman-")
  --newman          Shortcut for --filter "newman-"
  --once            Print --tail N lines and exit without following
  -h, --help        Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --tail)
      if [[ $# -lt 2 ]]; then
        echo "[stream-logs] ERROR: --tail requires a number" >&2
        exit 2
      fi
      TAIL_LINES="$2"
      shift 2
      ;;
    --tail=*)
      TAIL_LINES="${1#*=}"
      shift
      ;;
    --filter)
      if [[ $# -lt 2 ]]; then
        echo "[stream-logs] ERROR: --filter requires a pattern" >&2
        exit 2
      fi
      FILTER="$2"
      shift 2
      ;;
    --filter=*)
      FILTER="${1#*=}"
      shift
      ;;
    --newman)
      FILTER="newman-"
      shift
      ;;
    --once)
      FOLLOW=false
      if [[ "${TAIL_LINES}" == "0" ]]; then
        TAIL_LINES="50"
      fi
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "[stream-logs] ERROR: Unknown argument: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

if ! docker inspect "${CONTAINER_NAME}" >/dev/null 2>&1; then
  echo "[stream-logs] ERROR: Container '${CONTAINER_NAME}' not found." >&2
  echo "[stream-logs] Hint: Start it with './scripts/deploy-backend.sh --mock' (or --ollama)." >&2
  exit 1
fi

DOCKER_ARGS=(logs --tail "${TAIL_LINES}")
if [[ "${FOLLOW}" == "true" ]]; then
  DOCKER_ARGS+=(-f)
fi
DOCKER_ARGS+=("${CONTAINER_NAME}")

echo "[stream-logs] Streaming '${CONTAINER_NAME}' (tail=${TAIL_LINES}, follow=${FOLLOW}${FILTER:+, filter=${FILTER}}) ... Ctrl+C to stop" >&2

export STREAM_LOG_FILTER="${FILTER}"
docker "${DOCKER_ARGS[@]}" 2>&1 | python3 -u -c '
import json
import os
import sys

needle = os.environ.get("STREAM_LOG_FILTER", "")

for raw_line in sys.stdin:
    line = raw_line.rstrip("\r\n")
    if not line:
        continue
    try:
        record = json.loads(line)
        level = str(record.get("level", "INFO"))
        req_id = str(record.get("request_id", "-"))
        logger_name = str(record.get("logger", "-"))
        message = str(record.get("message", ""))
        formatted = f"[{level}] {req_id} | {logger_name} | {message}"
        if exc := record.get("exception"):
            formatted += f"\n  exception: {exc}"
    except json.JSONDecodeError:
        formatted = line

    if needle and needle not in formatted and needle not in line:
        continue
    print(formatted, flush=True)
'
