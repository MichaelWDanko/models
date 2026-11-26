#!/usr/bin/env bash
set -euo pipefail

MODEL_DIR="$HOME/Models/mlx/gemma4/gemma-4-12B-it-4bit"
PID_FILE="$MODEL_DIR/.gemma4-12b-server.pid"

if [[ ! -f "$PID_FILE" ]]; then
  echo "Gemma 4 12B is not running (no PID file)."
  exit 0
fi

pid="$(<"$PID_FILE")"
if [[ ! "$pid" =~ ^[0-9]+$ ]]; then
  echo "Invalid PID file; refusing to stop any process: $PID_FILE" >&2
  exit 1
fi

if kill -0 "$pid" 2>/dev/null; then
  command_line="$(ps -p "$pid" -o command= 2>/dev/null || true)"
  if [[ "$command_line" != *"mlx_vlm.server"* || "$command_line" != *"$MODEL_DIR"* ]]; then
    echo "PID $pid does not identify this Gemma 4 12B server; refusing to stop it." >&2
    exit 1
  fi
  kill "$pid"
  for _ in $(seq 1 30); do
    if ! kill -0 "$pid" 2>/dev/null; then
      rm -f "$PID_FILE"
      echo "Gemma 4 12B server stopped."
      exit 0
    fi
    sleep 1
  done
  echo "Gemma 4 12B server did not stop within 30 seconds (pid $pid)." >&2
  exit 1
fi

rm -f "$PID_FILE"
echo "Removed stale Gemma 4 12B PID file."
