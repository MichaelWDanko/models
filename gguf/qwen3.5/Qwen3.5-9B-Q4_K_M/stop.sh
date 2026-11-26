#!/usr/bin/env bash
set -euo pipefail
DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_FILE="$DIR/.qwen3.5-9b-gguf.pid"
MODEL="$DIR/Qwen3.5-9B-Q4_K_M.gguf"
if [[ ! -f "$PID_FILE" ]]; then echo "No managed Qwen 3.5 9B GGUF server found"; exit 0; fi
pid="$(<"$PID_FILE")"
if [[ ! "$pid" =~ ^[0-9]+$ ]] || ! kill -0 "$pid" 2>/dev/null; then
  rm -f "$PID_FILE"; echo "No managed Qwen 3.5 9B GGUF server running"; exit 0
fi
if ! ps -p "$pid" -o command= | grep -Fq "$MODEL"; then
  echo "PID $pid does not match this model; refusing to stop it" >&2; exit 1
fi
kill "$pid"
for _ in {1..30}; do
  if ! kill -0 "$pid" 2>/dev/null; then rm -f "$PID_FILE"; echo "Stopped Qwen 3.5 9B GGUF (PID $pid)"; exit 0; fi
  sleep 1
done
echo "Server did not stop (PID $pid)" >&2
exit 1
