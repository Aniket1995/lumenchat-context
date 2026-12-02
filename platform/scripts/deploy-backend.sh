#!/usr/bin/env bash
# Deploy the ChatGPT Clone Python backend stack (Postgres, Redis, Backend API) via Docker Compose.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

LLM_MODE="${LLM_PROVIDER:-ollama}"
RUN_SEED="true"
WAIT_TIMEOUT_SECS="${DEPLOY_WAIT_TIMEOUT_SECS:-90}"

for arg in "$@"; do
  case "${arg}" in
    --mock)
      LLM_MODE="mock"
      ;;
    --ollama)
      LLM_MODE="ollama"
      ;;
    --no-seed)
      RUN_SEED="false"
      ;;
    -h|--help)
      cat <<'EOF'
Usage: ./scripts/deploy-backend.sh [--ollama | --mock] [--no-seed]

Options:
  --ollama   Run containerized backend with LLM_PROVIDER=ollama (default)
  --mock     Run containerized backend with LLM_PROVIDER=mock (offline deterministic mode)
  --no-seed  Skip running idempotent `python -m app.db.seed` after startup
EOF
      exit 0
      ;;
    *)
      echo "[deploy-backend] Unknown option: ${arg}" >&2
      exit 2
      ;;
  esac
done

cd "${PROJECT_ROOT}"

if [[ ! -f "backend/.env" && -f "backend/.env.example" ]]; then
  cp "backend/.env.example" "backend/.env"
  echo "[deploy-backend] Created backend/.env from backend/.env.example"
fi

BACKEND_PORT="${BACKEND_HOST_PORT:-8000}"
export LLM_PROVIDER="${LLM_MODE}"

echo "[deploy-backend] Building and starting postgres, redis, and backend (LLM_PROVIDER=${LLM_PROVIDER})..."
docker compose --profile app up -d --build

echo "[deploy-backend] Waiting up to ${WAIT_TIMEOUT_SECS}s for http://localhost:${BACKEND_PORT}/health/live ..."
deadline=$((SECONDS + WAIT_TIMEOUT_SECS))
until curl -fsS "http://localhost:${BACKEND_PORT}/health/live" >/dev/null 2>&1; do
  if (( SECONDS >= deadline )); then
    echo "[deploy-backend] ERROR: Backend failed to pass /health/live within ${WAIT_TIMEOUT_SECS}s" >&2
    docker compose --profile app ps >&2 || true
    docker logs --tail 80 chatgpt_clone_backend >&2 || true
    exit 1
  fi
  sleep 2
done

echo "[deploy-backend] /health/live is UP. Checking /health/ready ..."
READY_JSON="$(curl -sS "http://localhost:${BACKEND_PORT}/health/ready" || true)"
echo "[deploy-backend] /health/ready -> ${READY_JSON}"

if [[ "${RUN_SEED}" == "true" ]]; then
  echo "[deploy-backend] Running idempotent seed script inside backend container..."
  docker compose --profile app exec -T backend python -m app.db.seed
fi

echo "[deploy-backend] Container status:"
docker compose --profile app ps

echo "[deploy-backend] Recent structured backend logs:"
docker logs --tail 25 chatgpt_clone_backend || true
