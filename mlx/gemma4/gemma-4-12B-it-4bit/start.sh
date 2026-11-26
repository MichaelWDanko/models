#!/usr/bin/env bash
set -euo pipefail

MODEL_DIR="$HOME/Models/mlx/gemma4/gemma-4-12B-it-4bit"
PYTHON="$HOME/.hermes/venvs/qwen-mlx311/bin/python"
PORT=8090
CONTEXT_SIZE=65536
PID_FILE="$MODEL_DIR/.gemma4-12b-server.pid"
LOG_FILE="$MODEL_DIR/gemma4-12b-server.log"
HEALTH_URL="http://127.0.0.1:$PORT/v1/models"

if [[ ! -f "$MODEL_DIR/config.json" ]]; then
  echo "Gemma 4 12B model files are missing: $MODEL_DIR" >&2
  exit 1
fi
if [[ ! -x "$PYTHON" ]]; then
  echo "Hermes MLX-VLM Python environment is missing: $PYTHON" >&2
  exit 1
fi

if [[ -f "$PID_FILE" ]]; then
  pid="$(<"$PID_FILE")"
  if [[ "$pid" =~ ^[0-9]+$ ]] && kill -0 "$pid" 2>/dev/null; then
    if curl --max-time 2 --silent --fail "$HEALTH_URL" >/dev/null; then
      echo "Gemma 4 12B is already ready on 127.0.0.1:$PORT (pid $pid)."
      exit 0
    fi
    echo "Gemma 4 12B process exists but is not healthy yet (pid $pid)." >&2
    exit 1
  fi
  rm -f "$PID_FILE"
fi

if lsof -tiTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
  echo "Port $PORT is already occupied; refusing to start another server." >&2
  exit 1
fi

nohup "$PYTHON" -m mlx_vlm.server \
  --model "$MODEL_DIR" \
  --host 127.0.0.1 \
  --port "$PORT" \
  --max-kv-size "$CONTEXT_SIZE" \
  --max-num-seqs 1 \
  --log-level INFO \
  >"$LOG_FILE" 2>&1 </dev/null &
server_pid=$!
printf '%s\n' "$server_pid" > "$PID_FILE"

for _ in $(seq 1 180); do
  if curl --max-time 2 --silent --fail "$HEALTH_URL" >/dev/null; then
    echo "Gemma 4 12B MLX-VLM is ready at $HEALTH_URL (pid $server_pid, context $CONTEXT_SIZE)."
    exit 0
  fi
  if ! kill -0 "$server_pid" 2>/dev/null; then
    rm -f "$PID_FILE"
    echo "Gemma 4 12B server exited during startup; inspect $LOG_FILE" >&2
    exit 1
  fi
  sleep 2
done

echo "Timed out waiting for Gemma 4 12B; inspect $LOG_FILE" >&2
exit 1
