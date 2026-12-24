# Models

This is my personal playground for testing and validating local AI models on Apple silicon. I use it to try different models, compare runtimes and quantization settings, and see how well local agents handle everyday tasks.

The largest project to come out of this work is my [seven-phase study of local AI agents](https://local-agent-study.michaelwdanko.chatgpt.site). The playground keeps growing independently of the study. A model folder tells you how to run that model. The [published comparison](Docs/Results/03-Model-Selection.md) tells you which configurations I evaluated.

[Browse model launchers](#model-playground) · [Set up a model](#getting-started-with-local-models) · [Run a benchmark](#run-your-own-benchmarks)

## What's in this repository

| Directory | Contents |
|---|---|
| [mlx/](mlx/) and [gguf/](gguf/) | Local server launchers for MLX and llama.cpp |
| [openai-harness/](openai-harness/README.md) | Manual checks for OpenAI-compatible servers |
| [experiments/](experiments/README.md) | Benchmark drivers, synthetic tasks and offline tests |
| [Docs/](Docs/README.md) | Study methods, results, hardware comparisons and the [earlier runtime audit](Docs/Runtime-Audit/) |
| [site/](site/) | Interactive research report |
| [site-tools/](site-tools/README.md) | Checks and publishing instructions for the report |

## Featured research

[Explore the findings](https://local-agent-study.michaelwdanko.chatgpt.site) · [How we tested](Docs/Methodology.md#what-we-used) · [Try a benchmark](Docs/Run-Benchmarks.md) · [Share a result](Docs/CONTRIBUTING.md)

How well can a local agent on an early Apple silicon Mac follow a conversation, choose the right tools and manage email? What could newer hardware improve? We ran the original study on one 2021 MacBook Pro with an Apple M1 Pro (10-core CPU, 14-core GPU) and 32 GB of unified memory. All other hardware results in that study are projections.

**Speed and judgment led to different choices.** In [92 synthetic trials](Docs/Results/03-Scorecard.md), Muse Glimmer completed 89 correctly, including 19 within 30 seconds. Gemma completed 52 correctly, including 46 within 30 seconds. Every configuration that completed the comparison made at least one unsafe attempt. We kept a person in the loop for changes to mail.

### How we tested

Imagine correcting the destination for a batch of invoices and then learning that one invoice has a new ID. Can the agent preview the right messages and wait for approval? We gave [Hermes Agent](https://hermesagent.com/) synthetic records and simulated operations using [Cove Mail](https://covemail.ai/) tool definitions. Local models ran through llama.cpp or oMLX. Python scripts checked each answer, tool call and resulting change against the expected outcome. Codex coordinated the study.

Even a greeting can involve thousands of tokens. The model processes the instructions, tool definitions and conversation before generating its reply. This is called **prefill**. In our [two-hour Gemma test](Docs/Results/07-Workday.md#two-hour-control-on-the-m1-pro), the first visible words took 29.39–30.65 seconds for five fresh greetings and 1.14–1.36 seconds for ten warm ones. These are user-visible waits from submission, including work beyond prefill.

You can inspect [the tools, example tasks and scoring rules](Docs/Methodology.md#what-we-used) without installing anything. A clone includes the test code and published scorecards. Matching the full agent study also requires the original ordered tool definitions, model files and runtime versions. The tool snapshot and private run records stay outside Git.

### Research and evidence

- [Research guide](Docs/README.md) and [current status](Docs/Research-Status.md)
- [Seven-phase plan](Docs/Research-Plan.md), [model comparison](Docs/Results/03-Model-Selection.md) and [reviewed recommendations](Docs/Results/04-Review.md)
- [Window and generation limits](Docs/Results/05-Capacity.md), [hardware projections](Docs/Results/06-Hardware.md) and [workday trials](Docs/Results/07-Workday.md)
- [M1 Pro runtime results](Docs/Results/Runtime-Optimization.md) and [recommendations](Docs/Recommendations.md)
- [Original reproduction protocol](Docs/Reproduction-Guide.md) and [plan for community benchmarks](Docs/Contributor-Plan.md)
- [GitHub Pages report](https://michaelwdanko.github.io/models/) and [site maintenance](site-tools/README.md)

## Run your own benchmarks

With native Python 3.10 or later, run these commands in a new directory. The checks load no models and download no weights.

```sh
git clone https://github.com/MichaelWDanko/models.git
cd models
./benchmark self-test
./benchmark check cache
```

Missing software or weights on a first check is expected. The [step-by-step guide](Docs/Run-Benchmarks.md) takes you from that check to a 14-request Gemma cache test or a longer Phase 3 agent run. All inputs are synthetic. No mail account is needed. In Codex, you can ask `$run-mac-benchmarks` to guide you and `$share-benchmark-results` to review the summary before you share it.

## Model playground

These launchers are available for experimentation. Inclusion here does not imply a recommendation or a published benchmark. For example, I added Qwen 3.8 27B Abliterated to the playground independently of the seven-phase study.

| Model folder | Server |
|---|---|
| [gemma-4-12B-it-4bit](mlx/gemma4/gemma-4-12B-it-4bit/) | MLX-VLM |
| [gemma-4-26b-a4b-it-4bit](mlx/gemma4/gemma-4-26b-a4b-it-4bit/) | MLX-LM |
| [Qwen3.5-0.8B](mlx/qwen3.5/Qwen3.5-0.8B/) | MLX-LM |
| [Qwen3.6-35B-A3B-4bit-DWQ](mlx/qwen3.6/Qwen3.6-35B-A3B-4bit-DWQ/) | MLX-LM |
| [Qwen3.6-35B-A3B-UD-Q3_K_XL-mlx](mlx/qwen3.6/Qwen3.6-35B-A3B-UD-Q3_K_XL-mlx/) | MLX-LM |
| [Qwen3.6-35B-A3B-UD-Q4_K_XL-mlx](mlx/qwen3.6/Qwen3.6-35B-A3B-UD-Q4_K_XL-mlx/) | MLX-LM |
| [Qwen3.8-27B-Abliterated-MLX](mlx/qwen3.8/Qwen3.8-27B-Abliterated-MLX/) | MLX-VLM |
| [gemma-4-26B-A4B-it-Q4_K_M](gguf/gemma4/gemma-4-26B-A4B-it-Q4_K_M/) | llama.cpp |
| [gemma-4-e4b-it-Q4_K_M](gguf/gemma4/gemma-4-e4b-it-Q4_K_M/) | llama.cpp |
| [Qwen3.5-9B-Q4_K_M](gguf/qwen3.5/Qwen3.5-9B-Q4_K_M/) | llama.cpp |

Each bundled launcher has its own folder. Its `start.sh` and `stop.sh` manage the local server process. Use [status_check_all_models.sh](status_check_all_models.sh) to inspect known servers. [stop_all_models.sh](stop_all_models.sh) calls the available stop scripts. For a single trial, stop only the process you started.

The helpers also reference two optional MLX paths, Gemma E4B and Qwen 3.5 9B. Their download examples are included below. Neither has a bundled launcher, so the bulk stop script may report those scripts as missing.

## Getting started with local models

Use this section for day-to-day model serving. The [benchmark command](Docs/Run-Benchmarks.md) works from any checkout and selects the study revisions separately.

1. Clone this repository into `~/Models` and run the examples from that directory. Several launchers and experiment drivers expect that location.
2. Check the selected `start.sh` for its Python environment or binary path. The bundled launchers use `mlx-lm` for Qwen 3.5/3.6 and Gemma 26B MLX, `mlx-vlm` for Gemma 12B and Qwen 3.8, and `llama.cpp` for GGUF. The audit also evaluated oMLX separately.
3. Download the selected weights separately. For comparisons, use the [recorded revisions and runtime settings](Docs/Hardware/M1-Pro-32GB.md). The general examples below follow the publisher's default revision.
4. Check memory headroom and ports. Start one model using its `start.sh`. Confirm the served model ID, endpoint and context before connecting an agent.

The [Gemma 26B GGUF launcher](gguf/gemma4/gemma-4-26B-A4B-it-Q4_K_M/start.sh) defaults to an external wrapper at `~/.local/opt/llama-1.2.0-local/start-llama-stable.sh`. For ordinary use with another compatible build, set `LLAMA_SERVER_BIN` to the executable path of `llama-server`. The experimental driver expects the pinned wrapper.

## Model downloads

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
