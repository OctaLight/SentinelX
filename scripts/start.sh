#!/usr/bin/env bash
# SentinelX 启动入口：先检查上游更新并询问是否同步，再启动服务。
# 用法：bash scripts/start.sh [--check|--sync|-y] [启动命令参数...]
# 跳过检查：SENTINELX_NO_CHECK=1 bash scripts/start.sh

set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"

PY="$(command -v python3 || command -v python || true)"
if [ -z "$PY" ]; then
  echo "[SentinelX] 未找到 Python，跳过上游检查并直接启动" >&2
else
  # 只消费哨兵参数，不把检查参数传给启动命令
  CHECK_ARGS=()
  for arg in "$@"; do
    case "$arg" in
      --check|--sync|--status|-y|--yes) CHECK_ARGS+=("$arg") ;;
      *) break ;;
    esac
  done
  "$PY" "$ROOT/scripts/sentinelx_startup.py" "${CHECK_ARGS[@]}"
fi

if [ -n "${SENTINELX_START_CMD:-}" ]; then
  exec bash -c "$SENTINELX_START_CMD"
elif command -v decepticon >/dev/null 2>&1; then
  exec decepticon
else
  echo "[SentinelX] 未找到 decepticon CLI，改用 docker compose 启动核心栈"
  exec docker compose --profile cli up -d
fi
