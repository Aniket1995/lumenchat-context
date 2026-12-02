#!/usr/bin/env bash
# End-to-end live-server Newman verification runner (HTTP/SSE + PostgreSQL + TCP abort + Docker logs).
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

ENV_MODE="mock"

usage() {
  cat <<'EOF'
Usage: ./scripts/run-newman-suite.sh [--env mock|ollama]

Options:
  --env <mock|ollama>  Target Newman environment (default: mock)
  -h, --help           Show this help message
EOF
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --env)
      if [[ $# -lt 2 ]]; then
        echo "[run-newman] ERROR: --env requires a value (mock or ollama)" >&2
        exit 2
      fi
      ENV_MODE="$2"
      shift 2
      ;;
    --env=*)
      ENV_MODE="${1#*=}"
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      echo "[run-newman] ERROR: Unknown argument: $1" >&2
      usage >&2
      exit 2
      ;;
  esac
done

case "${ENV_MODE}" in
  mock|ollama)
    ;;
  *)
    echo "[run-newman] ERROR: Invalid --env '${ENV_MODE}'. Expected 'mock' or 'ollama'." >&2
    exit 2
    ;;
esac

cd "${PROJECT_ROOT}"

BACKEND_PORT="${BACKEND_HOST_PORT:-8000}"
BASE_URL="${BASE_URL:-http://localhost:${BACKEND_PORT}}"
NEWMAN_BIN="${PROJECT_ROOT}/newman/node_modules/.bin/newman"
COLLECTION_FILE="${PROJECT_ROOT}/newman/ChatGPT-Clone-FE-Critical.postman_collection.json"
ENV_FILE="${PROJECT_ROOT}/newman/environments/local-docker-${ENV_MODE}.postman_environment.json"
REPORTS_DIR="${PROJECT_ROOT}/newman/reports"
REPORT_JSON="${REPORTS_DIR}/run-report.json"
REPORT_JUNIT="${REPORTS_DIR}/junit-report.xml"
EXPORTED_ENV="${REPORTS_DIR}/exported-env.json"
COMPANION_IDS="${REPORTS_DIR}/companion-request-ids.json"
SUMMARY_MD="${REPORTS_DIR}/verification-summary.md"
VERIFIER="${PROJECT_ROOT}/scripts/verify-newman-db-logs.py"

if [[ ! -x "${NEWMAN_BIN}" ]]; then
  echo "[run-newman] ERROR: Newman binary not found or not executable at ${NEWMAN_BIN}" >&2
  echo "[run-newman] Hint: Run 'npm --prefix newman ci' (or 'npm --prefix newman install')." >&2
  exit 1
fi

if [[ ! -f "${COLLECTION_FILE}" ]]; then
  echo "[run-newman] ERROR: Postman collection not found at ${COLLECTION_FILE}" >&2
  exit 1
fi

if [[ ! -f "${ENV_FILE}" ]]; then
  echo "[run-newman] ERROR: Postman environment not found at ${ENV_FILE}" >&2
  exit 1
fi

echo "[run-newman] Checking backend readiness at ${BASE_URL}/health/ready ..."
READY_STATUS="$(curl -sS -o /dev/null -w "%{http_code}" "${BASE_URL}/health/ready" || echo "000")"
if [[ "${READY_STATUS}" != "200" ]]; then
  echo "[run-newman] ERROR: Backend /health/ready returned HTTP ${READY_STATUS} (expected 200)." >&2
  echo "[run-newman] Hint: Start the Docker stack with './scripts/deploy-backend.sh --${ENV_MODE}'." >&2
  exit 1
fi

mkdir -p "${REPORTS_DIR}"
rm -f "${REPORT_JSON}" "${REPORT_JUNIT}" "${EXPORTED_ENV}" "${COMPANION_IDS}" "${SUMMARY_MD}"

echo "[run-newman] Phase 1/4: Running pre-flight DB & disabled-user setup ..."
python3 "${VERIFIER}" \
  --phase pre \
  --base-url "${BASE_URL}" \
  --env "${ENV_FILE}" \
  --companion-ids "${COMPANION_IDS}"

RUN_START_TS="$(date -u +"%Y-%m-%dT%H:%M:%SZ")"
echo "[run-newman] Phase 2/4: Running Newman (${ENV_MODE}) starting at ${RUN_START_TS} ..."

set +e
"${NEWMAN_BIN}" run "${COLLECTION_FILE}" \
  -e "${ENV_FILE}" \
  --reporters cli,json,junit \
  --reporter-json-export "${REPORT_JSON}" \
  --reporter-junit-export "${REPORT_JUNIT}" \
  --export-environment "${EXPORTED_ENV}"
NEWMAN_RC=$?
set -e

ABORT_RC=1
if [[ -f "${EXPORTED_ENV}" ]]; then
  echo "[run-newman] Phase 3/4: Running live mid-stream TCP SSE abort check ..."
  set +e
  python3 "${VERIFIER}" \
    --phase abort-check \
    --base-url "${BASE_URL}" \
    --env "${EXPORTED_ENV}" \
    --companion-ids "${COMPANION_IDS}"
  ABORT_RC=$?
  set -e
else
  echo "[run-newman] WARNING: ${EXPORTED_ENV} was not produced; skipping abort-check." >&2
fi

echo "[run-newman] Phase 4/4: Running post-run PostgreSQL, Docker log & Redis cleanup audit ..."
set +e
python3 "${VERIFIER}" \
  --phase post \
  --base-url "${BASE_URL}" \
  --env "${EXPORTED_ENV}" \
  --report "${REPORT_JSON}" \
  --since-ts "${RUN_START_TS}" \
  --companion-ids "${COMPANION_IDS}" \
  --summary "${SUMMARY_MD}" \
  --cleanup-ratelimit
POST_RC=$?
set -e

echo "[run-newman] ------------------------------------------------------------"
echo "[run-newman] Exit codes -> newman=${NEWMAN_RC}, abort-check=${ABORT_RC}, post-verify=${POST_RC}"
echo "[run-newman] Scorecard  -> ${SUMMARY_MD}"

if [[ ${NEWMAN_RC} -ne 0 || ${ABORT_RC} -ne 0 || ${POST_RC} -ne 0 ]]; then
  echo "[run-newman] RESULT: FAILED" >&2
  exit 1
fi

echo "[run-newman] RESULT: PASSED"
