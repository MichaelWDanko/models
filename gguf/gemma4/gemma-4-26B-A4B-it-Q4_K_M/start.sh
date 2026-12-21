#!/usr/bin/env bash
# Standard local Gemma 26B server for Hermes. The matching stop.sh owns shutdown.
set -euo pipefail
umask 077

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MODEL_ID="gemma-4-26B-A4B-it-Q4_K_M"
MODEL_FILE="$SCRIPT_DIR/$MODEL_ID.gguf"
STABLE_SERVER="$HOME/.local/opt/llama-1.2.0-local/start-llama-stable.sh"
LLAMA_SERVER_BIN="${LLAMA_SERVER_BIN:-$STABLE_SERVER}"
HOST="127.0.0.1"
PORT="8082"
PID_FILE="$SCRIPT_DIR/.gemma-4-26b-a4b.pid"
LOG_FILE="$SCRIPT_DIR/gemma-4-26b-a4b.log"
LLAMA_CTX_SIZE="${LLAMA_CTX_SIZE:-65536}"
LLAMA_BATCH_SIZE="${LLAMA_BATCH_SIZE:-1024}"
LLAMA_UBATCH_SIZE="${LLAMA_UBATCH_SIZE:-256}"
LLAMA_REASONING="${LLAMA_REASONING:-off}"

fail() { echo "$*" >&2; exit 1; }

# A listening port alone does not identify the model or its owner.
server_ready() {
  local pid="$1" alias context
  /usr/sbin/lsof -nP -a -p "$pid" -iTCP:"$PORT" -sTCP:LISTEN -Fn 2>/dev/null |
    grep -Fxq "n$HOST:$PORT" || return 1
  alias="$(curl -q -fs --noproxy '*' --max-time 2 "http://$HOST:$PORT/v1/models" |
    /usr/bin/plutil -extract data.0.id raw -o - - 2>/dev/null)" || return 1
  [[ "$alias" == "$MODEL_ID" ]] || return 1
  context="$(curl -q -fs --noproxy '*' --max-time 2 "http://$HOST:$PORT/props" |
    /usr/bin/plutil -extract default_generation_settings.n_ctx raw -o - - 2>/dev/null)" || return 1
  [[ "$context" == "$LLAMA_CTX_SIZE" ]]
}

[[ -x "$LLAMA_SERVER_BIN" ]] || fail "Missing llama.cpp runtime: $LLAMA_SERVER_BIN"
[[ -r "$MODEL_FILE" ]] || fail "Missing model: $MODEL_FILE"

# Serialize starts on the existing log. Close descriptor 9 in the long-lived server.
exec 9>>"$LOG_FILE"
/usr/bin/lockf -t 0 9 || fail "Gemma 26B startup is already in progress."
if [[ -f "$PID_FILE" ]]; then
  existing_pid="$(cat "$PID_FILE")"
  if [[ "$existing_pid" =~ ^[1-9][0-9]*$ ]] && kill -0 "$existing_pid" 2>/dev/null; then
    server_ready "$existing_pid" || fail "PID $existing_pid is active but the expected Gemma server is not ready. Check $LOG_FILE"
    echo "Gemma 26B is already running on http://$HOST:$PORT (PID $existing_pid)"
    exit 0
  fi
fi
if /usr/sbin/lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; then
  fail "Port $PORT is already in use. Check its owner before starting Gemma 26B."
fi
[[ "$(/usr/sbin/sysctl -n kern.memorystatus_vm_pressure_level)" == 1 ]] ||
  fail "macOS memory pressure is elevated or unavailable. Retry when pressure is normal."

# The pinned wrapper sets its library paths and execs llama-server with these settings.
args=(-m "$MODEL_FILE" -a "$MODEL_ID" --cache-ram 1024 --ctx-checkpoints 4
      --cache-type-k q8_0 --cache-type-v q8_0 --n-cpu-moe 12 --no-repack
      --offline --cors-origins localhost --no-cors-credentials)
if [[ "$LLAMA_SERVER_BIN" != "$STABLE_SERVER" ]]; then
  # Preserve the existing explicit binary override for compatible llama-server builds.
  args+=(--host "$HOST" --port "$PORT" --ctx-size "$LLAMA_CTX_SIZE" --parallel 1
         --batch-size "$LLAMA_BATCH_SIZE" --ubatch-size "$LLAMA_UBATCH_SIZE"
         --gpu-layers all --flash-attn auto --reasoning "$LLAMA_REASONING"
         --cache-prompt --cont-batching --jinja)
fi
if [[ "${LLAMA_PERF:-on}" == on ]]; then args+=(--perf); fi
if [[ "${LLAMA_METRICS:-on}" == on ]]; then args+=(--metrics); fi
if [[ "${LLAMA_LOG_TIMESTAMPS:-on}" == on ]]; then args+=(--log-timestamps); fi
if [[ "${LLAMA_LOG_PREFIX:-on}" == on ]]; then args+=(--log-prefix); fi

{
  echo "Starting $MODEL_ID on http://$HOST:$PORT with $LLAMA_SERVER_BIN"
  echo "Context $LLAMA_CTX_SIZE, batch $LLAMA_BATCH_SIZE/$LLAMA_UBATCH_SIZE, reasoning $LLAMA_REASONING"
  echo "One slot, 1024 MiB prompt cache, four checkpoints, Q8_0 KV, 12 CPU MoE layers, no repack. Log: $LOG_FILE"
} | tee -a "$LOG_FILE"

# Keep unrelated llama.cpp environment flags out of the local-only server.
nohup /usr/bin/env -i PATH=/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin \
  HOME="$HOME" USER="$USER" TMPDIR="${TMPDIR:-/tmp}" LLAMA_OFFLINE=1 \
  LLAMA_HOST="$HOST" LLAMA_PORT="$PORT" LLAMA_CTX_SIZE="$LLAMA_CTX_SIZE" \
  LLAMA_PARALLEL=1 LLAMA_GPU_LAYERS=all LLAMA_FLASH_ATTN=auto \
  LLAMA_BATCH_SIZE="$LLAMA_BATCH_SIZE" LLAMA_UBATCH_SIZE="$LLAMA_UBATCH_SIZE" \
  LLAMA_REASONING="$LLAMA_REASONING" "$LLAMA_SERVER_BIN" "${args[@]}" \
  </dev/null >>"$LOG_FILE" 2>&1 9>&- &

server_pid=$!
echo "$server_pid" > "$PID_FILE"
for _ in {1..60}; do
  if ! kill -0 "$server_pid" 2>/dev/null; then
    if [[ "$(cat "$PID_FILE" 2>/dev/null || true)" == "$server_pid" ]]; then rm -f "$PID_FILE"; fi
    fail "Gemma 26B exited during startup. See $LOG_FILE"
  fi
  if server_ready "$server_pid"; then
    echo "Gemma 26B ready on http://$HOST:$PORT (PID $server_pid)"
    exit 0
  fi
  sleep 1
done
fail "Gemma 26B readiness could not be confirmed (PID $server_pid). Check $LOG_FILE"
