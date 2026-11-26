#!/bin/zsh
set -euo pipefail

ROOT="${0:A:h}"
PYTHON="${PYTHON:-/Users/michaeldanko/.local/bin/python3.11}"
HOST="${OPENAI_HARNESS_HOST:-127.0.0.1}"
PORT="${OPENAI_HARNESS_PORT:-8090}"
UPSTREAM="${MLX_API_BASE_URL:-http://127.0.0.1:8089/v1}"
PIDFILE="$ROOT/openai-harness.pid"
LOGFILE="$ROOT/openai-harness.log"

if [[ ! -x "$PYTHON" ]]; then
  PYTHON="$(command -v python3)"
fi

if [[ -f "$PIDFILE" ]]; then
  PID="$(cat "$PIDFILE")"
else
  PID=""
fi

if [[ -n "$PID" ]] && kill -0 "$PID" 2>/dev/null; then
  echo "OpenAI harness is already running at http://$HOST:$PORT (PID $PID)"
  exit 0
fi

nohup env MLX_API_BASE_URL="$UPSTREAM" MLX_API_KEY="${MLX_API_KEY:-sk-local}" \
  "$PYTHON" "$ROOT/server.py" --host "$HOST" --port "$PORT" \
  >"$LOGFILE" 2>&1 < /dev/null &
echo "$!" > "$PIDFILE"
sleep 1

PID="$(cat "$PIDFILE")"
if ! kill -0 "$PID" 2>/dev/null; then
  echo "OpenAI harness failed to start. See $LOGFILE" >&2
  tail -40 "$LOGFILE" >&2 || true
  exit 1
fi

echo "OpenAI harness running at http://$HOST:$PORT (PID $PID)"
echo "Upstream model API: $UPSTREAM"
