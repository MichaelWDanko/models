#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

scripts=(
  "$ROOT_DIR/mlx/qwen3.5/Qwen3.5-0.8B/stop.sh"
  "$ROOT_DIR/mlx/qwen3.5/Qwen3.5-9B/stop.sh"
  "$ROOT_DIR/gguf/qwen3.5/Qwen3.5-9B-Q4_K_M/stop.sh"
  "$ROOT_DIR/mlx/qwen3.6/Qwen3.6-35B-A3B-4bit-DWQ/stop.sh"
  "$ROOT_DIR/mlx/qwen3.6/Qwen3.6-35B-A3B-UD-Q3_K_XL-mlx/stop.sh"
  "$ROOT_DIR/mlx/qwen3.6/Qwen3.6-35B-A3B-UD-Q4_K_XL-mlx/stop.sh"
  "$ROOT_DIR/mlx/qwen3.8/Qwen3.8-27B-Abliterated-MLX/stop.sh"
  "$ROOT_DIR/mlx/gemma4/gemma-4-e4b-it-4bit/stop.sh"
  "$ROOT_DIR/mlx/gemma4/gemma-4-26b-a4b-it-4bit/stop.sh"
  "$ROOT_DIR/mlx/gemma4/gemma-4-12B-it-4bit/stop.sh"
  "$ROOT_DIR/gguf/gemma4/gemma-4-e4b-it-Q4_K_M/stop.sh"
  "$ROOT_DIR/gguf/gemma4/gemma-4-26B-A4B-it-Q4_K_M/stop.sh"
)

for script in "${scripts[@]}"; do
  if [[ -x "$script" ]]; then
    "$script"
  else
    echo "Missing stop script: $script" >&2
  fi
done
