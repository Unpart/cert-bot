#!/usr/bin/env bash
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_DIR"

git fetch origin main --quiet

LOCAL_SHA="$(git rev-parse HEAD)"
REMOTE_SHA="$(git rev-parse origin/main)"

if [ "$LOCAL_SHA" = "$REMOTE_SHA" ]; then
    exit 0
fi

echo "[cert-bot-updater] 새 커밋 감지 ($LOCAL_SHA -> $REMOTE_SHA). 업데이트를 시작합니다."
git pull --ff-only origin main

"$REPO_DIR/.venv/bin/pip" install -r "$REPO_DIR/requirements.txt" --quiet
"$REPO_DIR/.venv/bin/pip" install -e "$REPO_DIR" --quiet

sudo systemctl restart cert-bot
echo "[cert-bot-updater] 업데이트 및 봇 재시작 완료."
