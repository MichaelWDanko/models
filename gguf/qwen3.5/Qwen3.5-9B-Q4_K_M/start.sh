#!/usr/bin/env bash
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODEL="$DIR/Qwen3.5-9B-Q4_K_M.gguf"
PROJECTOR="$DIR/mmproj-F16.gguf"
PID_FILE="$DIR/.qwen3.5-9b-gguf.pid"
LOG_FILE="$DIR/qwen3.5-9b-gguf.log"
PORT=18473
SERVER="${LLAMA_SERVER_BIN:-$(command -v llama-server || true)}"
[[ -x "$SERVER" && -f "$MODEL" && -f "$PROJECTOR" ]] || { echo "Missing llama-server, model, or vision projector" >&2; exit 1; }
if [[ -f "$PID_FILE" ]]; then
  pid="$(<"$PID_FILE")"
  if [[ "$pid" =~ ^[0-9]+$ ]] && kill -0 "$pid" 2>/dev/null && ps -p "$pid" -o command= | grep -Fq "$MODEL"; then
    echo "Qwen 3.5 9B GGUF already running (PID $pid)"
    exit 0
  fi
  rm -f "$PID_FILE"
fi
if lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
  echo "Port $PORT is occupied; refusing to start" >&2
  exit 1
fi
nohup "$SERVER" -m "$MODEL" --mmproj "$PROJECTOR" --host 127.0.0.1 --port "$PORT" --ctx-size 8192 --gpu-layers 99 --parallel 1 >>"$LOG_FILE" 2>&1 &
pid=$!
printf '%s\n' "$pid" > "$PID_FILE"
for _ in {1..120}; do
  if ! kill -0 "$pid" 2>/dev/null; then echo "Server exited; see $LOG_FILE" >&2; rm -f "$PID_FILE"; exit 1; fi
  if lsof -nP -a -p "$pid" -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1 && curl -fsS "http://127.0.0.1:$PORT/health" >/dev/null 2>&1; then
    echo "Started Qwen 3.5 9B GGUF on 127.0.0.1:$PORT (PID $pid)"
    exit 0
  fi
  sleep 1
done
kill "$pid" 2>/dev/null || true
rm -f "$PID_FILE"
echo "Server did not become ready; see $LOG_FILE" >&2
exit 1
