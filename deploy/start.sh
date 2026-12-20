#!/usr/bin/env bash
# 启动后端（在已激活 Python 虚拟环境后执行）。
set -euo pipefail
cd "$(dirname "$0")/../backend"

export SESSION_KEY="${SESSION_KEY:-$(openssl rand -hex 32)}"
export DATABASE_URL="${DATABASE_URL:-sqlite:///cyber.db}"
export PROVIDER="${PROVIDER:-fake}"
export TARGET_HOST="${TARGET_HOST:-127.0.0.1}"

# app.server:factory 启动时已幂等 seed，无需单独执行
exec python -m uvicorn app.server:factory --factory --host 127.0.0.1 --port 8000
