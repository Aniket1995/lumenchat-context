#!/usr/bin/env bash
# Stop the ChatGPT Clone Docker Compose backend stack cleanly.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

REMOVE_VOLUMES="false"
for arg in "$@"; do
  case "${arg}" in
    --volumes|-v)
      REMOVE_VOLUMES="true"
      ;;
    -h|--help)
      echo "Usage: ./scripts/stop-backend.sh [--volumes]"
      exit 0
      ;;
    *)
      echo "[stop-backend] Unknown option: ${arg}" >&2
      exit 2
      ;;
  esac
done

cd "${PROJECT_ROOT}"

if [[ "${REMOVE_VOLUMES}" == "true" ]]; then
  echo "[stop-backend] Stopping stack and removing persistent volumes..."
  docker compose --profile app down -v
else
  echo "[stop-backend] Stopping stack (preserving pgdata/redisdata volumes)..."
  docker compose --profile app down
fi
