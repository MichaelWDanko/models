#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODEL_DIR="$SCRIPT_DIR"
HOST="${HOST:-127.0.0.1}"
PORT="${PORT:-8087}"
PID_FILE="$SCRIPT_DIR/.qwen3.6-35b-a3b-ud-q3-k-xl.pid"
LOG_FILE="$SCRIPT_DIR/qwen3.6-35b-a3b-ud-q3-k-xl.log"
EXPECTED_CONTEXT_LENGTH="${EXPECTED_CONTEXT_LENGTH:-262144}"
CHAT_TEMPLATE_ARGS="${CHAT_TEMPLATE_ARGS:-{\"enable_thinking\":false}}"
MODEL_REPO="Brooooooklyn/Qwen3.6-35B-A3B-UD-Q3_K_XL-mlx"

PYTHON_CANDIDATES=(
  "${PYTHON_BIN:-}"
  "${MLX_PYTHON_BIN:-}"
  "$HOME/.hermes/hermes-agent/venv/bin/python"
  "$HOME/.hermes/venvs/qwen-mlx311/bin/python"
  "$(command -v python3 2>/dev/null || true)"
)

PYTHON_BIN=""
for candidate in "${PYTHON_CANDIDATES[@]}"; do
  [[ -n "$candidate" ]] || continue

  candidate_path="$candidate"
  if [[ "$candidate" != */* ]]; then
    candidate_path="$(command -v "$candidate" 2>/dev/null || true)"
  fi

  if [[ -n "$candidate_path" && -x "$candidate_path" ]]; then
    if "$candidate_path" -c 'import mlx_lm' >/dev/null 2>&1; then
      PYTHON_BIN="$candidate_path"
      break
    fi
  fi
done

if [[ -z "$PYTHON_BIN" ]]; then
  echo "No Python interpreter with mlx_lm installed was found." >&2
  echo "Set PYTHON_BIN or MLX_PYTHON_BIN, or install mlx-lm into one of these interpreters:" >&2
  printf '  - %s
' "$HOME/.hermes/hermes-agent/venv/bin/python" >&2
  printf '  - %s
' "$HOME/.hermes/venvs/qwen-mlx311/bin/python" >&2
  printf '  - %s
' "$(command -v python3 2>/dev/null || true)" >&2
  exit 1
fi

if [[ ! -d "$MODEL_DIR" ]]; then
  echo "Model directory not found: $MODEL_DIR" >&2
  exit 1
fi

if [[ ! -f "$MODEL_DIR/config.json" ]]; then
  echo "Model files are missing from $MODEL_DIR." >&2
  echo "Download the MLX model snapshot first for $MODEL_REPO." >&2
  exit 1
fi

if [[ -f "$PID_FILE" ]]; then
  existing_pid="$(cat "$PID_FILE" 2>/dev/null || true)"
  if [[ -n "${existing_pid:-}" ]] && kill -0 "$existing_pid" 2>/dev/null; then
    echo "qwen3.6-35b-a3b UD-Q3_K_XL server is already running (PID $existing_pid)"
    exit 0
  fi
  rm -f "$PID_FILE"
fi

{
  echo "Starting qwen3.6-35b-a3b UD-Q3_K_XL MLX server with:"
  echo "  model dir:  $MODEL_DIR"
  echo "  python:     $PYTHON_BIN"
  echo "  host:       $HOST"
  echo "  port:       $PORT"
  echo "  context:    $EXPECTED_CONTEXT_LENGTH (model config; MLX server does not expose a context override flag)"
  echo "  template:   $CHAT_TEMPLATE_ARGS"
  echo "  log:        $LOG_FILE"
} | tee -a "$LOG_FILE"

server_pid="$($PYTHON_BIN - "$PYTHON_BIN" "$MODEL_DIR" "$HOST" "$PORT" "$LOG_FILE" "$CHAT_TEMPLATE_ARGS" <<'PY'
import subprocess
import sys

python_bin, model_dir, host, port, log_file, chat_template_args = sys.argv[1:]
with open(log_file, "ab", buffering=0) as log:
    proc = subprocess.Popen(
        [
            python_bin, "-m", "mlx_lm", "server",
            "--model", model_dir,
            "--host", host,
            "--port", port,
            "--chat-template-args", chat_template_args,
        ],
        stdin=subprocess.DEVNULL,
        stdout=log,
        stderr=subprocess.STDOUT,
        close_fds=True,
        start_new_session=True,
    )
print(proc.pid)
PY
)"
echo "$server_pid" > "$PID_FILE"

for _ in {1..90}; do
  if curl -sf "http://$HOST:$PORT/v1/models" >/dev/null 2>&1; then
    echo "Started qwen3.6-35b-a3b UD-Q3_K_XL server on http://$HOST:$PORT (PID $server_pid)"
    exit 0
  fi

  if ! kill -0 "$server_pid" 2>/dev/null; then
    echo "qwen3.6-35b-a3b UD-Q3_K_XL server exited early. See $LOG_FILE" >&2
    rm -f "$PID_FILE"
    exit 1
  fi

  sleep 1
done

echo "qwen3.6-35b-a3b UD-Q3_K_XL server is still starting. Check $LOG_FILE" >&2
exit 0
