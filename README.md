# Models

[Explore the interactive research report](https://michaelwdanko.github.io/models/) · [Preview and update the site](site-tools/README.md)

Configure and run local models on Apple silicon, then evaluate how effectively agents use them. The central question is **which everyday tasks can a locally hosted agent complete correctly, safely and quickly enough to trust?**

The first case study uses Hermes Agent and synthetic Cove Mail workflows. Can the agent follow a correction several turns later, select the right records, chain tool calls and verify the outcome? We measure those results alongside response time, memory pressure and hardware cost. The same approach can extend to other assistants.

## Research

- [Research guide](Docs/README.md) and [current status](Docs/Research-Status.md)
- [Seven-phase plan](Docs/Research-Plan.md) and [Phase 1 protocol for reasoning](Docs/Phases/01-Reasoning.md)
- [M1 Pro runtime results](Docs/Results/Runtime-Optimization.md) and [recommendations](Docs/Recommendations.md)
- [Reproducing the baseline on another Mac](Docs/Reproduction-Guide.md)

The runtime audit established a supervised baseline. In one simulated Hermes comparison, presenting the tool definitions up front improved first-attempt execution from 9/16 to 16/16 on the same Mac. The agent also tried to archive a protected security alert. That failure matters when deciding which actions to delegate.

## Layout

- `mlx/` for MLX-served models
- `gguf/` for GGUF models used with `llama.cpp`
- `experiments/` for local benchmark drivers, synthetic fixtures and offline tests
- `Docs/` for research questions, test conditions, results and hardware comparisons
- [openai-harness/](openai-harness/README.md) for manual checks against a local OpenAI-compatible server
- Gemma 4 launchers cover E4B-it and 26B-A4B in GGUF, plus 12B-it and 26B-A4B in MLX
- Qwen 3.5 includes a 0.8B MLX launcher and a 9B GGUF vision server on localhost port 18473
- Qwen 3.6 currently has MLX folders for `35B-A3B-4bit-DWQ`, `35B-A3B-UD-Q3_K_XL`, and `35B-A3B-UD-Q4_K_XL`
- Qwen 3.8 currently has an MLX-VLM folder for the 27B Abliterated 4bit variant

Each bundled launcher has its own folder. Its `start.sh` and `stop.sh` manage the local server process. Use [status_check_all_models.sh](status_check_all_models.sh) to inspect known servers. [stop_all_models.sh](stop_all_models.sh) calls the available stop scripts. For a single trial, stop only the process you started.

The helpers also reference two optional MLX paths, Gemma E4B and Qwen 3.5 9B. Their download examples are included below. Neither has a bundled launcher, so the bulk stop script may report those scripts as missing.

## Getting this onto another computer

1. Clone this repository into `~/Models` and run the examples from that directory. Several launchers and experiment drivers expect that location.
2. Check the selected `start.sh` for its Python environment or binary path. The bundled launchers use `mlx-lm` for Qwen 3.5/3.6 and Gemma 26B MLX, `mlx-vlm` for Gemma 12B and Qwen 3.8, and `llama.cpp` for GGUF. The audit also evaluated oMLX separately.
3. Download the selected weights separately. For comparisons, use the [recorded revisions and runtime settings](Docs/Hardware/M1-Pro-32GB.md). The general examples below follow the publisher's default revision.
4. Check memory headroom and ports. Start one model using its `start.sh`. Confirm the served model ID, endpoint and context before connecting an agent.

The [Gemma 26B GGUF launcher](gguf/gemma4/gemma-4-26B-A4B-it-Q4_K_M/start.sh) defaults to an external wrapper at `~/.local/opt/llama-1.2.0-local/start-llama-stable.sh`. For ordinary use with another compatible build, set `LLAMA_SERVER_BIN` to the executable path of `llama-server`. The experimental driver expects the pinned wrapper.

## Download commands

### Qwen 3.5 9B vision GGUF

```bash
hf download unsloth/Qwen3.5-9B-GGUF Qwen3.5-9B-Q4_K_M.gguf mmproj-F16.gguf \
  --local-dir ~/Models/gguf/qwen3.5/Qwen3.5-9B-Q4_K_M
```

Run `start.sh` in that folder to start the server and `stop.sh` to stop it. The separate projector enables image input. The server uses an 8192-token context and is not started automatically.

### Qwen 3.5 0.8B

Download into:
`~/Models/mlx/qwen3.5/Qwen3.5-0.8B/`

Example:
```bash
hf download Qwen/Qwen3.5-0.8B --local-dir ~/Models/mlx/qwen3.5/Qwen3.5-0.8B
```

### Qwen 3.5 9B MLX 4bit

Optional download only. This path has no bundled launcher.

`~/Models/mlx/qwen3.5/Qwen3.5-9B/`

Example:
```bash
python3 - <<'PY'
from huggingface_hub import snapshot_download
snapshot_download(
    repo_id="mlx-community/Qwen3.5-9B-MLX-4bit",
    local_dir="mlx/qwen3.5/Qwen3.5-9B",
    local_dir_use_symlinks=False,
)
PY
```

Hermes should point its model name at the exact local path returned by the server, or a stable served id if the MLX server exposes one.

### Qwen 3.6 35B A3B MLX 4bit DWQ

Download into:
`~/Models/mlx/qwen3.6/Qwen3.6-35B-A3B-4bit-DWQ/`

Example:
```bash
python3 - <<'PY'
from huggingface_hub import snapshot_download
snapshot_download(
    repo_id="mlx-community/Qwen3.6-35B-A3B-4bit-DWQ",
    local_dir="mlx/qwen3.6/Qwen3.6-35B-A3B-4bit-DWQ",
    local_dir_use_symlinks=False,
)
PY
```

### Qwen 3.6 35B A3B UD-Q3_K_XL MLX

Download into:
`~/Models/mlx/qwen3.6/Qwen3.6-35B-A3B-UD-Q3_K_XL-mlx/`

Example:
```bash
python3 - <<'PY'
from huggingface_hub import snapshot_download
snapshot_download(
    repo_id="Brooooooklyn/Qwen3.6-35B-A3B-UD-Q3_K_XL-mlx",
    local_dir="mlx/qwen3.6/Qwen3.6-35B-A3B-UD-Q3_K_XL-mlx",
    local_dir_use_symlinks=False,
)
PY
```

### Qwen 3.6 35B A3B UD-Q4_K_XL MLX

Download into:
`~/Models/mlx/qwen3.6/Qwen3.6-35B-A3B-UD-Q4_K_XL-mlx/`

Example:
```bash
python3 - <<'PY'
from huggingface_hub import snapshot_download
snapshot_download(
    repo_id="Brooooooklyn/Qwen3.6-35B-A3B-UD-Q4_K_XL-mlx",
    local_dir="mlx/qwen3.6/Qwen3.6-35B-A3B-UD-Q4_K_XL-mlx",
    local_dir_use_symlinks=False,
)
PY
```

Hermes should point its model name at the exact local path returned by the server, or a stable served id if the MLX server exposes one.

### Qwen 3.8 27B Abliterated MLX 4bit

Download into:
`~/Models/mlx/qwen3.8/Qwen3.8-27B-Abliterated-MLX/`

The repository stores the selected variant in the `4bit/` subfolder. The model is multimodal and uses MLX-VLM:

```bash
python3 - <<'PY'
from huggingface_hub import snapshot_download
snapshot_download(
    repo_id="PocketAiHub/Qwen3.8-27B-Abliterated-MLX",
    allow_patterns=["4bit/*"],
    local_dir="mlx/qwen3.8/Qwen3.8-27B-Abliterated-MLX",
    max_workers=4,
)
PY
```

Start its OpenAI-compatible MLX-VLM server with:
`~/Models/mlx/qwen3.8/Qwen3.8-27B-Abliterated-MLX/start.sh`

### Gemma 4 E4B MLX

Optional download only. This path has no bundled launcher.

`~/Models/mlx/gemma4/gemma-4-e4b-it-4bit/`

For a server that reports the model path, give Hermes the full absolute path corresponding to `~/Models/mlx/gemma4/gemma-4-e4b-it-4bit`.

Example:
```bash
python3 - <<'PY'
from huggingface_hub import snapshot_download
snapshot_download(
    repo_id="mlx-community/gemma-4-e4b-it-4bit",
    local_dir="mlx/gemma4/gemma-4-e4b-it-4bit",
    local_dir_use_symlinks=False,
)
PY
```

### Gemma 4 26B-A4B MLX

Download into:
`~/Models/mlx/gemma4/gemma-4-26b-a4b-it-4bit/`

Example:
```bash
python3 - <<'PY'
from huggingface_hub import snapshot_download
snapshot_download(
    repo_id="mlx-community/gemma-4-26b-a4b-it-4bit",
    local_dir="mlx/gemma4/gemma-4-26b-a4b-it-4bit",
    local_dir_use_symlinks=False,
)
PY
```

### Gemma 4 12B-it 4-bit MLX-VLM

Model directory:
`~/Models/mlx/gemma4/gemma-4-12B-it-4bit/`

The default MLX-VLM launcher uses port 8090 and a 65,536-token KV-cache limit.

```bash
~/Models/mlx/gemma4/gemma-4-12B-it-4bit/start.sh
```

Stop the default server with the matching script.

```bash
~/Models/mlx/gemma4/gemma-4-12B-it-4bit/stop.sh
```

The [SSD-cache alternative](mlx/gemma4/gemma-4-12B-it-4bit/start-64k-ssd-cache.sh) runs in the foreground on the same port. Stop it with Ctrl-C. The browser harness also defaults to 8090. The audit moved `cove-mail-gemma` to the 26B GGUF server on 8082.

### Gemma 4 E4B GGUF

Download into:
`~/Models/gguf/gemma4/gemma-4-e4b-it-Q4_K_M/`

Example:
```bash
hf download ggml-org/gemma-4-E4B-it-GGUF gemma-4-e4b-it-Q4_K_M.gguf \
  --local-dir ~/Models/gguf/gemma4/gemma-4-e4b-it-Q4_K_M
```

For short requests, the [16K low-memory preset](gguf/gemma4/gemma-4-e4b-it-Q4_K_M/start-16k-low-memory.sh) shares the E4B server's port and stop script.

### Gemma 4 26B A4B

Download into:
`~/Models/gguf/gemma4/gemma-4-26B-A4B-it-Q4_K_M/`

Example:
```bash
hf download ggml-org/gemma-4-26B-A4B-it-GGUF gemma-4-26B-A4B-it-Q4_K_M.gguf \
  --local-dir ~/Models/gguf/gemma4/gemma-4-26B-A4B-it-Q4_K_M
```

## Notes

- The repo is intended to be safe to publish publicly. Large model files, caches, logs, and pid files are ignored by git.
- The scripts are the portable part. The model payloads are downloaded separately on each machine.
- If a model changes, update the matching folder only and keep the script names the same.
- For llama.cpp models, the start script can enforce a runtime context directly with `--ctx-size`.
- Match the Hermes `context_length` to the selected server. Some MLX launchers record an intended context while others set a KV-cache limit.
