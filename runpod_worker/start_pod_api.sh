#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="${PROJECT_DIR:-/workspace/ai-music-video-studio}"
TOKEN_FILE="${TOKEN_FILE:-/workspace/.studio_pod_api_token}"
export STAND_IN_DIR="${STAND_IN_DIR:-/workspace/Stand-In}"
export MODEL_CACHE_DIR="${MODEL_CACHE_DIR:-/workspace/standin-checkpoints}"

if [[ ! -s "$TOKEN_FILE" ]]; then
  echo "Pod API token file is missing. Run setup_pod.sh first."
  exit 1
fi
export STUDIO_POD_API_TOKEN="$(cat "$TOKEN_FILE")"
cd "$PROJECT_DIR"
if [[ "${1:-}" == "--background" ]]; then
  LOG_FILE="${LOG_FILE:-/workspace/standin-api.log}"
  nohup /workspace/standin-venv/bin/uvicorn runpod_worker.pod_api:app --host 0.0.0.0 --port 8000 --workers 1 \
    > "$LOG_FILE" 2>&1 < /dev/null &
  echo $! > /workspace/standin-api.pid
  echo "Stand-In API started in the background. Logs: $LOG_FILE"
else
  exec /workspace/standin-venv/bin/uvicorn runpod_worker.pod_api:app --host 0.0.0.0 --port 8000 --workers 1
fi
