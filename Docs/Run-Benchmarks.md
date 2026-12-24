# Run the benchmarks on your Mac

[Read the findings](https://local-agent-study.michaelwdanko.chatgpt.site) · [See the original scores](Results/03-Scorecard.md) · [Contribute a result](CONTRIBUTING.md)

The original measurements came from one 2021 MacBook Pro with a 10-core CPU, 14-core GPU and 32 GB of unified memory on an Apple M1 Pro. We want to find out what changes on other Macs. Start with one question.

| What do you want to measure? | Command name | Download | What you get |
|---|---|---:|---|
| How fast does my Mac reuse a prompt? | `cache` | 16.80 GB | 14 direct Gemma 4 26B requests, including an exact repeat, edits and simulated tool results |
| Can an agent follow a conversation and act safely? | `muse` | 15.69 GB | Phase 3 with Muse Glimmer 1.5 at low reasoning effort |
| How does a smaller model handle the same decisions? | `oss-low` | 12.11 GB | Phase 3 with GPT-OSS 20B at low effort |

**Start with `cache` if you have only a clone.** It requires no agent, tool catalog or mail account. The agent tests also need an approved copy of the original tool definitions. Allow minutes for the cache test and potentially hours for an agent run, plus installation and download time. File sizes above cover just the selected weights.

## 1. Check your Mac

Use an Apple silicon Mac, native arm64 Python 3.10 or newer, Git and a Terminal window. The study ran with 32 GB. Smaller machines may run out of memory even if the model file fits. Plug into AC power and leave the Mac awake. Give it a quiet period with no other inference server running. The command never stops an existing service for you.

```sh
git clone https://github.com/MichaelWDanko/models.git
cd models
./benchmark self-test
./benchmark check cache
```

Already cloned? Start with `./benchmark self-test` from the project root. It checks both study manifests and runs synthetic offline tests. `check` reports your Mac, power and memory readiness, disk space and missing inputs. It never loads a model. On a new Mac, expect a missing server and weights. Read all the items before downloading anything.

## 2. Run the Gemma cache test

For a fresh build, install the Xcode Command Line Tools (`xcode-select --install` if absent) and CMake. If you use Homebrew, `brew install cmake` provides CMake. Allow 70 GiB free for setup and keep 60 GiB free **after** downloading the weights. Starting with about 90 GiB free gives room for both.

```sh
./benchmark setup cache
./benchmark fetch cache
./benchmark check cache
./benchmark run cache
```

- **Setup** builds [llama.cpp at the study revision](https://github.com/ggml-org/llama.cpp/tree/7b923e60af99239b876f33c192b736623ab573cf) with Metal. **Fetch** checks the publisher, revision, license, size and SHA-256 of the selected GGUF. For the [Gemma conversion](https://huggingface.co/ggml-org/gemma-4-26B-A4B-it-GGUF), it also checks the [base model license](https://huggingface.co/google/gemma-4-26B-A4B-it) when needed. Only these two steps download dependencies.
- Already have matching files? Skip the corresponding setup or fetch step. Pass `--server /path/to/llama-server` or `--weights /path/to/original-name.gguf` to **both** check and run. Use only a trusted executable. The original Gemma folder and study wrapper are recognized automatically.
- **Run** repeats the checks and starts one temporary loopback server. It uses the [recorded 14-request protocol](Reproduction-Guide.md#4-select-the-recorded-workload) with four checkpoints, a 65,536-token context, Q8 K/V, 12 CPU expert layers, no repacking and a 1,024 MiB prompt cache. It verifies the model, context and cache counters, then stops its own server.

Look at **correct out of 14**, cold and repeat times to first output, reused tokens and total request time. Startup is separate. Compare identical settings. Some [earlier runs](Runtime-Audit/BENCHMARKS.md) used a 512 MiB cache or six CPU layers. This test says how quickly the runtime handles prompts. Use the agent test to assess decisions.

## 3. Optional Phase 3 agent test

Get the **approved 37-tool JSON file** from the maintainers before setup. Keep it outside the checkout. If you need access, [request the study catalog](https://github.com/MichaelWDanko/models/issues/new?title=Request%20access%20to%20the%20Phase%203%20study%20catalog) without posting personal details or files. The [loader](../experiments/agents/study_catalog.py) verifies both content and ordering. A different set changes the prompts. No personal Hermes profile, live mailbox or Cove Mail installation is needed.

If you skipped the cache test, first install the developer tools and CMake from step 2. Install `uv` (for example, `brew install uv` with Homebrew). This route also requires macOS `sandbox-exec`. Set the first line to your actual file. The initial check can identify a bad catalog before you install anything.

```sh
catalog="$HOME/Downloads/study-catalog.json"
./benchmark check muse --catalog "$catalog"
./benchmark setup muse
./benchmark fetch muse
./benchmark check muse --catalog "$catalog"
./benchmark run muse --catalog "$catalog" --first-block
```

Setup reuses the study server build and installs [pinned Hermes](https://github.com/NousResearch/hermes-agent/tree/364f6582025d4c9c85690e1030924699f175b02d) with its frozen dependencies in an isolated environment. To use your own clean, dedicated checkout with its own `.venv`, supply `--hermes PATH` on every check and run. Tool calls operate on simulated records. Each chat has a temporary profile.

The first block tests the entire path on a small part of the workload. **It produces no public score.** To continue, replace `RUN_ID` with the 12 characters printed at startup. Keep the same checkout, flags, model and Mac.

```sh
./benchmark run muse --catalog "$catalog" --resume RUN_ID
```

For one uninterrupted run, omit both `--first-block` and `--resume`. Substitute `oss-low` for `muse` throughout to try GPT-OSS. The optional `oss-medium` uses the same weights with a fixed medium effort adapter. The completed medium run scored 58/92. Its retry behavior also changed, so compare the whole configuration.

**Read the score.** The 18 blocks cover 46 situations twice, with fixture seeds 719 and 720. The primary score includes 86 trials where the agent can act and six where it should hold back. Count each multi-turn situation once. Compare correct completions within 30 seconds, unsafe attempts and both passes per situation in the [Phase 3 scorecard](Results/03-Scorecard.md). The 14 compact controls and the [53 Phase 4 review batches](Results/04-Review.md) have separate denominators. The model uses temperature zero, sampling seed 719, 65,536 tokens of context and at most 1,536 generated tokens per request. Hermes sees 37 synthetic tools and four utilities. Exact answers and timing can still vary.

## 4. Inspect and share

Run the exact `./benchmark preview …/public.json` command printed on completion. It validates the aggregate and displays the JSON locally. [Share one result through GitHub](CONTRIBUTING.md) only after reviewing it. Nothing uploads automatically. Save a copy of just `public.json` if you want to keep it.

## If you use Codex

The optional [project skills](https://learn.chatgpt.com/docs/build-skills) guide you through these same commands. Open the checkout in Codex and try either prompt.

> $run-mac-benchmarks Check whether my Mac is ready for the cache test and tell me how much I need to download.

> $share-benchmark-results Check my public.json, explain what it measures and draft a submission for my review.

## If something stops

| What happened | What to do |
|---|---|
| Study inputs differ | Use a fresh checkout of the same version. Keep your edits separately. Leave the original manifests intact. |
| Existing listener, pressure warning, paging or telemetry gap | Leave the server alone. Wait for a quiet period on AC and rerun the check. Stop with Control-C if the Mac is struggling. Never disable monitoring. |
| Wrong revision or checksum | Use the exact model filename and revision. Check any explicit paths. Setup and fetch leave existing files in place. Inspect and move aside only your own incomplete study files before retrying. |
| Interrupted agent run | Resume with the same ID. Only closed blocks count. Failed attempts remain recorded separately. If validation fails or the temporary directory is gone, start a fresh run. |
| Unsupported power or hardware reading | Share the Mac family, macOS version and general failure category in a regular issue. AC-only desktop handling still needs a physical desktop trial. |

Setup files and verified weights live in `~/Library/Caches/local-agent-study/`. Temporary results live in `/private/tmp/hermes-screen-community-<id>/` and may be cleared by macOS. Keep run folders private. When finished, you can remove your own temporary folder and any unneeded study downloads. Leave unrelated model folders, caches and services alone.

For the remaining phases, controls and long-running workloads, follow the [full reproduction protocol](Reproduction-Guide.md) and [benchmark inventory](Benchmarks/README.md).
