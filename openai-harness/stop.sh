#!/bin/zsh
set -euo pipefail

ROOT="${0:A:h}"
PIDFILE="$ROOT/openai-harness.pid"

if [[ ! -f "$PIDFILE" ]]; then
  echo "OpenAI harness is not running."
  exit 0
fi

PID="$(cat "$PIDFILE")"
if kill -0 "$PID" 2>/dev/null; then
  kill "$PID"
  echo "Stopped OpenAI harness (PID $PID)."
else
  echo "OpenAI harness process $PID is not running."
fi
rm -f "$PIDFILE"
