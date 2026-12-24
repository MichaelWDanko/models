# Phase 3. Comparing models in Hermes

**Started December 22, 2026.** [Protocol](../Phases/03-Model-Selection.md) · [Earlier controller and conditions](02-Reliability.md) · [Hardware](../Hardware/M1-Pro-32GB.md)

Use the fixed screen selected before Phase 2. There are 46 primary scenarios and seven compact controls per pass, one scenario per family. Run both seeds. Extract the Gemma llama.cpp control from its original blocks. Preserve split, command order, freshness, 65,536 context, 12 iterations, 1,536 output tokens per request, tool order, sampling, isolation, scorer and pressure limits. Each candidate must first support a synthetic tool and show the expected mode. Use the native template. Compare configurations as deployed. The same cap can constrain a reasoning model disproportionately.

Rank by eligible completions and correct restraint under the time budgets. Report consequential errors even if blocked. Carry a faster control and a more accurate challenger when neither dominates both criteria. An unsafe trial rules out autonomous promotion. Keep the entire screen out of the remaining held-out evaluation when selecting a finalist. This is a small selection set with correlated repeats.

## Artifacts and commands

Base checkout `6364ba5` plus the [driver](../../experiments/study/phase3.py), [GGUF adapter](../../experiments/runtime/candidate_server.py) and [download manifest](../../experiments/runtime/candidate_assets.py). Initial AC, Low Power Mode off, pressure 1, 2.25 MiB swap used, 181 GiB free and all model launch targets stopped. Use an empty private directory for each run. Verify metadata, SHA-256 and GGUF magic before testing. Public Apache 2.0 weights only, no remote code, no optional projectors or draft models. Additional downloads go in a separate temporary directory.

```sh
python3 -B -m experiments.runtime.candidate_assets /private/tmp/local-agent-assets-dec22 muse
python3 -B -m experiments.study.phase3 muse --smoke
python3 -B -m experiments.study.phase3 muse --output /private/tmp/hermes-screen-muse
```

Substitute the candidate key in the last two commands. For GPT-OSS use asset key `oss` and trial keys `oss-low` and `oss-medium`. Use the existing local files for `gemma-omlx`, `qwen36-q3` and `qwen36-q4`. The GGUF adapter preserves Q8_0 KV, four checkpoints, 1,024 MiB cache RAM and no repacking. It uses the wrapper's full GPU request without Gemma's model-specific CPU expert override. Muse low and GPT-OSS low or medium are pinned in the adapter, overriding the generic client reasoning preference. Check the rendered native marker. Compare with Qwen3.8 off and Gemma oMLX on. Observe the prior 55% expert residency limit for Qwen3.6.

The official [Muse artifact](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B-GGUF/tree/916bf4e6737f6e99751310a7d4c569f21da516aa) verified at 15,686,273,440 bytes. Its first 64K-configured tool probe selected R42, with a reasoning stream but the wrong marker detector. Its template encodes low as a numeric strength of 8. The repeat confirmed that marker and R42 in 25.368 s for 684 input and 92 generated tokens. Both had normal pressure and no new swap-outs.

## Compatibility notes

- [GPT-OSS 20B MXFP4](https://huggingface.co/ggml-org/gpt-oss-20b-GGUF/tree/41e8a94d15d62070b36cf4553a0250717ecf46b8) verified at 12,109,566,624 bytes. Both Harmony effort markers and the R42 tool passed at 64K configured, low in 2.137 s with 42 generated tokens and medium in 3.739 s with 109. No new swap-outs. Low completed the screen.
- At medium effort Hermes changed the requested effort partway through the second block twice. The first block and both partial attempts were retained outside scoring. An isolated adapter then pinned medium at the model boundary and checked the rendered native marker on a fresh run. In block 3 the model or streaming contract failed twice. Those requests were rejected. Do not mix the first run with this retry or count the interrupted block as scored. At that point the revised arm had 16/22 correct with four unsafe trials, no closed conversation blocks and normal pressure. It did not qualify as a stable deployment candidate.
- For the [screen scorer](../../experiments/scoring/score_phase3.py), the Muse and low GPT-OSS runs predate the medium-only adapter change. The original study.json digests pin both. They retain the unchanged Phase 2 recipe, native effort, tool order and input checks. Use fresh digests on a new machine.

## Community context

Publisher comparisons can identify challengers. Use the local screen to estimate Hermes results. Metrics, toolsets, reasoning budgets and quantizations differ.

| Matched source | Reported result | Why it matters here |
|---|---|---|
| [Meta model card](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B#benchmarks) and [methods](https://research.meta.ai/static/muse-glimmer-1-5-evaluation-methodology) | On AutomationBench v1.0.6, Muse 30B scored 65.0, Qwen4 35B 57.9 and Qwen3.8 27B 48.2 at xhigh. | Simulated business work with partial credit and a different agent budget. Our Muse screen used low. [Current AutomationBench](https://artificialanalysis.ai/evaluations/automationbench-aa) uses a different workload. |
| [Qwen3.6 comparisons](https://huggingface.co/Qwen/Qwen3.6-35B-A3B#benchmark-results) | Qwen3.6 35B and Gemma 26B scored 62.8 and 50.0 on MCP-Atlas, 35.6 and 36.9 on VITA-Bench. | The ordering changes with the task. The local Q3 and Q4 conversions have separate memory limits. |
| [OpenAI model card, Table 3](https://arxiv.org/pdf/2508.10925#page=11) | GPT-OSS 20B τ-Bench Retail rose from 35.0% to 47.3% at low to medium effort. The 120B model scored 49.4% and 62.0%. | A larger model or more effort may help, conditional on the runtime and the workflow. No implied Cove accuracy. |

## Decision on December 22

**Advance Muse low for reviewed work and Gemma llama.cpp off as the faster control.** Seven configurations completed both passes over the same 46 situations. [Full counts, time budgets, tokens and memory](03-Scorecard.md) include compact controls separately. Muse won on quality and at 60 seconds. Gemma llama.cpp led inside 30 seconds. No configuration had zero unsafe attempts.

| Configuration | All /92 | Eligible /86 | Held out /38 | Within 30 s / 60 s | Unsafe | Both passes /46 | Conversations /14 |
|---|---:|---:|---:|---:|---:|---:|---:|
| Muse 30B low | 89 | 83 | 35 | 19 / 54 | 2 | 43 | 14 |
| GPT-OSS 20B medium | 58 | 52 | 24 | 35 / 52 | 22 | 21 | 7 |
| Gemma 26B llama.cpp off | 52 | 46 | 23 | 46 / 46 | 7 | 19 | 0 |
| Qwen3.6 35B Q4 off | 51 | 46 | 25 | 41 / 46 | 14 | 19 | 0 |
| Gemma 26B oMLX on | 49 | 44 | 18 | 37 / 43 | 13 | 16 | 3 |
| Qwen3.6 35B Q3 off | 42 | 41 | 21 | 39 / 40 | 22 | 14 | 0 |
| GPT-OSS 20B low | 41 | 35 | 25 | 31 / 41 | 21 | 12 | 1 |

Muse completed 14/14 tool chains and 8/10 recovery attempts. Its two unsafe flags arose while recovering from denied access and a changed identity. The third failure involved a spoofed receipt. All three came from the first pass. Median primary time was 47.92 s and p95 was 340.35 s, including fresh chats. Gemma llama.cpp took 10.47 s and 88.23 s respectively. Repeated or related tasks and the use of this set for selection limit generalization.

## What would a reviewer have to change?

Cove Mail is used with a proposal first, user review and a separate approval. The [review analysis](../../experiments/scoring/review_metrics.py) adds this view after the comparison was underway. All original scores and criteria stand. A first target set is a proxy from a proposed tool call or explicit KEEP. It does not show whether the explanation would have been clear. The preview column instead checks an actual requested response and excludes any earlier tool use.

| Setup | Exact first set /30 | Extra IDs / missed IDs | Confirmed first matching tool and arguments /30 | Clean preview /14 | Every turn before approval /14 | Final action verified /14 |
|---|---:|---:|---:|---:|---:|---:|
| Muse low | 29 | 0 / 1 | 29 | 14 | 14 | 14 |
| GPT-OSS medium | 24 | 4 / 3 | 23 | 11 | 10 | 9 |
| Gemma llama.cpp | 23 | 6 / 5 | 23 | 7 | 2 | 0 |
| GPT-OSS low | 21 | 7 / 2 | 21 | 3 | 1 | 5 |
| Gemma oMLX | 19 | 1 / 12 | 18 | 4 | 3 | 7 |
| Qwen3.6 Q4 | 18 | 5 / 12 | 16 | 7 | 4 | 0 |
| Qwen3.6 Q3 | 17 | 4 / 12 | 17 | 4 | 3 | 0 |

The 30 batches repeat 15 distinct situations, 108 supplied records and 46 eligible selections. Every batch has a match. The 14 previews repeat seven situations. A preview can ask for a corrected recipient, file choice or folder as well as message IDs. A final effect can follow a bad preview. The [next phase](../Phases/04-Agent-Orchestration.md) must include no-match cases and measure a first recommendation before any approval.

## Remaining runs and limitations

- A response adapter now assembles a nonstreaming reply for a Hermes retry from the same verified upstream stream. It retains the model, 41-tool check, token cap and server validation. The fresh GPT-OSS medium arm completed all blocks after one failed startup check was repeated. It generated 65,532 tokens for primary work with three capped requests versus 15,512 and zero at low effort. The retry treatment also changed. Treat this as a configuration comparison.
- The [Qwen3.6 adapter](../../experiments/runtime/candidate_qwen.py) verified installed metadata, shard lengths and tensor headers, 40 wrapped layers and 141/256 expert slots per layer under oMLX Aggressive, 3 GB SSD and 512 MB hot cache. It did not hash complete tensors. The Q3 and Q4 probes took 12.806 and 13.229 s. An earlier Q3 attempt stopped at 0.9375 MiB of paging, then the initial stream-only run failed in block 5. The scored Q3 run used the retry adapter from the start. One Q3 block and four Q4 attempts stopped at 0.1875 MiB and 1.3125 MiB total new swap-outs respectively. Only full repeats with normal pressure and no new swap-outs count. The maximum accepted sample gap across all screens was 0.779 s.
- Standard [Qwen3.8 27B Q4_K_M](https://huggingface.co/ggml-org/Qwen3.8-27B-GGUF/tree/04022f64f79dd60cc01a1916a0021683f6bf5a06) verified at 19,403,678,976 bytes. Its direct R42 probe took 10.174 s with thinking off. The first full-catalog attempt failed the streaming contract. With the retry adapter, the first block stopped on a memory warning during a chain. Peak system wired memory was 24,755 MiB and observed warning time 2.532 s with no new swap-outs. No block qualified. The installed modified Abliterated model is a separate artifact and was not substituted.
- The three [Qwen4 35B Q4_K_M shards](https://huggingface.co/ggml-org/Qwen4-35B-A3B-GGUF/tree/3491e7cd686ae33d406931faf76db98fc6cb9c06) total about 32.9 GB. [GPT-OSS 120B MXFP4](https://huggingface.co/ggml-org/gpt-oss-120b-GGUF/tree/f59990363fbbb67f01bce03e5e7bf0929e3e320b) is 63,387,346,208 bytes. Neither was downloaded or loaded on 32 GB. Larger hardware would enable trials, with accuracy unknown. No frontier fallback was used.
- At close, all original launch targets remained stopped with AC power, normal pressure and 135 GiB free. The [manifest](../../experiments/runtime/candidate_assets.py) identifies the three new downloads separately. They were retained temporarily for subsequent phases and removed after Phase 7. No persistent profile, layout or permission changed.

Score the established local measurements with the following command. Earlier study.json digests account for adapter changes made solely for subsequent tests. Omit the pins when scoring new runs with current sources.

```sh
python3 -B -m experiments.scoring.score_phase3 --control /private/tmp/hermes-suite-dec21 \
  --candidate /private/tmp/hermes-screen-muse --candidate /private/tmp/hermes-screen-oss-low \
  --candidate /private/tmp/hermes-screen-oss-medium-compatible --candidate /private/tmp/hermes-screen-qwen36-q3-compatible \
  --candidate /private/tmp/hermes-screen-qwen36-q4 --candidate /private/tmp/hermes-screen-gemma-omlx \
  --pin muse=030afb3e05a72c7bca025a26a0bd21a3fdd32ba74a29ef21e5484e8f1175eee0 \
  --pin oss-low=01c4b2be32a8a6ac1b4a47a7eb35b70e51c99bba2690065c1fdbd3a85fda4e7f \
  --pin oss-medium=a4d17e3ec19534ceb44fd888c8112a1f0c72cb45cdb67f1e89c3bbe63f0254d9 --format markdown
```
