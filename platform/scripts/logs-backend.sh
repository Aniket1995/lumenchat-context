#!/usr/bin/env bash
# Inspect recent structured JSON logs from the deployed ChatGPT Clone backend services.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

LINES="${1:-100}"
cd "${PROJECT_ROOT}"
docker compose --profile app logs --tail "${LINES}" backend postgres redis
