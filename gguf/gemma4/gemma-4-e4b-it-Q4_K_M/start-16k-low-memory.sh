#!/usr/bin/env bash
# Short-context preset for the existing Gemma E4B server. Shares its port,
# PID file, and stop.sh. This does not change any Hermes profile.
set -euo pipefail

dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [[ -e "$dir/.gemma-4-e4b-it.pid" ]] || lsof -nP -iTCP:8081 -sTCP:LISTEN >/dev/null; then
  echo "Port 8081 or the E4B PID file is in use. Check the running server before switching presets." >&2
  exit 1
fi

# start.sh reads LLAMA_* settings. llama-server reads LLAMA_ARG_* directly.
export LLAMA_CTX_SIZE=16384 LLAMA_PARALLEL=1
export LLAMA_BATCH_SIZE=1024 LLAMA_UBATCH_SIZE=256
export LLAMA_GPU_LAYERS=all LLAMA_FLASH_ATTN=auto LLAMA_REASONING=off
export LLAMA_ARG_CACHE_PROMPT=1 LLAMA_ARG_CACHE_RAM=512 LLAMA_OFFLINE=1
export NO_PROXY=127.0.0.1,localhost no_proxy=127.0.0.1,localhost

echo "Gemma E4B assistant preset (16,384 tokens, 512 MiB RAM prompt cache)"
exec "$dir/start.sh"
