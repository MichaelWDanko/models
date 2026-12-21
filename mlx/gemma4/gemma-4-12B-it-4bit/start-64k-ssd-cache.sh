#!/bin/zsh -f
# Foreground alternative for Gemma 4 12B, MLX-VLM 0.7.12. Stop with Ctrl-C.
set -euo pipefail
umask 077
model="${0:A:h}"
runtime="$HOME/.hermes/venvs/qwen-mlx311/bin/python"
cache="$model/.cache/assistant-apc-64"
if [[ ! -x "$runtime" || ! -f "$model/config.json" ]]; then
  print -u2 'The existing MLX-VLM environment or Gemma 12B weights are missing.'
  exit 1
fi
if lsof -nP -iTCP:8090 -sTCP:LISTEN >/dev/null 2>&1; then
  print -u2 'Port 8090 is in use. Stop the running service before switching presets.'
  exit 1
fi
if [[ "$(/usr/sbin/sysctl -n kern.memorystatus_vm_pressure_level)" != 1 ]]; then
  print -u2 'macOS reports elevated memory pressure. Try again when pressure is normal.'
  exit 1
fi
mkdir -p "$cache/home" "$cache/ssd"
cd "$cache/home"
print 'Gemma 12B, 65,536 tokens, 3 GiB SSD and 512 MiB RAM cache. Stop with Ctrl-C.'
exec /usr/bin/env -i PATH=/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin \
  HOME="$cache/home" USER="$USER" TMPDIR="${TMPDIR:-/tmp}" PYTHONNOUSERSITE=1 \
  PYTHONDONTWRITEBYTECODE=1 HF_HUB_OFFLINE=1 HF_HUB_DISABLE_TELEMETRY=1 \
  TRANSFORMERS_OFFLINE=1 NO_PROXY=127.0.0.1,localhost TOKENIZERS_PARALLELISM=false \
  APC_ENABLED=1 APC_DISK_ENABLED=1 APC_DISK_PATH="$cache/ssd" APC_DISK_MAX_GB=3 \
  APC_MEMORY_MAX_GB=0.5 APC_HASH=sha256 APC_CHECKPOINT_GUARD_TOKENS=64 \
  "$runtime" -m mlx_vlm.server --model "$model" --max-kv-size 65536 \
  --max-num-seqs 1 --host 127.0.0.1 --port 8090
