# Agents guide for this repo

This project evaluates how effectively locally hosted agents answer questions, follow conversations and use tools. It also provides the model launchers and synthetic experiments needed to compare configurations. Keep it safe to publish publicly.

For research, read the [current status](Docs/Research-Status.md) and [seven-phase plan](Docs/Research-Plan.md) first. Respect the recorded pause and the user's current instructions. A written protocol alone does not start a phase.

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
  - Track structure, scripts, documentation and reviewed synthetic fixtures only.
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
- `site/` contains the public interactive report. Keep raw records and local tooling out of the Pages deployment. See [site-tools/README.md](site-tools/README.md) for verification and publishing.
- If we add another runtime family later, add it here and update the status and stop scripts to include it.
- Gemma 4 has MLX launchers for 12B-it MLX-VLM and 26B-A4B plus GGUF launchers for E4B-it and 26B-A4B.
- Qwen 3.5 has an MLX launcher for `Qwen3.5-0.8B`. The root helpers also reference two optional MLX paths, `mlx/qwen3.5/Qwen3.5-9B/` and `mlx/gemma4/gemma-4-e4b-it-4bit/`, without bundled launchers.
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
- `~/Models/mlx/qwen3.6/Qwen3.6-35B-A3B-4bit-DWQ/`
- `~/Models/mlx/qwen3.6/Qwen3.6-35B-A3B-UD-Q3_K_XL-mlx/`
- `~/Models/mlx/qwen3.6/Qwen3.6-35B-A3B-UD-Q4_K_XL-mlx/`
- `~/Models/mlx/qwen3.8/Qwen3.8-27B-Abliterated-MLX/`
- `~/Models/mlx/gemma4/gemma-4-26b-a4b-it-4bit/`
- `~/Models/mlx/gemma4/gemma-4-12B-it-4bit/`
- `~/Models/gguf/gemma4/gemma-4-e4b-it-Q4_K_M/`
- `~/Models/gguf/gemma4/gemma-4-26B-A4B-it-Q4_K_M/`
- `~/Models/gguf/qwen3.5/Qwen3.5-9B-Q4_K_M/`

## Repo files that should remain tracked

- `README.md`
- `AGENTS.md`
- `Docs/`, `OBJECTIVES.md`, `FINDINGS.md` and `BENCHMARKS.md`
- `experiments/` source, offline tests and synthetic inputs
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
4. When authorized to commit, use a conventional commit message. Publishing requires separate authorization.

## Local inference optimization

- Use this repository as the project root. For the runtime audit, see [OBJECTIVES.md](OBJECTIVES.md) for decisions, [FINDINGS.md](FINDINGS.md) for operating guidance and [BENCHMARKS.md](BENCHMARKS.md) for evidence and reproduction. The April [plan](OPTIMIZE_PLAN.md) is historical. Keep the existing model layout and stable commands.
- Optimize for correct completion, fresh tool results, visible latency, memory headroom and low operating effort on a working Mac. Test a single resident model first. Challenge prior recommendations, compare alternatives on equivalent tasks and separate model, runtime, orchestration, hardware and test limitations.
- Before testing, check the running services, model identity, power, pressure, swap deltas and disk. Inspect unfamiliar scripts. Use only synthetic inputs, offline loopback inference and temporary test state. Preserve existing caches and unrelated workloads. Never stop a preexisting server without specific permission. Restore initial service state after testing.
- Keep Codex, primary Hermes and Cove Mail GPT on ChatGPT. Isolate test agents at the OS level, block external actions and private paths, and validate tool arguments independently. No live mail, personal data, credentials, private transcripts or raw traces in the repository.
- Controlled local tests, temporary installations from official sources, isolated profiles and additional validated launchers are authorized. Experimental weights must come from Hugging Face with checked publisher, revision, license and format. No remote code or new license acceptance. Inventory downloads separately. Remove only this investigation’s temporary assets after recording results. Ask before changing preexisting models, launchers, configuration, services or layout.
- Use the memory gates in [FINDINGS.md](FINDINGS.md) before large loads. Critical pressure, uncontrolled paging, stalled monitoring or usability problems end the trial. Do not weaken limits to get a pass.
- For each experiment record the question, baseline, controlled change, versions, actual input, repeat count, timing, cache counters, resources, independently checked outcome and limitations. Follow the [research documentation guide](Docs/README.md#keeping-the-record-current). Change this guide only when operating rules change. Commit only with explicit authorization, following the conventions above.
