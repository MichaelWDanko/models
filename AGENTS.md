# Agents guide for this repo

This repository is a git-backed home for local model servers, helper scripts, and a small amount of documentation. Keep it safe to publish publicly.

## Core patterns

- One model per folder.
  - Each model lives in its own subfolder inside the family folder.
  - Example: `~/Models/gguf/gemma4/gemma-4-e4b-it-Q4_K_M/`
- Stable script names.
  - Every model folder uses `start.sh` and `stop.sh`.
- Root status and bulk stop scripts.
  - `~/Models/status_check_all_models.sh` reports the status of all known models.
  - `~/Models/stop_all_models.sh` stops all known models by calling the existing per-model stop scripts.
  - Update these scripts whenever a new model is added, renamed, removed, or moved.
- Model payloads stay out of git.
  - Large weights, caches, pid files, and logs are ignored.
  - Git should track structure, scripts, and docs only.
- Running a model means running its local server.
  - The scripts start and stop the server process for that model.
- Use the matching Hermes profile.
  - Keep the profile `base_url` pointed at the right localhost port.
  - Keep the profile model name aligned with the serving model.
- Keep runtime context explicit where possible.
  - For llama.cpp models, set `--ctx-size` in the start script.
  - For MLX models, record the intended context explicitly in the script and keep the Hermes profile `context_length` aligned with it.

## Current layout

- `mlx/` for MLX-served models
- `gguf/` for GGUF models served with `llama.cpp`
- If we add another runtime family later, add it here and update the status and stop scripts to include it.
- Gemma 4 has MLX experiment paths for E4B-it, 12B-it MLX-VLM, and 26B-A4B plus GGUF paths.
- Qwen 3.5 now has separate MLX folders for `Qwen3.5-0.8B` and `Qwen3.5-9B`.
- Qwen 3.5 9B vision also has a GGUF folder with its separate vision projector.
- Qwen 3.6 now has MLX folders for `Qwen3.6-35B-A3B-4bit-DWQ`, `Qwen3.6-35B-A3B-UD-Q3_K_XL-mlx`, and `Qwen3.6-35B-A3B-UD-Q4_K_XL-mlx`.
- Qwen 3.8 has an MLX-VLM folder for `Qwen3.8-27B-Abliterated-MLX`; its selected 4bit payload is under the model folder's `4bit/` subfolder.

## Required updates when model layout changes

Whenever a new model folder is added anywhere under `~/Models`, make sure all of these stay in sync:

1. `status_check_all_models.sh`
   - add the new model to the status output
2. `stop_all_models.sh`
   - add the new model’s stop command so bulk shutdown still works
3. `AGENTS.md`
   - document the new folder and any new runtime family rules
4. `README.md`
   - keep the public-facing layout and setup notes accurate

This applies to the existing `mlx/` and `gguf/` families, and to any future family we add later.

Current examples:
- `~/Models/mlx/qwen3.5/Qwen3.5-0.8B/`
- `~/Models/mlx/qwen3.5/Qwen3.5-9B/`
- `~/Models/mlx/qwen3.6/Qwen3.6-35B-A3B-4bit-DWQ/`
- `~/Models/mlx/qwen3.6/Qwen3.6-35B-A3B-UD-Q3_K_XL-mlx/`
- `~/Models/mlx/qwen3.6/Qwen3.6-35B-A3B-UD-Q4_K_XL-mlx/`
- `~/Models/mlx/qwen3.8/Qwen3.8-27B-Abliterated-MLX/`
- `~/Models/mlx/gemma4/gemma-4-e4b-it-4bit/`
- `~/Models/mlx/gemma4/gemma-4-26b-a4b-it-4bit/`
- `~/Models/mlx/gemma4/gemma-4-12B-it-4bit/`
- `~/Models/gguf/gemma4/gemma-4-e4b-it-Q4_K_M/`
- `~/Models/gguf/gemma4/gemma-4-26B-A4B-it-Q4_K_M/`
- `~/Models/gguf/qwen3.5/Qwen3.5-9B-Q4_K_M/`

## Repo files that should remain tracked

- `README.md`
- `AGENTS.md`
- `status_check_all_models.sh`
- `stop_all_models.sh`
- `mlx/**/start.sh`
- `mlx/**/stop.sh`
- `gguf/**/start.sh`
- `gguf/**/stop.sh`

## Files that should stay untracked

- model weights and tokenizer files
- `.cache/`
- `*.log`
- `*.pid`
- generated metadata like `.gitattributes` inside model downloads

## Commit pattern

Use conventional commits for this repo.

Format:
`type(scope): short summary`

Examples:
- `docs(models): add repo guide`
- `chore(models): remove unused model files`
- `feat(models): add start and stop scripts`

Guidelines:
- keep the subject short and direct
- use lowercase types
- prefer `docs`, `chore`, `feat`, `fix`, `refactor`, or `test`
- if the change only updates docs or structure, use `docs` or `chore`

## When updating the repo

1. Keep the repo public-safe.
2. Keep model-specific changes inside that model’s folder.
3. Update the README and this guide if the layout changes.
4. Commit the change with a conventional commit message.
