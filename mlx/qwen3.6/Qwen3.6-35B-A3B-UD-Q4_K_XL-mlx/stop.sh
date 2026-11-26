#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PORT="${PORT:-8088}"
PID_FILE="$SCRIPT_DIR/.qwen3.6-35b-a3b-ud-q4-k-xl.pid"
MODEL_PATTERN="Qwen3.6-35B-A3B-UD-Q4_K_XL-mlx"

stop_pid() {
  local pid="$1"
  if [[ -z "$pid" ]]; then
    return 0
  fi

  if kill -0 "$pid" 2>/dev/null; then
    kill "$pid" 2>/dev/null || true
    for _ in {1..30}; do
      if ! kill -0 "$pid" 2>/dev/null; then
        return 0
      fi
      sleep 1
    done
    kill -9 "$pid" 2>/dev/null || true
  fi
}

if [[ -f "$PID_FILE" ]]; then
  pid="$(cat "$PID_FILE" 2>/dev/null || true)"
  stop_pid "$pid"
  rm -f "$PID_FILE"
  echo "Stopped qwen3.6-35b-a3b UD-Q4_K_XL server (PID ${pid:-unknown})"
  exit 0
fi

port_pid="$(lsof -tiTCP:"$PORT" -sTCP:LISTEN 2>/dev/null | head -n 1 || true)"
if [[ -n "$port_pid" ]]; then
  stop_pid "$port_pid"
  echo "Stopped qwen3.6-35b-a3b UD-Q4_K_XL server listening on port $PORT (PID $port_pid)"
  exit 0
fi

pattern_pid="$(pgrep -f "mlx_lm.server.*$MODEL_PATTERN" | head -n 1 || true)"
if [[ -n "$pattern_pid" ]]; then
  stop_pid "$pattern_pid"
  echo "Stopped qwen3.6-35b-a3b UD-Q4_K_XL server matching $MODEL_PATTERN (PID $pattern_pid)"
  exit 0
fi

echo "No running qwen3.6-35b-a3b UD-Q4_K_XL server found"
