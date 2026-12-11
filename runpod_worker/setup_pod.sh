#!/usr/bin/env bash
set -euo pipefail

PROJECT_DIR="${PROJECT_DIR:-/workspace/ai-music-video-studio}"
STAND_IN_DIR="${STAND_IN_DIR:-/workspace/Stand-In}"
MODEL_CACHE_DIR="${MODEL_CACHE_DIR:-/workspace/standin-checkpoints}"
TOKEN_FILE="${TOKEN_FILE:-/workspace/.studio_pod_api_token}"
STAND_IN_REF="e351224366be169076e94af1454115d91d458313"

if [[ ! -d "$PROJECT_DIR/.git" ]]; then
  echo "Project checkout not found at $PROJECT_DIR. Clone the repository there first."
  exit 1
fi

apt-get update
apt-get install -y --no-install-recommends \
  build-essential ffmpeg git libgl1 libglib2.0-0 libgomp1 python3-venv
rm -rf /var/lib/apt/lists/*

if [[ ! -d "$STAND_IN_DIR/.git" ]]; then
  git clone https://github.com/WeChatCV/Stand-In.git "$STAND_IN_DIR"
fi
git -C "$STAND_IN_DIR" fetch --all --tags
git -C "$STAND_IN_DIR" checkout "$STAND_IN_REF"

python3 -m venv --system-site-packages /workspace/standin-venv
VENV_PY="/workspace/standin-venv/bin/python"
"$VENV_PY" -m pip install --upgrade pip
"$VENV_PY" -m pip install -r "$STAND_IN_DIR/requirements.txt"
"$VENV_PY" -m pip install -r "$PROJECT_DIR/runpod_worker/pod-requirements.txt"

mkdir -p "$MODEL_CACHE_DIR"
ln -sfn "$MODEL_CACHE_DIR" "$STAND_IN_DIR/checkpoints"

if [[ ! -s "$TOKEN_FILE" ]]; then
  umask 077
  python3 -c 'import secrets; print(secrets.token_urlsafe(40))' > "$TOKEN_FILE"
fi
chmod 600 "$TOKEN_FILE"

echo "Stand-In Pod dependencies are installed."
echo "API token was generated and saved at $TOKEN_FILE. Copy it into the local app .env; do not post it in chat."
echo "Start the API with: bash $PROJECT_DIR/runpod_worker/start_pod_api.sh"
echo "Model weights download on first generation and are cached in $MODEL_CACHE_DIR."
