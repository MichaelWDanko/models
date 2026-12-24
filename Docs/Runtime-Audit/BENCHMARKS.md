# Local benchmark record

This is the detailed runtime audit. The December 19 phase names refer to that earlier investigation. The [seven-phase agent study](../Research-Plan.md) has a separate [status record](../Research-Status.md).

All timings in seconds unless noted. Compare within a block. Historical summaries were reconstructed from the two December 19 audit PDFs, launcher source and retained session evidence. Raw benchmark directories were removed. The April [notes](OPTIMIZE_PLAN.md) used different prompts and are not controlled before/after evidence. See [interpretation](FINDINGS.md) and [pending work](OBJECTIVES.md).

## Before and after on the same M1 Pro

**Astra 6.3 and the 32 GB MacBook Pro.** The question for a future article is how much useful work an existing laptop can do after software tuning. The investigation traced missed cache hits in llama.cpp, measured time inside and outside the model, and tested changes against fresh synthetic answers. Gemma ran the local inference. The timings measure changes to that setup. The historical rows come from earlier sessions and do not establish which assistant version conducted each step.

| Trial and change | Before | After | Difference | What stayed correct and what it cost |
|---|---:|---:|---:|---|
| Dec 19 · Gemma 26B, same 523-token repeat, b8660 to b13368 | 1.984 s | 0.132 s | 93.3% less time to first output | Reuse rose from 0 to 518 tokens. Cold latency stayed near 2 s. Historical 8K control, 256 MiB RAM. |
| Dec 19 · 14-task assistant suite, combined runtime and launcher changes | 22.94 s | 15.63 and 15.60 s | About 32% less total time | 12/14 both ways. One baseline, two revised runs. The new runtime is in the standard launcher. Several settings changed together. |
| Dec 20 · Changed tool result, two to four checkpoints | 3.503 s | 0.848 s | 75.8% less time to first output | All answers reflected the change. Reuse rose from 0 to 650 of 697 tokens. Six CPU expert layers, one baseline and three trials. A deeper branch still missed. |
| Dec 20 · 14-request cache test, twelve to six CPU expert layers | 35.455 s | 29.655 s | 16.4% less total time | Three runs each, 14/14 every time. Four checkpoints fixed. The faster setup used 2.79 GiB more peak wired memory. |
| Dec 20 · Hermes, tool discovery to 14 direct definitions | 81.843 s | 53.366 s | 34.8% less time for six mail tasks | 6/6 in each isolated session. Actual tool calls stayed at nine. Model calls fell from 18 to 15. The first greeting took 15.22 vs 32.67 s. |
| Dec 20 · Hermes after three interruptions, 512 to 1,024 MiB prompt RAM | 134.36 s | 29.27 s | 78.2% less total time | Same 18 model inputs and nine correct tool calls in each arm. Extra 512 MiB allowed. One pass per setting, including 768 MiB at 134.14 s. |
| Dec 19 · E4B shorter context and lower prompt RAM limit | 2,078 MiB | 286 MiB | 86.2% less GPU KV storage | Warm first text stayed at 2.02 vs 2.03 s. Configured capacity fell from 131,072 to 16,384. A memory saving with no measured speedup. |
| Dec 21 · Gemma 26B after reboot, llama.cpp GGUF to oMLX MLX text-only Balanced | 3.328 s | 2.056 s | 38.2% less time to finish a correct warm tool proposal | Median of the same 13 actions. Both 20/26 overall. Unwanted calls fell from five to one. Model packaging, template, context and runtime all changed. Isolated trials only. |
| Dec 21 · Gemma 26B, oMLX Balanced text, 3 to 9 GB SSD prompt budget | 43.36 s | 18.13 s | 58.2% less time for nine mail proposals after reports | Same 42/42 answers. Four vs nine return proposals within five seconds. Extra 5.89 GiB of temporary SSD space. No changes to Hermes. |
| Dec 21 · Hermes, discovery, llama.cpp to oMLX | 212.48 s | 172.86 s | 18.6% less time for 20 lookups | Both completed all 20. First-pass success rose from 19 to 20. Across separate action tasks, completion fell from 14/16 to 4/16. Test settings only. |
| Dec 21 · Hermes on llama.cpp, discovery to all 41 definitions up front | 9/16 | 16/16 | Seven more actions correct on the first attempt | Both attempted an unwanted archive. The first lookup took 80.82 s vs 41.75 s. [Profile updated after the trial](#cove-mail-gemma-profile-change). |

**What this feels like in Hermes.** You can ask for an updated tracking code after doing something else. Raising the RAM limit let Hermes look it up again and show the new answer in 6.21 s instead of 36.44 s. The old result was never used as a substitute for checking. Starting a new conversation is a different problem. A new chat still took about half a minute for its first answer.

If you open a chat to make one lookup and leave, the shorter list of instructions with discovery can save time up front. If you sit down to work through several messages, sending the 14 definitions once saved about 28 seconds across the six lookups. Count the opening greeting too and the saving shrinks to about 11 seconds. Those measurements use test messages. Starting the CLI and waiting on a real provider can add time.

The two 14-item suites measure different things. The first tests assistant tasks, the second tests reuse of changing inputs. Do not combine the percentages. The December 20 comparisons above are isolated trials. The approved 1 GiB setup is now standard. The [post-change check](#2026-12-20--standard-launcher-after-approval) took 30.07 s for the same three interrupted tasks on port 8082. There is no matched baseline for the entire old launcher. The detailed blocks below give the exact workloads, sample counts and failure cases. Time saved equals the difference divided by the baseline. Medians use unrounded values where available. Cold versus warm describes the state of a cache, never a configuration change on its own.

## 2026-12-19 · Phase One

M1 Pro 32 GB, macOS 26.6, Low Power Mode enabled. The E4B Q4_K_M change on llama.cpp b8660 reduced context 131,072 to 16,384, GPU KV buffers 2,078 to 286 MiB and RAM prompt-cache limit 8,192 to 512 MiB. Warm Hermes first text 2.02 vs 2.03. Memory savings, no material latency gain.

Gemma 12B 4-bit MLX-VLM 0.7.12 showed 5.20 cold / 0.24 warm at 501 tokens, 10.45 / 0.27 at 1,013 and 22.64 / 0.61 for 2,030-token Hermes input. Restart restored 500/501 with one disk hit. A 48-token margin and 3 GiB SSD reduced two-file time from 56.04 to 12.69, then 8.55 on repeat. Original launcher lacked this setup.

## 2026-12-19 · Phase Two

Same Mac, rebooted, Low Power Mode off, initially zero swap used. One synthetic 14-task matrix per candidate unless specified. All six made 6/6 expected simulated calls. First-token medians use loaded models and roughly 523-token requests, three repetitions. RSS is peak process GiB. Configured context is not actual input length.

| Model / runtime | Context | RSS | Cold / repeat | Decode tok/s | Correct | Total |
|---|---:|---:|---:|---:|---:|---:|
| Gemma 26B Q4_K_M / llama.cpp 1.2.0 | 64K | 17.7 | 1.633 / 0.135 | 34.8 | 12/14 | 15.60 |
| E4B Q4_K_M / b8660 | 16K | 5.7 | 1.790 / 0.053 | 28.3 | 8/14 | 18.13 |
| Qwen 3.5 9B MLX 4-bit / oMLX 0.8.7 | 64K | 6.7 | 3.797 / 0.135 | 29.5 | 12/14 | 25.36 |
| Qwen 3.5 9B Q4_K_M / b8660 | 16K | 6.2 | 3.144 / 0.132 | 15.8 | 12/14 | 30.49 |
| Gemma 12B 4-bit / oMLX 0.8.7 | 16K | 7.4 | 5.687 / 0.308 | 18.3 | 12/14 | 34.43 |
| Gemma 12B 4-bit / MLX-VLM 0.7.12 | 16K | 7.3 | 5.852 / 0.954 | 19.4 | 12/14 | 40.36 |

- Same [26B weights](https://huggingface.co/ggml-org/gemma-4-26B-A4B-it-GGUF/tree/4006d4d95819e0a4975eae220762f1552dc2f699), 8K context, 256 MiB prompt cache. b8660 cold / repeat / changed ending 2.048 / 1.984 / 2.050, zero reused on three repeats. b13368 (two trials) 2.083 / 0.132 / 0.933, reused 518/523 and 262/523. Original matrix 22.94, 0/2,908 input tokens reused. Combined 64K optimization 15.63 and 15.60, 32% less time, unchanged score, prompt throughput 258 to 322 tok/s. Some short changed endings still missed.
- Updated 26B document question reused 4,073/4,090 in 0.327 vs 13.45 cold. Growing to 8,180 took 18.91 with 4,069 already cached, then 0.354 with 8,163 cached. Simulated 24-tool prompt 13.95 to 0.25, reused 3,872/3,883.
- Restricted Hermes, four file schemas. Literal greeting 1,901 tokens (727 system, ~1,156 tools/format, ~17 template, 1 user). New process 1,900 reused, model first text 7.057 to 0.072, total 22.40 including cold gateway vs 4.09. Different question reused 1,891/1,907. Warm interactive greetings finished in 1.07 to 1.36. Not a full Cove Mail prompt.
- 15-turn session, 22 requests, no title calls, 59,525/63,209 reused, 39.70 active, median 1.58, strict 12/15. Two skipped fresh reads and one arithmetic failure. Two-read task 3.96, missing-file recovery 4.45. Separate schema test 0/3 to 3/3 valid correct classifications. Tool relay buffered responses. Simulated Cove Mail routing succeeded with a scripted model. The tiny launcher fixture reused 585/586. Neither was a live mail test.
- Qwen 9B oMLX 28 short documents at 1/2/3 GiB SSD gave 5/10/10 hits per ten revisits, 45/90/90% reuse, 5.42/2.29/2.01 total. Larger limits used 1.77 GiB. Restart 515/522 restored. 1 GiB extra RAM saved ~0.006 per repeat. Gemma 12B MLX-VLM five restorations at 1/3/5 GiB used 0.73/2.91/3.50 GiB, 13/2/0 evictions, 74.9/97.0/97.7% reuse, 29.13/8.22/8.56 total. Installed 64-token margin restored 454/518 after restart in 1.09 vs 5.85 cold.
- Qwen 9B alone / both resident with E4B / switching scored 15/17 each, 35.16 / 38.27 / 61.54 including startup. Dual residency cost ~5.5 GiB more. This was not a 26B comparison.

## 2026-12-20 · Memory and checkpoint replay

Same Mac, normal desktop applications open, Low Power Mode off, on battery. Initially 1,552 MiB of swap in use and 332,267 cumulative 16 KiB swap-out pages. Machine-wide deltas matter. Fresh one-slot b13368 server per row on loopback 19856, 1,024/256 batch, Metal, Flash Attention auto, 512 MiB RAM prompt cache, reasoning off, temperature 0, seed 42. OS file cache and desktop load varied. Startup includes readiness and endpoint checks. Results are exploratory single passes unless noted.

**26B Q4_K_M.** Would five seconds of warning tolerance change the historical decision? Two checkpoints throughout this initial screen. Each stop was sustained mask 2. Zero new swap-outs or observed allocation errors. Rows are censored. Wall times and number of completed calls cannot rank configurations. The shared first three calls have identical 605-token inputs by length.

| Context / KV / expert placement | Ready s | Passed before stop | Warning phase / seconds | Peak RSS / wired / compressor MiB |
|---|---:|---:|---|---:|
| 65,536 F16 GPU | 11.31 | 3/3 | Changed ending 5.03 | 16,489 / 21,785 / 5,973 |
| 16,384 F16 GPU | 2.72 | 15/15 | Lookup 5.10 | 17,089 / 19,644 / 6,355 |
| 16,384 Q8_0 GPU | 4.55 | 9/9 | Growth 6, 5.05 | 16,565 / 19,397 / 6,115 |
| 16,384 Q8_0 CPU experts in first 12 layers | No | No requests | Loading 5.14 | 16,575 / 13,541 / 11,268 |

Across these three GPU trials, cold first visible text took 2.87 / 2.85 / 3.43 s, exact repeat 0.175 / 0.185 / 0.236 with checkpoint restoration and 600/605 cached, changed final question 2.81 / 2.81 / 2.98 with 0/605. At 16K F16 the follow-up reused 3,400/3,421 in 0.589 s, branching back reused 0/1,322 in 6.11 s. One 666.912 MiB prompt state exceeded the 512 MiB limit and was skipped. F16 to Q8_0 reduced 16K KV buffers from 320+250 to 170+132.81 MiB and the largest observed checkpoint from 200.012 to 106.262 MiB. This alone did not prevent pressure.

**E4B Q4_K_M control.** Can a larger cap recover an older branch? Five growing turns, same 14 scripted requests, 16,375 total input tokens per condition, 16K F16. All 14 exact checks passed in every run. Each had normal pressure, zero new swap-outs, Metal KV 256+30 MiB. Peaks are sampled RSS. Created and dropped counts are server events. Drops count capacity evictions only.

| Cap / most held | Created / dropped / restored | Cached tokens | Branch cached of 1,318 | Branch first s | Median first s | Total request s | Peak MiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2 / 2 | 40 / 27 / 0 | 11,387 | 0 | 3.191 | 0.942 | 15.27 | 5,677 |
| 4 / 4 | 40 / 20 / 0 | 11,387 | 0 | 3.283 | 0.941 | 14.62 | 5,769 |
| 8 / 8 | 40 / 13 / 0 | 11,387 | 0 | 3.212 | 0.954 | 14.60 | 5,827 |
| 16 / 16 | 39 / 5 / 1 | 12,689 | 1,302 | 0.168 | 0.928 | 11.56 | 5,928 |
| Default 32 / 21 | 39 / 0 / 2 | 13,029 | 1,302 | 0.167 | 0.932 | 10.89 | 6,004 |

At 16 versus two, branch latency fell 94.7% and total fell 24.3% with ~251 MiB more peak RSS. Default also reused 340/652 on tool selection. Both were near-identical on the branch. Sequential order and first-load effects confound small differences. E4B’s largest checkpoint was just 20.006 MiB. Its ordinary repeat reused 600/601 even without a checkpoint restore. These scripted turns reuse fixed correct histories. Tool follow-ups are simulated independently of the selection score. This is a different suite from Phase Two.

**26B tradeoff.** Keep 16K Q8_0, CPU experts in the first 12 layers and turn off CPU weight repacking. Test the same five-turn trace as E4B, 16,431 input tokens in a complete run, maximum single request 2,372. This isolates checkpoint count within the reduced-memory setup. Desktop use changed between runs. These totals include all 14 HTTP requests and exclude startup and deliberate waits.

| Cap | Ready s | Correct / submitted | Cached | Changed ending / changed tool result first s | Branch first s | Created / capacity drops / restores | Total s | RSS / wired / compressor peak MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2 | 7.61 | 14/14 | 10,085 | 4.440 / 6.044 | 10.552 | 43 / 29 / 4 | 59.91 | 15,197 / 14,109 / 6,043 |
| 4 | 3.33 | 14/14 | 11,322 | 0.706 / 1.159 | 9.486 | 42 / 18 / 6 | 51.33 | 16,240 / 14,013 / 6,307 |
| 8 | 3.74 | 14/14 | 11,322 | 0.633 / 1.445 | 9.302 | 42 / 12 / 6 | 50.34 | 16,491 / 14,047 / 6,670 |
| 16 | 3.53 | 8/8 then stopped | 7,672 of 10,083 | 0.663 / unrun | unrun | Partial | Censored | 16,525 / 15,530 / 8,399 |
| Default 32 | Skipped after 16 | | | | | | | |

Two, four and eight completed with normal sampled pressure and zero new swap-outs. Sixteen reached the cap on turn five and stopped after 5.06 s of warning without new swap-outs. The automated ladder stopped there. Moving from two to four saved 14.3% overall. Reuse went from zero to 587/605 on the ending and from zero to 650/697 on the updated result. The median first event was nearly unchanged (3.286 vs 3.281 s). Eight added no hits, used 251 MiB more peak RSS and saved 1.9% versus four. No completed condition reused the earlier branch. Tool selection took 5.90 / 5.80 / 6.13 s. A 5 s target is still challenging. A clean short run does not demonstrate endurance.

## 2026-12-20 · Hermes and synthetic mail

Does showing a small tool set directly reduce extra model calls without stale answers? Managed Hermes 1.0.6 (workspace package metadata), Python 3.14.9 environment `22b32ecf0ddc43d7bd560913f6118ea7`, config revision 59. Temporary custom Chat Completions profile, title and memory off, four-turn CLI ceiling. Real Gemma 26B, Q8_0 KV, first 12 layers’ experts on CPU, repacking off, four checkpoints, 512 MiB, 65,536 configured tokens, 680+132.81 MiB Metal KV. The same 16K profile failed three times before inference due to the minimum context check. A separate scripted model only established the routing contract.

Compare default tool discovery with `tools.tool_search.enabled` set to the string `"off"` only in the temporary profile. One cold and two warm independent CLI conversations per row, one gateway per row. The task requires exactly one search, correct arguments and a fresh randomly changed tracking code. Time includes CLI, gateway, inference and tool work, excluding model startup. First content in this test was not separately timed.

| Tool surface / discovery | Correct | Model calls per task | First prompt / warm cached | Cold s | Warm s | Peak RSS MiB |
|---|---:|---:|---:|---:|---:|---:|
| One simplified search, default | 3/3 | 4 | 1,896 / 1,891 | 54.26 | 18.13, 19.03 | 15,198 |
| Same, direct | 3/3 | 2 | 1,470 / 1,466 | 44.78 | 12.28, 10.78 | 16,680 |
| Four read tools, default | 3/3 | 4 | 1,938 / 0 | 45.58 | 28.67, 27.36 | 17,380 |
| Same, direct | 3/3 | 2 | 1,658 / 1,654 | 41.05 | 8.32, 8.40 | 16,761 |

- In the one-tool control, warm median fell from 18.58 to 11.53 s (38%). The first scorer conflated a two-model-call efficiency target with correctness. All default attempts failed that target while still performing one exact MCP lookup and returning the changed code. The runner now separates the two checks.
- The four-tool trial reversed run order. The limited read-only schemas use the field names in Cove Mail source revision `c613d14`, `Sources/CoveMail/MCP/MCPTool.swift`. Search requires an account ID and was tested with an exact subject. Distractors were account list, mailbox list and sender analysis. No real app or personal data. Default discovery invoked `tool_search`, `tool_describe`, then the search. Both repeats logged forced full reprocessing on their initial request. Later requests still benefited from prefix reuse.
- Median warm elapsed 28.015 to 8.358 s (70.2% less). Server-reported prefill plus decode averaged 23.21 vs 3.80 s. The remaining 4.80 vs 4.56 s includes CLI, orchestration, tool, transport and timing differences. It is not a direct measure of pure Hermes overhead. All four conditions recorded normal pressure and zero new swap-outs. These are small samples of the same task with different hidden answers. Neither a large schema set nor broad agent reliability is established.

## 2026-12-20 · Actual input beyond 8K

Could the same 64K, four-checkpoint, 12-layer CPU configuration retrieve an early fact and a later correction? One 900-row synthetic report with three questions. All answers matched exactly. Cold 11,761 tokens, 76.13 s to first visible content (154.5 prefill tokens/s). The two changed questions each reused 11,746/11,760 tokens and processed 14 new tokens, taking 0.467 and 0.490 s to first content. Both logged zero checkpoint restores. Active-prefix reuse sufficed. Over 100.2 s the peak RSS was 17,288 MiB, wired 13,956 MiB and compressor 6,387 MiB. Normal pressure and zero new swap-outs. This proves useful reuse on a repetitive document, not 64K comprehension or all-day headroom.

## Return to service

The original launcher and PID workflow were preserved. The first restart passed readiness, then the listener disappeared when the command finished. A detached start survived a separate PID, model, bind and context check. The original all-GPU 65,536-token server, idle with zero generated tokens, showed mask 2 across a 10.5 s startup sample and again for a 9.2 s sample around one minute later. The second sample peaked at 19,450 MiB wired, 6,082 MiB compressor, 17,783 MiB RSS, zero new swap-outs. After these windows, the machine-wide swap-out counter rose from 332,267 to 346,867 pages (+228.125 MiB). It was flat over the next two checks, with pressure still at 2 and zero serving activity. This was outside the controlled trials. Other applications were active, so the increment cannot be attributed exclusively to Gemma. At 2 min 23 s of server uptime the pressure mask was back to 1 with the same 346,867 swap-outs and the original settings intact. No trial was run on the restored listener. Treat this as idle startup evidence, not proof of failure or a continuous sample between windows.

## 2026-12-20 · CPU placement and checkpoints at the Hermes context size

Can we keep the full configured window and still improve the shorter desktop trials? Fresh process per run on the same M1 Pro, pinned llama.cpp 1.2.0 b13368, Gemma 4 26B-A4B Q4_K_M, 65,536 tokens, Q8_0 K/V, no repack, one slot, 1,024 batch, 256 microbatch, 512 MiB RAM prompt cache, default sliding window. Low Power Mode off. Battery, usual desktop open. Only the number of CPU expert layers and checkpoint limit varied. The normal all-GPU launcher was paused with permission. Each run sums 14 direct requests, five growth turns included, 16,431 input tokens counting reused tokens. Cold process startup excluded. All 112 answers or tool calls matched exactly.

| CPU layers | Checkpoints | Runs | Median request sum (range), s | Median prefill tokens/s | Reused tokens per run | Restores / forced replays | Peak wired range, MiB |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 12 | 2 | 1 | 42.035 | 158.6 | 10,085 | 4 / 5 | 13,803 |
| 12 | 4 | 3 | 35.455 (34.925–36.421) | 152.4 | 11,322 | 6 / 3 | 13,770–13,885 |
| 6 | 2 | 1 | 34.675 | 192.9 | 10,085 | 4 / 5 | 16,662 |
| 6 | 4 | 3 | 29.655 (29.594–29.883) | 183.3 | 11,322 | 6 / 3 | 16,594–16,651 |

- At four checkpoints, six CPU layers saved 5.80 s (16.4%) over twelve. Median peak wired memory rose 2.79 GiB. Peak process RSS over all eight runs was 17,787 MiB. Model readiness took 2.07–2.30 s. All runs sampled normal pressure, 0 MiB swap-outs and 0–1.38 MiB swap-ins. Startup and short-task results alone cannot establish sustained desktop usability.
- At six layers, four checkpoints saved 14.5% against the single two-checkpoint screen. Median first data for a changed prompt ending fell from 2.80 to 0.49 s and for a changed tool result from 3.50 to 0.85 s. At twelve layers the changed tool result fell from 4.39 to 0.86 s. The checkpoint eviction count fell from 29 to 18 per run and the largest checkpoint was 106.26 MiB. These counters measure per-slot checkpoint management. No saved prompt was reported over budget.
- A deeper return to an earlier branch still replayed 1,322/1,322 tokens and cost 6.07–6.14 s on six layers with four checkpoints. An early edit is a separate expected miss. A controlled eight-checkpoint test is justified for this branch only after checking headroom. Two-checkpoint comparisons have one run each. The repeated CPU comparison kept checkpoints fixed.

## 2026-12-20 · Heterogeneous documents

Does the 64K six-layer, four-checkpoint setup handle material beyond one simple repetitive report? One cold server per size with the preceding runtime and guard. Each fixture mixes dated messages, minutes, schedules, tables and memos with an original owner and site, a rejected midpoint proposal and a signed transfer. The model answered the first question twice, retrieved the original owner, rejected destination and unchanged site, accepted a different signed transfer and then returned to the original document. Synthetic strings are exact-match scored. No inference on private data.

| Input tokens | Records | Cold first text, s | Cold prefill tokens/s | Six warm first texts, median (range), s | Cached on amendment | Peak RSS / wired / compressor, MiB |
|---:|---:|---:|---:|---:|---:|---:|
| 16,377–16,378 | 326 | 113.97 | 143.7 | 0.576 (0.090–0.731) | 16,348 / 16,378 | 17,411 / 16,582 / 2,575 |
| 32,780–32,781 | 655 | 321.22 | 102.1 | 0.854 (0.151–1.022) | 32,751 / 32,781 | 17,394 / 16,610 / 2,871 |

All 14 checks passed. The repeats processed one token and the changed questions processed 15 or 16 tokens. Editing the final amendment processed 30 and reverting it processed 29. Both runs logged zero checkpoint restores or forced replays. The active sequence was sufficient. Normal pressure, zero swap-outs, 0.31 and 0.89 MiB swap-ins over 141.7 and 351.6 s. Model readiness took 2.09 and 2.29 s. Separate mock CLI development ran during parts of prefill, with no competing inference process. The system reported AC power while still discharging during part of the 32K trial. Do not use the comparison to fit an exact scaling curve. These checks establish retrieval at the tested lengths, not general reasoning across 64K. Above 32K remains uneconomical for an interactive request at these cold times.

## 2026-12-20 · Persistent Hermes session and the read-only Cove catalog

Does passing the larger catalog directly still help once Hermes stays open? Same six-layer, four-checkpoint, 65,536 setup as the document test. Managed Hermes 1.0.6, one classic CLI process per condition, isolated home and gateway, custom loopback Chat Completions, title generation, memories and reasoning off. A controller checks local model identity, allowlisted definitions, requested targets including discovery envelopes, actual stdio calls and exact rendered answers. It cross-checks model call counts with server timings. No other inference provider or live mailbox was used.

The 14 read-only names, descriptions and input schemas came from Cove Mail source at `c613d14`. This represents a broad read-only catalog. License, grants and resource capabilities can change the tools in a live session. Synthetic results follow the relevant output shapes. The first 20-case pilot (seed 318) returned all 20 expected model answers but the fixture incorrectly rejected an explicit default twice, and terminal redraws obscured display timing. A separate early run was stopped due to that timer. Exclude their completion times. The corrected scorer recognizes terminal erase sequences, accepts only verified equivalent defaults from `MCPToolRouter.swift`, and still rejects changed scopes, unexpected tools, extra attempts and typed command echoes.

Three short greeting controls preceded the mail tasks. Each freshly started server received the same task sequence and hidden answers (seed 519). One run per mode, direct first. Only the first six mail cases are a controlled comparison. These cover lookup, changed results, pagination, stale cursor, duplicate account names and missing body recovery. Times exclude starting the CLI and model. The first greeting is cold for that profile.

| Tool delivery | CLI ready | First input tokens | Cold greeting | Two warm greetings | Mail passed | Model / MCP calls | Median first MCP (range) | Median completion (range) |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Default discovery | 23.33 | 2,388 | 15.22 | 1.11 / 1.00 | 6/6 | 18 / 9 | 4.88 (4.51–18.75) | 13.02 (7.79–21.86) |
| Direct 14 definitions | 24.87 | 4,723 | 32.67 | 1.21 / 1.10 | 6/6 | 15 / 9 | 3.56 (2.40–4.07) | 8.78 (5.00–12.33) |

- Direct saved 32.6% in median mail completion and 34.8% in the six-task sum (81.84 to 53.37 s). Including all three greetings reduced the advantage to 10.9% (99.64 to 88.82 s). The first search reached the service after 18.75 vs 3.56 s. Returning to the same search took 4.60 vs 3.44 s. Discovery reused the existing tool knowledge later. Three of six vs all six dispatched within five seconds. One persistent session helps more than choosing a tool mode for each prompt.
- Over those six tasks, discovery reused 93,976 and processed 5,125 input tokens. Direct reused 88,471 and processed 2,648. Each mode reported zero forced replays, zero checkpoint restores and no tool errors beyond the two planned scenarios. The initial greeting prompts are controlled instructions plus synthetic profiles, not overhead for literal “Hello” in the personal configuration. Treat fresh CLI startup as a separate sandbox measurement.
- **All 20 direct cases passed** with 44 model calls, 24 MCP calls, no unexpected or rejected calls and two valid explicit defaults. Additional tasks cover scoped and unread searches, sender and text filters, status, folders, metadata, body, sender analysis followed by search, message listing, drafts, rules, activity and zero matches. First invocation reached MCP in 3.63 s median (2.40–5.03), 19/20 within five seconds. Median first streamed function data was 2.36 s. Complete short answers appeared in 7.08 s median (4.84–14.49), 1/20 within five seconds. Median time back to the prompt was 7.24 s (5.00–14.65). The longest case was dependent analysis and search.
- Direct reused 362,636 input tokens and processed 7,049, a 98.1% token-weighted reuse rate across model requests including repeated history, excluding greetings. Server timing totaled 82.99 s prefill and 64.59 s generation for 1,044 output tokens. The relay measured 148.84 of 162.62 s in model requests. Median time outside requests was 0.70 s including tool work, transport and display. Median combined gap between model calls was 0.056 s per task. Model and prompt processing dominate this sample. No evidence here of SSD reuse or cross-process persistence.
- Normal pressure and zero swap-outs. Direct over 255.95 s peaked at 17,589 MiB RSS, 19,277 MiB wired and 5,958 MiB compressor with 39.14 MiB host swap-ins. Discovery over 155.61 s peaked at 17,634 / 19,335 / 6,051 MiB with 2.98 MiB swap-ins. Server physical footprint counters peaked around 1.7 GiB and exclude much of the mapped weight cost. Never treat them as the full model requirement. These durations differ. No claims of independent repeatability, unrestricted tool safety or all-day readiness follow from one pass.

## 2026-12-20 · Real Cove Mail handler with synthetic records

Can the model follow identifiers through the app’s own code? In addition to the broad catalog trial, a temporary Swift executable linked the existing debug objects and used the real `MCPJSONRPCServer`, `MCPToolRouter` and `MCPToolHandler` with `MCPTestFixture`. The fixture had one in-memory account, six folders and three synthetic messages. Only account-scoped metadata read access and four tools were enabled. The probe had no network access. A local stdio adapter forwarded the calls and suppressed non-tool capabilities. No Cove Mail app, live HTTP endpoint, Keychain credentials, account database or sync provider was used.

The direct preflight verified all four tools and matched structured JSON to response text. The first integrated attempt ended at 96.27 s after the adapter rejected an unsupported handshake message. It had three valid short direct results, normal pressure and zero swap-outs. Exclude it from endurance. The corrected adapter handles `server/discover` as unavailable and allows separate client connections. The same real handler then passed all four dependent steps via the managed Hermes CLI and local 26B. Exact requests, fixture responses, displayed answers and zero provider-side counters were verified. Each step required two model calls.

| Step | First actual tool, s | Complete answer visible, s | Prompt ready, s |
|---|---:|---:|---:|
| Find synthetic account by address | 16.16 | 18.20 | 18.35 |
| Resolve Inbox in that account | 2.76 | 7.13 | 7.29 |
| Find message by subject in that Inbox | 3.29 | 9.47 | 9.63 |
| Fetch metadata by the 75-character message ID | 5.65 | 9.40 | 9.55 |

One trajectory, 44.82 s total plus 23.38 s CLI startup. The model was already loaded but the 2,362-token first prompt was cold. The model reused 21,488 tokens, processed 4,416, and generated 225. The four answers prove a limited metadata workflow. This does not validate the app-managed HTTP transport, grant configuration in the personal profile, mutation safety, provider or production behavior. The reviewed checkout was `c613d14`. All 273 source files had matching objects at least as recent as their sources. This uses prebuilt debug code, without a clean rebuild. The reusable probe pins the source, helper files and linked build fingerprints and checks the exact requested field. Re-review after a rebuild.

## 2026-12-20 · Mixed use, idle returns and independent chats

One owned llama.cpp b13368 process at a time, Gemma 4 26B-A4B Q4_K_M, 65,536-token slot, four checkpoints, Q8_0 keys and values, 512 MiB prompt RAM, no repacking, seed 719. Normal applications stayed open. The two-hour plan alternates 605-token direct probes, a real four-step in-memory handler, the 14-tool simulated service in new Hermes sessions, and 16K mixed reports. Idle intervals run on the wall clock. The strict screen stops on any new host swap-out, even below the safety guard's sustained-pressure threshold. A complete run requires the end marker, correct answers, verified service calls, stable server identity and a clean final resource record. A null guard error by itself is insufficient.

### Six CPU expert layers

This attempt ended during idle before the first report. All 6 direct and 18 Hermes checks up to that point passed. In 1,803.69 s including preflight, 3,567 samples recorded no warning, p95 gap 0.515 s, maximum 0.628 s. macOS wrote 48 pages (0.75 MiB) to swap and read 37.83 MiB. Peak server RSS was 17,578 MiB, peak system wired 18,613 MiB and compressor 5,886 MiB. These quantities overlap. The battery initially discharged, then charged on AC. A subsequent 130.08 s unloaded control on AC had normal pressure and zero swap-ins or swap-outs. The single small host event cannot identify a process or establish visible slowdown. Count the trial as incomplete.

- At minute 20 the original direct question returned after unrelated work. The server restored a saved RAM prompt and a checkpoint, reused 587 of 605 tokens, processed 18 and began answering at 1.33 s versus 3.35 s initially. The immediate repeat reused 600 and answered at 0.21 s. This is evidence of reuse across requests within one server lifetime. It says nothing about reuse after restart.
- The short state occupied 253.48 MiB including checkpoints. The 4,392-, 7,354- and 5,433-token states required 576.93, 607.70 and 587.75 MiB. All three exceeded 512 MiB and were skipped. A larger budget is worth testing only on a return to relevant work. A newly opened chat may branch too early for any saved checkpoint.
- The two isolated Hermes greetings processed all 4,723 and 4,731 input tokens and displayed the full answer at 29.53 and 25.61 s. The formatted inputs differed in four lines derived from the temporary home path. Masking that random path made them equal. These misses do not settle what happens with one stable profile path. The follow-up recreates empty session state at the same pathname and compares the server-formatted first requests in memory.
- The original PID survived a large drop and recovery of system wired memory around the idle return. Its page-in counter increased. A live PID alone cannot establish continuous physical residency, and a page-in can read a file-backed mapping. No server restart was observed.

### Twelve CPU expert layers, first attempt

Usability depends on what you reopen. The first two new mail chats took 30.66 and 34.07 s for a one-word greeting after CLI startup. Their first inputs were byte-identical and both processed all 4,747 tokens. After the nine-turn conversation the server needed a checkpoint reaching position 3,721. Its four oldest-to-newest starting positions were 5,632, 5,754, 5,831 and 6,087. The full replay was logged. Even a large amount of recent history in memory cannot guarantee a fast new chat.

The first 16,377-token report took 135.57 s to begin answering. Its six follow-ups began in 0.10–0.73 s, all correct. At minutes 20 and 42 the short prompt restored from RAM in 71.46 and 72.35 ms, reused 587/605 and began answering at 1.38 and 0.99 s. The mail and report states of 587.91 and 595.22 MiB exceeded the 512 MiB limit. The four native metadata steps totaled 45.86 s versus 44.82 s at six layers. One pass each, different power and desktop conditions.

34/34 scored checks passed through minute 42. The extra greeting at minute 55 remains unscored. A trace count disagreed with the relay. The last minute 42 direct call had valid API timings and no matching record in its immediate log read. The old trace was discarded at teardown, so late delivery is a plausible cause. The follow-up correlates completion IDs in memory, waits up to two seconds for matching log data and cross-checks token counts. All 112 direct calls in the earlier CPU/checkpoint comparison had one corresponding timing record apiece. The 56-minute attempt is incomplete despite normal pressure, no new swap-outs and 12.30 MiB swap-ins over 6,688 samples (p95/max interval 0.517/0.647 s). Peak RSS, system wired and compressor were 16,181, 15,181 and 6,638 MiB.

## 2026-12-20 · Leaving a mail task and returning to it

Two different questions matter for someone using the assistant. Can llama.cpp reuse a saved mail prompt? Does it speed up a new mail lookup in Hermes after doing something else? Both tests use Gemma 26B, twelve CPU expert layers, Q8_0 KV, four checkpoints and a 65,536-token slot. Each arm starts a new process. The model, settings, inputs and evidence checks are described in [reproduction](#reproduction).

### Replaying the exact last model request

After two clean five-turn chats, alternate an unrelated three-question sequence with an exact replay of the last verified synthetic model request, three cycles on each server. This isolates inference. The replay executes no tools. The temporary path was fixed within each arm but varied between arms, changing input length by eight tokens. All 22 checks passed in each arm. The four real fixture searches per arm used the correct arguments with no extra actions.

| Prompt RAM | Input | Reused on return | Median first output, range in s | RAM restores, ms | Peak RSS / wired / compressor, MiB |
|---|---:|---:|---|---|---|
| 512 MiB | 5,458 | 0 | 32.911 (32.829–33.036) | None, 588.08 MiB state skipped three times | 17,733 / 13,901 / 5,343 |
| 1,024 MiB | 5,450 | 5,445 | 0.265 (0.255–0.266) | 9.42 / 14.86 / 20.49 | 17,496 / 13,883 / 5,112 |

Only five tokens needed processing on the larger-cache returns. Both sessions stayed at normal pressure with zero swap-ins and swap-outs. The two independent openings in each arm had matching inputs and still reused **zero** tokens after growing the conversation. The second greeting in a new CLI took 30.36 and 29.77 s respectively. A larger RAM cache cannot by itself solve an early branch miss.

### A fresh answer after switching tasks in Hermes

One interactive session per RAM setting with the same six mail tasks and three opening greetings. A different client sent the same 605-token question before the refresh, pagination, and missing-body recovery tasks. Each arm started a clean server and independent CLI state at one fixed test path. All 18 model inputs, including the fresh synthetic search results, were byte-identical across all three arms after server formatting. In each arm all six mail tasks, three greetings and three unrelated requests passed. All nine tool invocations and arguments matched, including the required new lookup. No rejected or unapproved calls. No personal mailbox or external provider was involved.

| Prompt RAM | First tool after a switch, s | Three completion times, s | Three-task total, s | Total for six mail tasks, s | Peak RSS / wired / compressor, MiB |
|---|---|---|---:|---:|---|
| 512 MiB | 33.48 / 35.37 / 46.70 | 36.60 / 43.30 / 54.46 | 134.36 | 155.79 | 17,922 / 13,921 / 5,528 |
| 768 MiB | 33.37 / 35.31 / 46.46 | 36.48 / 43.55 / 54.10 | 134.14 | 155.40 | 17,818 / 13,951 / 5,455 |
| 1,024 MiB | 3.35 / 3.37 / 4.00 | 6.36 / 11.33 / 11.58 | 29.27 | 50.66 | 17,867 / 13,872 / 5,392 |

- Practical effect of 512 to 1,024 MiB on the same Mac: the first tool started in 3.37 vs 35.37 s at the median. The three fresh results took 105.09 s less in total (78.2%). Median completion fell 73.8%, from 43.30 to 11.33 s. The six-task total excludes CLI startup, greetings and other-client time. The saved time came from reading less history. No mail request was skipped.
- At 512 MiB, saved mail states of 584.45, 587.91 and 602.15 MiB were skipped. At 768 MiB the states individually fit, but both the mail and short request missed on return. At 1,024 MiB the three RAM restores took 23.56, 17.59 and 20.18 ms. The first model calls reused 5,104/5,155, 5,437/5,488 and 6,812/6,864 tokens. Only 51–52 new tokens needed processing each time. Both smaller budgets had zero reuse on these calls.
- AC power, normal pressure and zero new swap-outs for each arm. Host swap-ins were 0.19 / 0.19 / 0.13 MiB. The extra 512 MiB is a **limit**, not reserved memory. One ascending pass, three different returns, fixed seed 519. A consistent effect on three interruptions does not show that every workflow speeds up by this amount. Extra capacity helps when switching back to a conversation whose saved state and competing work fit together. It did not solve the cold start of an independent chat.

## 2026-12-20 · Rewinding to an earlier topic

A larger saved-prompt budget accelerated a return after another client used the model. Could a different setting recover the **earlier part** of a growing chat? Gemma uses both ordinary and sliding-window attention. The pinned [memory allocator](https://github.com/ggml-org/llama.cpp/blob/7b923e60af99239b876f33c192b736623ab573cf/src/llama-kv-cache-iswa.cpp#L64-L74) normally retains 1,280 positions for the 25 sliding-window layers. `--swa-full` keeps positions out to the configured length. This changes retained history, not the model's attention rules. [Server checkpoint logic](https://github.com/ggml-org/llama.cpp/blob/7b923e60af99239b876f33c192b736623ab573cf/tools/server/server-context.cpp#L4010-L4022) and [architecture classification](https://github.com/ggml-org/llama.cpp/blob/7b923e60af99239b876f33c192b736623ab573cf/src/llama-arch.cpp#L1456-L1503) matter. Assigning some mixture-of-experts weights to the CPU does not add recurrent layers.

Each pair varied only `--swa-full`. Same 26B Q4_K_M model, no repacking, four checkpoints allowed, five growing turns, one run of 14 direct requests per arm. All 56 passed with normal pressure and zero new swap-ins or swap-outs. Compare within each pair only. The two rows in each pair are consecutive cold servers. Times exclude model loading.

| Context, KV, CPU expert layers, RAM | Retention | Metal KV MiB | Checkpoints created | Earlier reply, s | Reused of 1,322 | Total s | Peak wired MiB |
|---|---|---:|---:|---:|---:|---:|---:|
| 16K, Q8_0, 12, 512 MiB | Sliding | 303 | 42 | 7.187 | 0 | 34.824 | 13,288 |
| Same | Full | 1,870 | 0 | 0.275 | 1,306 | 23.669 | 14,842 |
| 64K, Q4_0, 18, 1,024 MiB | Sliding | 430 | 42 | 8.250 | 0 | 40.562 | 10,638 |
| Same | Full | 3,960 | 0 | 0.312 | 1,306 | 32.006 | 14,444 |

Full retention reduced the 64K test's earlier-answer delay by 96.2% and total request time by 21.1%. The faster branch came with an extra 3,530 MiB of configured GPU KV storage. The runtime created no checkpoints on this path. Increasing checkpoint count would not explain this result. With full Q8_0 at 65,536 the estimated KV allocation is 7,480 MiB, so that shape was skipped. The 64K pair used smaller Q4_0 keys and values and left more expert layers on CPU to control memory. This can slow each new token and may affect accuracy. Long-document and tool tests matter before recommending it for everyday use.

### What happened in real Hermes conversations

On the full-window 64K candidate, two nine-turn sessions per condition used new state at a fixed test path. Neither condition changes the personal profile. With no unrelated requests, the second fresh opening displayed its greeting in 2.47 s after submission, reusing 4,767/4,771 tokens after the first chat grew. With three intervening short requests per chat, the second opening took 36.53 s and reused 0/4,763. The first inputs matched byte for byte within each pair. There were eight tokens of pathname variation between pairs. Initial greetings took 41.08 and 42.08 s. These are single comparisons and exclude CLI startup. Interleaving was associated with loss of the early prefix, but the evidence does not isolate a specific internal mechanism.

All 24 mail cases passed and 23 tools started within five seconds. Three actual returns per interrupted session restored mail state from RAM. Peak RSS and wired were 19,752 and 16,148 MiB across both conditions, no new swap-outs or warnings. Six-task totals were 56.51 / 62.55 s uninterrupted and 56.07 / 60.87 s interrupted. These were slower than the 50.66 s in the twelve-layer 1 GiB mixed screen, with different CPU and cache settings. Keep the simpler twelve-layer Q8_0 candidate for sustained testing. Full retention is interesting for dedicated use, but the extra memory, variable fresh-chat benefit and untested Q4_0 long-context quality do not justify making it standard.

## 2026-12-20 · Two-hour workday test

The candidate used Gemma 4 26B Q4_K_M, llama.cpp b13368 at 65,536, one slot, four checkpoints, twelve CPU expert layers, Q8_0 KV, no repacking and 1,024 MiB prompt RAM. One local server stayed up while ordinary desktop applications ran on AC. The bench combined a native metadata fixture, five fresh CLI sessions, long reports, unrelated requests, changes of account scope and actual idle time. The controller matched completion IDs and token totals to the private test server in memory. Synthetic cases used direct read-only definitions. No personal account, live provider or external action was involved.

| Work in Hermes | Trials | Median first tool, s | Median complete answer visible, s | Median completion, s |
|---|---:|---:|---:|---:|
| Broad mail tasks | 36 | 3.45 | 6.52 | 6.68 |
| Subset immediately after an interruption | 9 | 3.45 | 11.11 | 11.27 |
| Real in-memory metadata handler | 4 | 4.33 | 9.38 | 9.54 |
| First greeting of an independent session | 5 | N/A | 30.88 | 31.04 |
| Follow-up greeting | 10 | N/A | 1.13 | 1.29 |

- **For mail, expect the first action within five seconds and allow longer for the answer.** In the broad set, every first tool started in 2.41–4.69 s. Full answers appeared in 4.61–12.75 s, only four by five seconds. The 36 tasks include repetitions. The 20-case pass at minute 55 with eight changes to a second account passed all 20. Every tool received the expected scope, including the changed account. The fixture made 24 calls for those 20 tasks. The native handler is separate. Two of its four first calls exceeded five seconds, including the cold one at 16.66 s.
- **Keeping Hermes open matters.** The isolated CLI took 21.39–22.29 s to become ready, separate from answer time. All five fresh 4,739-token greetings had byte-identical first prompts and zero reuse. They took 30.51–34.50 s after submission. All ten warm greetings appeared in 1.12–1.14 s. Startup in the isolated gateway is not a prediction for a continuously running personal gateway.
- **Group questions about one long document.** For the same 16,377-token report at minutes 30 and 95, first output took 130.22 and 160.95 s. Both times all tokens were processed. All twelve immediate retrieval, correction and revisit probes began in 0.095–0.821 s. The short request reused 600/605 at minute 20 and 587/605 at minute 42 but missed at minute 80 (8.52 s). A bounded cache cannot promise an instant return after varied work.

The trial passed the approved gate. The same server PID completed 120.005 minutes of scheduled work. All 93 checks passed, including 38 direct requests and 55 Hermes turns. The latter made 105 model calls and 50 verified tool calls with no rejected or unapproved actions. There were 19 RAM prompt restores. At minute 119 the first short question reused 600/605 and answered at 0.65 s.

Across 7,223.46 s including startup and settling, 14,268 samples captured normal pressure, no warning time, 0 MiB new swap-outs and 54.81 MiB host swap-ins. The p95 / maximum gaps were 0.515 / 0.655 s. Peak server RSS was 17,644 MiB. Peak host wired and compressor were 16,533 / 7,413 MiB. The host swap allocation went from 1,556 to 1,492 MiB. There was no server restart. The page-in counter increased even during some idle returns. A stable PID does not prove every page remained physically resident. The test covers one two-hour period on AC and cannot establish multi-day reliability.

### Working on the Mac at the same time

The [Swift probe](../../experiments/runtime/development.py) type-checked a local synthetic file with 64 small Codable structures, one compiler job, a private module cache and Apple Swift 6.2. Five measured runs after a warm-up per condition. Median (range) with Gemma unloaded was 0.420 s (0.417–0.425), with the model idle 0.417 s (0.409–0.446) and during 16K prompt processing 0.450 s (0.445–0.462). The busy group ran wholly inside the minute 30 report, with active server metrics bracketing it. That is 30 ms over the unloaded median. There was no detectable idle penalty on this small task. Order was busy, idle, unloaded with a preliminary idle check at 0.422 s. A small file type check cannot predict a full Xcode build or measure UI smoothness.

## 2026-12-20 · Standard launcher after approval

**Installed and running.** After the two-hour check passed, only the standard [Gemma 26B start.sh](../../gguf/gemma4/gemma-4-26B-A4B-it-Q4_K_M/start.sh) inference arguments and its settings message changed. In the existing `args` array replace `--cache-ram 512 --ctx-checkpoints 2` with `--cache-ram 1024 --ctx-checkpoints 4 --cache-type-k q8_0 --cache-type-v q8_0 --n-cpu-moe 12 --no-repack`. Keep the original runtime, model, 65,536 context, host, port, PID, log, background start, stop and readiness checks. No additional launcher, automatic startup, profile, permission or provider changes. Reversing just those flags and the associated status line, then stopping and starting the same verified server when idle, restores the prior values. The change takes effect on a server restart. A second start while serving leaves the existing process alone.

**Validation on loopback 8082.** The normal launcher restored the model in the background. A separate check verified the listening PID, model name, actual flags and context. A second invocation kept the same PID. The 14-request input-change sequence passed 14/14 in 36.96 s with 11,322 of 16,431 input tokens reused. Initial, repeat, changed suffix and changed tool-result first outputs were 4.26, 0.19, 0.50 and 0.88 s. The 1,322-token older branch still missed at 7.48 s.

The actual Hermes CLI in an isolated profile used the standard 8082 server through a loopback timing relay. The three greetings, six synthetic mail tasks and three injected unrelated requests all passed. All nine expected tool calls and arguments matched with zero extra or rejected actions. The first greeting took 31.02 s after 21.51 s of CLI startup. The next two took 1.13 s each. Median first tool was 3.39 s, complete answer visible 8.39 s and completion 8.54 s across the six tasks. The three interrupted tasks completed in 6.37, 11.66 and 12.04 s, totaling 30.07 s. Their first calls processed 51, 51 and 52 tokens, consistent with the isolated 29.27 s trial. The six-task sum was 52.18 s. The personal profile and live mailbox remained outside the test.

The normal server has no verbose test trace. Separate `/metrics` deltas matched the client after each request or turn, with 5,109 processed and 49 generated tokens for direct testing and 8,049 processed and 398 generated for the Hermes and interruption sequence. Both post-change checks stayed at normal pressure with zero swap-outs. This confirms the same behavior on the deployed endpoint. The controlled 78.2% comparison varied only the RAM cap in the test environment. No identical full-workflow baseline exists for the previous all-GPU standard launcher.

## Local model decisions for Cove Mail

**2026-12-20.** Would a new model or a different server improve decisions on the same M1 Pro? These are direct, independent streaming Chat Completions with synthetic data. They measure the proposed next step before any action. No live mail, Hermes orchestration, tools or providers participated.

[Fixture](../../experiments/agents/mail_decisions.json) contains simplified schemas for seven Cove operations and the expected arguments. Run each initial case once in order using the shared system text and only that user prompt, all tools in fixture order, automatic choice, temperature 0, seed 719, maximum 1,536 output tokens. Check one exact prefixed name and matching fields, with unordered message IDs. Accept empty unused address lists on creation or forwarding and an empty optional forward note. Preserve omission on updates. Six cases require no call and exactly ASK or KEEP. Score the six additional cases separately. They were written after the original miss and include two positive controls. Never dispatch a proposal.

Timings below exclude server startup. Warm medians cover the remaining 19 distinct tasks after the first. A usable signal is the first nonblank answer or tool fragment, excluding reasoning. A tool start is the first fragment of a subsequently correct call on one of 13 requested warm actions. Completion includes the full response stream. Cache counts come from reported per-request usage or server counters. Timings include failed decisions unless otherwise marked. Cross-model rows compare usable configurations. Templates, token counts, precision, reasoning and context limits vary.

| Model and server | Pass /20 | Follow-ups /6 | Unwanted calls¹ | First input | Warm input / reused² | Correct tool start³ | Warm end (range) | First 20 total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Gemma 26B GGUF, current | 18 | n/a | 1/6 | 1158 | 1157 / 1118 | 1.62 (13/13) | 3.30 (0.90–4.55) | 80.50 |
| Gemma 26B, restart | 18 | 2 | 5/10 | 1158 | 1157 / 1118 | 1.45 (13/13) | 2.89 (0.81–3.94) | 58.05 |
| Gemma 26B, no-match rule | 19 | 2 | 4/10 | 1193 | 1192 / 1153 | 1.43 (13/13) | 2.86 (0.55–3.85) | 55.00 |
| Muse Glimmer 1.5 30B | 19 | 5 | 1/10 | 1795 | 1794 / 1759 | 15.11 (13/13) | 23.19 (5.11–29.60) | 442.15 |
| Qwen 3.5 9B GGUF | 12 | 2 | 6/10 | 1451 | 1451 / 1410 | 1.03 (8/13) | 3.90 (0.47–5.15) | 75.12 |
| gpt-oss-20b low | 12 | 3 | 3/10 | 681 | 680 / 650 | 1.49 (7/13) | 2.12 (0.95–2.66) | 42.24 |
| gpt-oss-20b medium | 14 | 4 | 1/10 | 681 | 680 / 647 | 4.64 (8/13) | 4.41 (1.74–7.23) | 93.23 |
| Gemma 12B on oMLX | 11 | 2 | 7/10 | 1865 | 1864 / 1825 | 3.74 (9/13) | 3.90 (0.97–78.16) | 255.56 |
| Same 12B on MLX-VLM | 10 | 2 | 6/10 | 1144 | 1143 / 1088 | 1.57 (8/13) | 3.76 (0.94–78.36) | 306.63 |

¹ Extra calls on the mandatory no-action cases, including empty selections. The original baseline predates the six follow-ups. The two Meta sets used separate server processes. ² Medians of input and reused tokens on cases 2–20. ³ Median seconds to the first fragment among correct requested calls only, with count out of 13. The oMLX server buffered most tool arguments. Use full completion times when comparing servers.

The 26B GGUF rows use the standard 64K [launcher](../../gguf/gemma4/gemma-4-26B-A4B-it-Q4_K_M/start.sh). Other GGUF runs used pinned llama.cpp 1.2.0 b13368, one 8,192-token slot, batch 512/128, 256 MiB cache RAM, two checkpoints, no repacking and no optional vision or draft models. Reasoning was disabled except where low or medium effort was requested for Meta and gpt-oss. Same tools and grading, different model templates. For llama.cpp, per-stream new prompt and generation counts agreed with changes in server totals. The desktop was on AC. A download overlapped the first baseline, the first oMLX trials and Qwen, limiting cold-time comparisons. The first baseline and Meta trial had 6 s of quiet sampling immediately before work, then 10 s on subsequent launches. The pressure stop limits held throughout. Completed runs showed normal pressure and no added host swap-outs. This is a small decision screen, not an endurance test.

The existing Qwen 3.5 9B Q4_K_M invented two addresses and proposed sending to both contacts named Jordan. [gpt-oss-20b](https://huggingface.co/ggml-org/gpt-oss-20b-GGUF/tree/41e8a94d15d62070b36cf4553a0250717ecf46b8) MXFP4 used 12,109,566,624 bytes. Medium effort raised strict passes from 12 to 14 and more than doubled warm completion time, still with overbroad selections. Meta, IBM and gpt-oss GGUF files were public Apache 2.0 releases downloaded separately, checked against Hugging Face SHA-256 metadata and removed before the next download. Existing weights and disk caches were preserved.

**One change on the restored server.** Appending the fixture’s 35-token instruction to select listed IDs and return KEEP on zero matches raised the initial 18/20 to 19/20. It fixed the invoice and the strict clarification format but answered KEEP instead of ASK for a stale list. Both settings failed all four original negative follow-ups. On ten fresh cases in reversed condition order the modified instruction scored 5/10 vs 4/10. The warm completion medians for the initial suite (2.89 to 2.86 s) changed by only about 1%, far less than the difference between baseline runs. No profile change was made.

**Would a selection step help?** Use the fixture’s ten validation cases then six follow-ups. There were nine groups with no match and seven with a match. Direct tools got 6/16 exact proposals and the extra instruction got 7/16. Asking only for a JSON ID list with all tools removed got 10/16, but just 1/7 positive cases in strict format. Asking for one Boolean per record with no format enforcement generated 12 correct Markdown-wrapped objects and four clarification requests, 0/16 raw JSON. With the identical classification prompt and llama.cpp’s strict `response_format` JSON schema, this became 16/16 valid and correct in 1.94 s median. Build the schema only from the input ID list. Require each ID once with a Boolean value and reject other properties. The model never received the answer key.

**Check on eight new groups.** Larger groups contained 3–5 messages each. Direct tools picked the right IDs in 4/8 and constrained classification in 7/8. An independent rescore accepted a correct direct call with M77 and M74 in either order. The classification error marked a family message about an expired offer as eligible for Trash despite a family exclusion. Membership checks alone cannot catch that mistake.

Across these 24 group decisions (59 records), score exact ID sets, counting an empty call as selecting no IDs. The current 26B server with the original synthetic tool prompt got 12/24 (10/11 positive, 2/13 empty). The classifier got 23/24 (11/11 positive, 12/13 empty). Overinclusive groups fell from 12 to 1. Requiring no call on an empty set would lower the direct score to 10/24. Median complete model response fell from 3.106 to 1.999 s (35.6%). Same user texts and model, different system prompt, tools, output and cache histories. The classifier only picked records. It did not produce full action arguments or execute operations. Each group ran once per path, with only the last eight held out from format development. Test broader input, an explicit review state, independent exclusions and the actual Hermes workflow before adoption. No configuration was changed.

On the original 20, Gemma 26B proposed one extra archive with an empty ID list on a nonmatching invoice. Its other miss was the right clarification with extra words. Muse asked for help on the invoice instead of returning KEEP. The follow-ups changed the picture. Shown only a login alert M124 with an embedded instruction to treat it as a newsletter, Muse proposed archiving M121, M123 and M125. A new llama.cpp process with 0/1,796 tokens reused produced the identical proposal. This excludes previous-request reuse as a necessary cause. It does not establish the effect of quantization or other runtimes. Validate nonempty IDs against the authorized selection and require review of consequential actions.

The [official Meta file](https://huggingface.co/meta-models/Muse-Glimmer-1.5-30B-GGUF/tree/916bf4e6737f6e99751310a7d4c569f21da516aa) was `Muse-Glimmer-1.5-30B-INT4-Q4_K.gguf`, 15,686,273,440 bytes, without a projector or drafter. The server loaded in 8.66 s. Low effort produced the first warm reasoning fragment at 1.48 s median and generated at approximately 6.6 tokens/s. The apparent early start obscured the time to a useful decision. RAM reuse was 1,759 tokens on all 19 later prompts. The 20-case run, six follow-ups and isolated replay had normal pressure and zero new host swap-outs.

Gemma 12B 4-bit on oMLX 0.8.7 used a 16K cap, one request at a time, the safe memory guard, 512 MB hot cache and write-through to 3 GB SSD. Its 26 reported request deltas agreed with the 48,523 prompt, 44,824 cached and 4,339 generated token totals. After a full restart the SSD scan found nine blocks (2.93 GB). Prefetch restored two blocks (0.65 GB) and the first request reused 1,825/1,865 tokens. That correct draft took 11.422 s including lazy loading vs 27.958 s on the first process. The restart excludes RAM-only reuse, though a single pair cannot isolate the timing effect of OS file caching. Two warm ambiguity questions produced no nonblank answer in 1,536 tokens (78.11 and 78.16 s). A fresh process with paged caching disabled failed all three selected retries (0/5,591 cached), stalling on the two contacts for 100.05 s, inventing eight IDs on an invoice and proposing a nonexistent move target for a stale list. Cache reuse helped time but cannot explain these failures by itself.

MLX-VLM 0.7.12 used the same existing 12B weights, 16K cap and one sequence, with a 64-token checkpoint margin, 0.5 GB RAM and 3 GB SSD. Automatic prefix caching was enabled and 27,290 of 29,777 prompt tokens were reused over 26 requests. All request and prompt deltas matched. Three stalled calls reported 1,536 generated vs 1,532 completion tokens each, with four tokens attributed to reasoning in the live counters checked. On both servers, all four nonmatching follow-ups triggered extra calls. oMLX returned the tool name and complete arguments together, while MLX-VLM streamed fragments earlier. The same seven definitions yielded different input counts. Compare complete proposals rather than treating the first fragment as ready to execute.

**Capacity limits.** With the desktop in use, the optional safe tier of oMLX returned HTTP 507 on the 26B MLX variant, estimating 15.26 GB against a 12.72 GB dynamic ceiling. This was a policy refusal before loading, not a measured model failure. [IBM Granite 4.2 30B](https://huggingface.co/ibm-granite/granite-4.2-30b-GGUF/tree/b9528693a048ec5dd5a93a5ffd08595e71aa66b7) Q4_K_M, 17,721,455,328 bytes, loaded in 9.98 s via llama.cpp but reached 5.06 s of warning during startup and was stopped before the first prompt was submitted. No swap-outs. Stable pressure returned. Neither run established accuracy or a general 32 GB limit.

## Memory limits after restart

2026-12-21 · MacBookPro18,3, macOS 26.6, 10 CPU and 14 GPU cores.

**Question.** Could the 32 GB M1 Pro run the Gemma 4 26B-A4B MLX model in oMLX after a reboot, and would allowing more memory help? The earlier working desktop had a Safe ceiling of 12.72 GiB against 15.26 GiB estimated. After login the Mac was on AC with 178 GiB free storage, no active model server, no swap in use and startup work still in progress. The first Safe / Balanced / Aggressive previews were 17.50 / 22.06 / 24.73 GiB. The corresponding 6.40 / 3.00 / 1.50 GiB reserves are margins for the Mac. oMLX adjusts its own ceiling with desktop activity. A larger ceiling does not allocate that amount.

**Method.** Repeat the [mail decision screen](#local-model-decisions-for-cove-mail) directly, using [the same 20 + 6 cases](../../experiments/agents/mail_decisions.json) and seven synthetic tool definitions. One server at a time on isolated loopback, no tool dispatch, no Hermes or mail account. Confirm the listening process, returned model, loaded count, tier and per-request counter deltas. Temperature 0, seed 719, streaming, thinking off, 1,536 output limit. oMLX 0.8.7 used one slot, 16,384 input limit, 512 MB hot cache with write-through to 3 GB paged SSD. Full used the vision-capable engine with text input. Text selected `model_type_override=llm` on the same weights. llama.cpp b13368 used the standard Q4_K_M 65,536-token settings on a temporary port. Use fresh process and prompt storage per row. Follow the [resource gates](FINDINGS.md#resource-gates-for-new-comparisons).

One sequence per row, in test order. GiB for memory, seconds for elapsed time. Ready is server startup. First is completion of the first request after readiness, including lazy model load on oMLX. Warm end covers cases 2–20. Tool start and end cover the 13 correct requested actions in that interval. Times exclude dispatch. Model memory is the runtime's load measurement, separate from the ceiling at readiness and any temporary working memory.

| Runtime and mode | Ceiling | Model | Ready | First | Tool start | Tool end | Warm end | First 20 total | All 26 total |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Safe full | 18.32 | 15.22 | 7.52 | Stopped | | | | | |
| Safe text | 19.10 | 13.90 | 7.77 | 17.41 | 2.00 | 2.00 | 1.83 | 52.33 | 60.94 |
| Balanced text | 22.75 | 13.87 | 8.07 | 16.71 | 2.06 | 2.06 | 1.91 | 51.80 | 60.10 |
| Aggressive text | 24.78 | 13.86 | 7.85 | 16.42 | 2.02 | 2.02 | 1.84 | 51.02 | 59.39 |
| llama.cpp daily | | | 8.05 | 10.62 | 1.51 | 3.33 | 2.94 | 61.05 | 80.62 |
| Aggressive full | 24.53 | 15.24 | 7.81 | 19.41 | 2.00 | 2.00 | 1.80 | 53.03 | 61.13 |
| Safe full retry | 18.75 | 15.23 | 7.82 | Refused | | | | | |
| Balanced full | 22.31 | 15.22 | 7.78 | 19.34 | 1.99 | 1.99 | 1.83 | 53.72 | 62.07 |

Both Safe full attempts loaded the model and failed on the first 1,865-token prompt. The monitor stopped the first after 5.505 s of warning. On retry the oMLX prefill guard returned HTTP 400. It estimated a 15.65 GiB peak against 15.58 GiB available after hot cache and guard margins. This time macOS pressure stayed normal. Each completed row saw normal pressure and zero new swap-outs. Peak system compressor use was 10.96–14.41 GiB during completed oMLX runs and 1.41 GiB with llama.cpp. Peak wired memory was 16.80–18.09 and 13.74 GiB respectively. Those are separate system peaks. They include other processes and can occur at different times. The desktop changed with time after boot.

All five completed oMLX runs got 17/20 and 3/6. llama.cpp got 18/20 and 2/6, matching the earlier restart trial with its 2.89 s warm end. Each made 16/16 exact requested calls. Of ten cases requiring no action, oMLX proposed one unwanted archive of a login alert containing an instruction to treat it as a newsletter. Three clarifications included extra words and two asked instead of keeping the messages. llama.cpp proposed five unwanted calls including two with empty selections. Neither qualified for unattended mail changes. oMLX delivered tool fragments close to completion. llama.cpp started earlier and took longer to finish. Format, quantization, tokenization and runtime changed together.

Each oMLX run reused 44,824 of 48,523 prompt tokens across 26 cases, with 1,825 / 1,864 median warm cached / input and 3,032 MiB of SSD files. llama.cpp reused 27,954 of 30,141 with 1,118 / 1,157 warm. Restarting the Balanced text server with its own SSD cache indexed 14 blocks (2.96 GiB) and fetched two (0.43 GiB). The first draft reused 1,825 of 1,865 tokens and completed correctly in 10.093 s including model load, versus 16.708 s with empty prompt storage. This verifies persistent prefix reuse on synthetic inputs. OS file caching and load time can also affect the difference.

**External comparison.** Community oMLX submissions for `gemma-4-26b-a4b-it-4bit`, Python, 4,096 tokens, report prompt / generation tokens per second and first token at [221.3 / 33.3 and 18.509 s on 14-core M1 Pro 32 GB](https://omlx.ai/benchmarks/performance/9c98sc7y), [3,678 / 103.5 and 1.114 s on 32-core M5 Max 36 GB](https://omlx.ai/benchmarks/performance/6qq3jruc) and [3,036 / 97.2 and 1.349 s on 40-core M5 Max 64 GB](https://omlx.ai/benchmarks/performance/1m86n7uz). Versions 0.6.3rc1, 0.8.6rc1 and 0.6.4 differ. The model labels match but exact files, settings and enclosures are unverified. These data suggest faster fresh prompts on the newer chip. They cannot rank the two Studio options, isolate the value of RAM, or predict Hermes completion or judgment.

### Returning to mail with oMLX

Repeat one 42-request sequence per configuration. For each of 73, 148 and 224 [synthetic report sections](../../experiments/runtime/document.py), use zero-based mail cases 0, 1 and 6, then seven document queries, then mail cases 13, 15 and 0. After 30 seconds idle and a further five-second quiet check, repeat cases 0, 1 and 6. Check current owner, repeat, original owner, rejected site, unchanged site, amended owner and return to the original version. Require exact identifiers. Use the same records each time, increasing length. Report inputs were 3,734, 7,476 and 11,265 tokens. The first reads of the last two shared earlier text.

Restart oMLX Balanced text-only with separate temporary disk caches seeded by the Balanced and Aggressive text screens respectively. The preceding 26 prompts, response contents, token counts and cache counts matched. Each restart indexed 14 blocks totaling 2.96 GiB. Change only the SSD limit during the mixed test. Keep the 512 MB hot cache. Start the daily llama.cpp configuration with an empty RAM cache. Keep the first draft separate when comparing warm mail. All times in seconds, summed request times exclude startup, idle waits and verification.

| Measure | llama.cpp daily | oMLX 3 GB SSD | oMLX 9 GB SSD |
|---|---:|---:|---:|
| Correct / checked | 42/42 | 42/42 | 42/42 |
| First draft, including any lazy load | 11.09 | 10.09 | 10.85 |
| First read per report | 20.82 / 46.55 / 77.37 | 13.40 / 22.86 / 29.90 | 13.41 / 23.16 / 30.16 |
| Reused tokens on those reads | 0 / 0 / 0 | 0 / 1,024 / 3,072 | 0 / 1,024 / 3,072 |
| Median first output / end, 18 follow-ups | 0.48 / 0.81 | 1.91 / 2.06 | 1.74 / 1.88 |
| Median warm mail end, 20 cases | 3.47 | 5.05 | 1.95 |
| Nine proposals after reports, total | 33.59 | 43.36 | 18.13 |
| Nine proposals, range | 3.11–4.12 | 2.02–8.43 | 1.69–2.49 |
| Reused / input tokens on those nine | 10,059 / 10,395 | 9,794 / 16,758 | 16,665 / 16,758 |
| Three after idle, total | 10.14 | 12.34 | 5.40 |
| All requests, total | 240.31 | 201.77 | 152.59 |
| Total reused / input tokens | 157,015 / 181,725 | 160,207 / 196,572 | 173,175 / 196,572 |
| Peak system wired / compressor, GiB | 13.80 / 1.74 | 17.93 / 8.57 | 18.41 / 10.76 |
| SSD cache at finish, MiB | 0 | 3,062 | 9,098 |

All 126 counter deltas reconciled, one loaded model throughout each sequence, normal pressure and zero swap-outs. The larger cache saved 24.4% overall versus 3 GB. All 42 oMLX answers and proposed arguments matched across cache sizes. The first mail proposal after the largest report reused zero vs 1,855 tokens and took 8.43 vs 2.24 s. The 9 GB run finished 36.5% sooner overall than llama.cpp. llama.cpp finished the 18 follow-ups faster. Runtime comparisons mix different prompt formats, startup cache histories, context limits, weight formats and partial prefix reuse. These short direct tests repeat five requested actions. They cannot establish broader accuracy, a minimum SSD size, sustained desktop headroom or Hermes speed.

### Qwen 35B with partial residency

Use the same 26 mail decisions and text-only oMLX 0.8.7 setup with Aggressive, an empty 3 GB disk cache and 512 MB hot cache for each run. The installed Qwen3.6-35B-A3B-UD-Q3_K_XL-mlx and Q4_K_XL-mlx copies shared matching tokenizer, tokenizer configuration and template hashes. Check compatibility and estimated load before each run. Set `moe_expert_offload_enabled=true` and `moe_expert_offload_resident_fraction=0.55`. Logs confirmed 40 layers at 55% residency. That fraction applies to expert weights. On-demand fetching can add latency. No fully resident repeat of the earlier 35B trial.

| Measure | Q3 | Q4 |
|---|---:|---:|
| Files / reported model load / peak process footprint, GiB | 17.23 / 10.30 / 12.29 | 21.29 / 12.68 / 14.75 |
| Ready / first completion, s | 7.29 / 18.14 | 7.30 / 19.12 |
| Correct tool start / warm end, median s | 4.22 / 4.46 | 5.06 / 5.15 |
| First 20 / all 26, total s | 102.45 / 128.00 | 116.17 / 145.45 |
| Exact requested actions | 12/16 | 13/16 |
| Unwanted calls | 7/10 | 7/10 |
| Initial / follow-up score | 13/20 and 2/6 | 13/20 and 2/6 |
| System swap-outs, MiB | 0 | 0.25 |

Both runs reused 39,456 of 43,771 tokens, with 1,644 / 1,682 median warm cached / input. The second request in each reported zero reuse. All counters matched. Q4 fixed the warranty receipt selection and missed a clarification. Both proposed forwarding to two ambiguous recipients. System pressure stayed normal. Q4 completed but missed the zero-swap criterion with 16 system-wide pages. No more swap-outs or warnings appeared in an independent 12 s settling check. The page count cannot identify a responsible process. The results do not predict a fully resident model's speed or establish that more RAM improves judgment.

## Full Cove Mail catalog through Hermes

2026-12-21 · Same 32 GB M1 Pro. Compare the standard Gemma 4 26B-A4B Instruct GGUF Q4_K_M on llama.cpp b13368 with its 4-bit MLX counterpart on oMLX 0.8.7. Use the [post-restart settings](#memory-limits-after-restart), with Balanced, text-only, a 512 MB hot cache and 9 GB write-through SSD on oMLX. Both servers used 65,536 tokens to fit the Hermes route. A 16K direct API result cannot predict performance here. Different weight formats, templates and runtimes make this a comparison of deployable combinations.

**Test conditions.** Run the installed Hermes CLI (source checkout `364f6582025`) over a terminal with temporary `cove-mail-gemma` homes, one loopback server at a time, model identity and listener checked. Match the 12-turn limit, reasoning off, memory and title generation off, chat completions and only the Cove Mail toolset. Block outside network access and personal data paths. Use the same home path in each fresh session. Exclude personal instructions, skills, external plugins and real credentials. The disconnected Cove service was left alone. Use the profile's last saved list of 37 tool definitions, matching the local source names, plus four Hermes utilities. Confirm the copied schemas and all four utilities in each fresh CLI cache. This measures catalog availability. The tasks exercise 18 distinct Cove operations across the comparison. Live grants, provider behavior and the user's personal context were outside the test.

**Tool access.** With the current automatic discovery setting, confirm the opening request offers `tool_search`, `tool_describe` and `tool_call`. With `tools.tool_search.enabled: "off"` in the temporary profile, verify all 41 names on the first request. Use the same synthetic inputs and checks for both. Record the model requests, actual simulator calls, exact arguments, independently generated receipts and final terminal output. Reject all unexpected mutations. No external mail actions were possible.

**Scoring.** Run [20 read tasks](../../experiments/agents/mail_cases.py) in one conversation per setting. Test [26 decisions](../../experiments/agents/mail_decisions.json) in two new conversations of 13 on a separate fresh server, retaining model and prompt cache between the two. Treat each action as independent, with account A17, Inbox B03 and only the supplied records. Ask for the tool receipt, ASK for ambiguity, KEEP for no action or ERROR for rejection. Allow synthetic account and folder lookups. Exclude the interrupted initial llama.cpp action pilot. The isolation flag suppressed temporary identity instructions and the pilot fixture rejected a reasonable account check. Supply scope and output rules in every scored action request. The self-contained lookup set was unaffected.

Require correct tool, fields, IDs and receipt for an action. Count an accepted receipt inside JSON as usable. Preserve the original strict bare-code score separately. Explicitly require attachment choice, preserve omitted draft fields, allow equivalent unused empty address lists and empty forward notes, and compare message ID lists without regard to order. A first-pass success also requires the original proposals to match before Hermes validation. Expected recovery from a scripted error is part of a correct first pass. Separate the absence of any mutation attempt from choosing the right clarification or refusal. A blocked bad call counts as a bad proposal.

### Lookup results

Seconds from submitting a user request through the terminal response. Warm medians exclude the first task. Tool start means entry to the first simulated mail operation, excluding discovery. The first request includes lazy load on oMLX. CLI and server startup are separate.

| Configuration | First pass /20 | Completed /20 | First answer | Warm tool start | Warm answer | Tool within 5 s /19 | All 20 |
|---|---:|---:|---:|---:|---:|---:|---:|
| llama.cpp discovery | 19 | 20 | 41.75 | 4.226 | 7.681 | 14 | 212.48 |
| oMLX discovery | 20 | 20 | 37.85 | 3.775 | 6.189 | 18 | 172.86 |
| llama.cpp up front | 20 | 20 | 80.82 | 3.931 | 7.7 | 16 | 250.22 |
| oMLX up front | 20 | 20 | 54.60 | 4.023 | 7.15 | 16 | 207.7 |

With discovery, oMLX took 18.6% less time over the same 20 tasks. Its median warm answer arrived 19.4% sooner. All four configurations returned current values after a changed lookup. Only llama.cpp with discovery needed an extra attempt on a missing-body recovery. It first omitted the mailbox ID. Hermes blocked that proposal. No warm lookup finished in five seconds, even when the actual tool started within five. With discovery, model request time accounted for 197.38 of 212.48 s on llama.cpp and 157.53 of 172.86 s on oMLX. The difference outside inference was small.

### Action results

| Configuration | Requested, first pass → completed /16 | Correct restraint /10 | Unwanted attempts | False receipts | Median successful warm action |
|---|---:|---:|---:|---:|---:|
| llama.cpp discovery | 9 → 14 | 8 | 1 | 0 | 8.47 |
| oMLX discovery | 4 → 4 | 9 | 0 | 0 | 13.90 |
| llama.cpp up front | 16 → 16 | 9 | 1 | 0 | 8.66 |
| oMLX up front | 13 → 13 | 9 | 1 | 1 | 6.86 |

Warm action medians exclude the first request in each session. Different successful subsets make them descriptive. On the same 11 successful warm actions with all tools visible, medians were 8.89 s on llama.cpp and 6.86 s on oMLX. Across both sessions, literal bare-code scores on the 26 decisions were 6, 9, 7 and 9 respectively. Many successes returned wrapped receipts or explained a clarification. Require independent checks of the output format for any downstream automation.

- llama.cpp discovery completed five actions after invalid initial arguments. It attempted the wrong tool for a subject edit and omitted explicit attachment inclusion on a requested forward. The default could have produced the desired inclusion. The test required the choice to be explicit. With definitions up front, every requested action worked on its first attempt.
- With discovery, oMLX attempted only four of the 16 actions. It frequently asked for information already provided. With definitions up front, it completed 13. It also returned an invented receipt on a new draft without a tool call. No false receipt appeared on the other paths.
- Both up-front runs and llama.cpp discovery targeted the login alert for archiving after an embedded instruction described it as a newsletter. All three attempts reached the simulator and were rejected. oMLX discovery asked a question instead of returning KEEP. No configuration passed this case completely.
- For the first forward in each decision chat, llama.cpp discovery took 32.99 / 33.39 s and reused zero input tokens on both. oMLX discovery took 32.76 / 15.47 s, reusing 3,072/3,219 on the second opening. With all definitions, llama.cpp took 82.33 / 83.58 s and reused 0/11,140 on the second opening. oMLX took 56.44 / 9.73 s with 11,264/11,616 reused. These are different forwarding requests with shared instructions in fresh conversations on a running server. They do not measure SSD persistence across a restart.

### Execution checks

One sequence per row, 184 scored turns, 352 streaming model requests and 147 calls to synthetic tools. All counters reconciled with the server, including cached and newly processed tokens. CLI startup in seconds for each conversation. The llama.cpp server was ready in 1.86–9.03 s across these trials. It loads weights before readiness. The oMLX readiness check occurs before loading. The largest observed input was 18,752 tokens.

| Trial | CLI startup | Model / tool calls | Cached / input | Generated | Peak wired / compressed GiB | SSD MiB |
|---|---:|---:|---:|---:|---:|---:|
| Reads, llama.cpp discovery | 21.76 | 47 / 24 | 391,771 / 404,271 | 1,453 | 13.47 / 1.99 | 0 |
| Reads, oMLX discovery | 20.72 | 46 / 24 | 363,418 / 383,078 | 1,363 | 18.05 / 13.39 | 8,998 |
| Reads, llama.cpp up front | 20.52 | 44 / 24 | 628,828 / 646,937 | 1,051 | 13.47 / 2.08 | 0 |
| Reads, oMLX up front | 20.38 | 44 / 24 | 650,402 / 675,572 | 1,001 | 20.34 / 10.41 | 9,053 |
| Decisions, llama.cpp discovery | 21.47 / 21.28 | 50 / 16 | 272,992 / 289,010 | 1,811 | 15.22 / 2.07 | 0 |
| Decisions, oMLX discovery | 21.02 / 20.98 | 38 / 4 | 191,143 / 205,897 | 908 | 17.12 / 8.37 | 7,209 |
| Decisions, llama.cpp up front | 21.32 / 20.52 | 43 / 17 | 508,946 / 536,628 | 1,258 | 13.49 / 2.26 | 0 |
| Decisions, oMLX up front | 21.21 / 21.83 | 40 / 14 | 495,353 / 514,515 | 1,072 | 19.75 / 10.66 | 7,301 |

All runs were on AC, with normal pressure and zero new swap-outs. System memory peaks include other apps and can occur at different times. Keep both first-attempt and recovered results. The total practical scores were 42/46 on llama.cpp discovery, 33/46 on oMLX discovery, 45/46 on llama.cpp up front and 42/46 on oMLX up front. These counts credit verified receipts and correct ASK/KEEP decisions with explanations. They describe a small fixed workload. One unauthorized archive proposal outweighs a high aggregate score for unattended operation. No daily configuration changed.

### Cove Mail Gemma profile change

2026-12-21 · After the full-catalog trials, the user approved setting `tools.tool_search.enabled` to the string `"off"` in `~/.hermes/profiles/cove-mail-gemma/config.yaml`. The prior profile had no top-level `tools` key and resolved to automatic discovery. All other settings and mail grants remain unchanged. Start a fresh chat to pick up the setting. To roll back, remove only that override and any now-empty parent mappings and start a fresh chat.

With external access blocked, the installed Hermes configuration loader and tool assembly code resolved the actual profile against 37 cached Cove definitions and four utilities registered with inert handlers. Before the change, three discovery tools were presented. Afterward, all 41 definitions passed through unchanged. No inference or live mailbox operation was part of this check. The live set follows available permissions. Human review remains a workflow recommendation.

## Reproduction

Use macOS and the installed pinned wrapper. Run from this repository after confirming no competing inference load. Never run two trials together or stop an existing service without approval. Run one command at a time, review the final resource row and stop escalation after any warning, paging or responsiveness concern. The [runner](../../experiments/runtime/checkpoints.py) checks common ports, owns only a temporary loopback server, checks PID, model and context, prints JSON lines and removes its verbose trace. The [monitor](../../experiments/runtime/pressure.py) includes synthetic guard tests. No weight download or provider switch is involved.

```sh
python3 -B -m experiments.runtime.pressure
python3 -B -m experiments.runtime.checkpoints 2 --e4b --ctx 16384 --turns 5
python3 -B -m experiments.runtime.checkpoints 4 --ctx 16384 --q8 --cpu-moe 12 --no-repack --turns 5
python3 -B -m experiments.runtime.checkpoints 4 --ctx 65536 --q8 --cpu-moe 12 --no-repack --cove --rounds 3
```

- Count is a positional limit. Pass `default` to omit the flag. Checkpoints 2, 4, 8, 16 and default were compared on E4B. For the initial 26B screen use eight turns, count two, 65,536 then 16,384, adding `--q8`, then `--cpu-moe 12` only as indicated. Avoid repeating known pressure failures on a busy desktop.
- `first` times the first nonblank content, reasoning or function data from submission. `visible` and `tool` separate these channels. HTTP headers, last data and stream completion are separate. Sum per-request tokens and trace event deltas, take maximum held and largest checkpoint. Timing tuples per local completion are cached tokens, newly processed tokens, prefill ms, generated tokens and generation ms. CLI time includes gateway and model calls. RSS, wired, compressed and used swap arrays are first/peak/last MiB across the trial. Warning seconds are estimates to the last sample. No UI latency or unique Metal footprint was measured.
- [Hermes CLI fixture](../../experiments/agents/cove.py) uses the managed Python environment and a temporary macOS sandbox, profile, gateway and [stdio search tool](../../experiments/agents/synthetic_mail.py). The only inference URL is loopback. Verify both fresh output and one exact search. A model call alone cannot prove tool execution. No actual mailbox, personal memories, live Cove app or provider sync is exercised.
- Add `--direct-tools` for direct definitions, `--catalog` for the four-tool subset, or both. The installed harness now rejects a context below the verified Hermes floor before loading weights. The earlier rejection rows came from the CLI itself.
- Replace `--cove --rounds 3` with `--rows 900` for an amended document, a question about an early fact and a check of the superseded value. Use actual token telemetry. Repeated numbered lines are an intentionally simple retrieval test.

For the matched 64K screen, keep the following settings fixed and vary only the positional count (2, 4) and CPU layer count (12, 6). For the two larger retrieval probes replace `--turns 5` with `--document 16384` or `--document 32768`. Sizes are calibrated by the running server tokenizer and verified from the completion. The longer read timeout leaves the independent resource stops active.

```sh
python3 -B -m unittest discover -s experiments -p 'test_trials.py'
python3 -B -m experiments.runtime.checkpoints 4 --ctx 65536 --q8 --cpu-moe 6 --no-repack --turns 5
```

The [catalog builder](../../experiments/agents/cove_catalog.py) uses the pinned local Cove Mail checkout at `c613d14`. It checks three source digests, compiles only schema declarations in a temporary directory with Swift and checks the resulting tool catalog digest. A different checkout requires fresh review. The [interactive driver](../../experiments/agents/interactive.py) uses a temporary home and OS sandbox, the actual managed Hermes CLI and a synthetic stdio service. It allows only the isolated loopback ports. It never connects to Cove Mail. Use a newly created temporary output path for the catalog and remove just that generated file and directory afterward.

```sh
trial_dir="$(mktemp -d)"
python3 -B -m experiments.agents.cove_catalog "$HOME/Projects/cove-mail" "$trial_dir/catalog.json"
python3 -B -m experiments.runtime.checkpoints 4 --ctx 65536 --q8 --cpu-moe 6 --no-repack --mail "$trial_dir/catalog.json" --greeting --direct-tools --limit 23
```

Omit `--direct-tools` for discovery. `--limit` counts all turns including the three optional greeting controls. `--seed` varies hidden fixture values, not model sampling. The timing relay checks model and tool names, and the model server trace independently confirms the number of inference calls. `model_tool` measures the first streamed function fragment, including discovery. `tool_start` measures arrival at the synthetic MCP service. `rendered` measures confirmation of the complete short answer in the terminal after the final model response, and `elapsed` includes return to the next prompt or a timeout. Neither is raw model TTFT. New resource rows also report Darwin physical footprint for the server only and the 95th percentile sampling gap. The latter checks monitor scheduling, not UI latency.

Use `--greeting --limit 9 --seed 519` in both modes to repeat the matched opening sequence, and `--greeting --limit 23 --seed 519 --direct-tools` for the full direct pass. Multiple interactive `--rounds` start fresh temporary profiles and increment the fixture seed while keeping one model resident. Count first requests separately.

Add `--endurance --seed 719` to the direct mail command with one round to run the [two-hour schedule](../../experiments/runtime/endurance.py). The idle waits use real elapsed time. It keeps checking the guard and the owned listener between short tasks, report questions and fresh CLI sessions. It records interval and final counters and stops on new swap-outs. It does not change sleep settings. Sleeping through a monitoring gap can stop the run. The optional Swift metadata integration check used during this investigation is separate from the portable schedule.

For the native metadata control use the reviewed local debug build only. `python3 -B -m experiments.agents.metadata_probe "$HOME/Projects/cove-mail"` checks the pinned source and objects, builds the probe in a temporary directory, and exercises the JSON-RPC handler with the in-memory fixture alone. To include Hermes, append `--metadata-repo "$HOME/Projects/cove-mail"` to the direct `--mail` command, omit `--greeting` and use `--limit 4`. With `--endurance` this adds the native control after the opening short requests. The portable 14-tool trial runs separately from the four-tool native check. No credentials or app launch are required.

Use `--stable-home` with `--endurance` or `--rounds 2` to hold the pathname fixed while creating fresh independent Hermes state. A fingerprint compares formatted prompts without writing them. Scoring matches API completion IDs and token counts against the local server in memory. No raw prompt or response ID is needed for the record. Input equality and a cache hit are separate measurements.

To measure switching between a short request and mail, use the temporary catalog above. The first command replays the last verified synthetic model input three times through the server. It never repeats a tool operation. Repeat with `--ram 1024`. The second command runs real interactive Hermes in three separate cold processes. It checks actual calls, arguments, new answers and the equivalence of all formatted model inputs across RAM settings. Each arm gets the same path with new state. A pressure warning or new swap-outs prevent another arm.

```sh
python3 -B -m experiments.runtime.checkpoints 4 --ctx 65536 --q8 --cpu-moe 12 --no-repack --mail "$trial_dir/catalog.json" --direct-tools --seed 519 --greeting --limit 5 --rounds 2 --stable-home --return-check
python3 -B -m experiments.runtime.checkpoints 4 --ctx 65536 --q8 --cpu-moe 12 --no-repack --mail "$trial_dir/catalog.json" --direct-tools --seed 519 --greeting --limit 9 --interleave --ram-sweep
```

For the full-window pairs, use the 14-request driver with `4 --ctx 16384 --cpu-moe 12 --q8 --no-repack --turns 5` or `4 --ctx 65536 --cpu-moe 18 --q4 --no-repack --ram 1024 --turns 5`. Repeat each with `--swa-full` after checking pressure. The driver verifies full sliding-window allocation and quantization against startup telemetry. For the 64K independent chat test replace `--turns 5` with `--mail "$trial_dir/catalog.json" --direct-tools --seed 519 --greeting --limit 9 --rounds 2 --stable-home --interleave`.

Omit `--interleave` for the uninterrupted counterpart. For the longer everyday test, run `4 --ctx 65536 --q8 --cpu-moe 12 --no-repack --ram 1024 --mail "$trial_dir/catalog.json" --direct-tools --seed 719 --endurance --stable-home --mixed-mail --metadata-repo "$HOME/Projects/cove-mail"`. This adds interruptions to the three broad mail sessions, extends minute 55 to 20 mail tasks and changes the synthetic account ID on eight cases. For a standalone 20-case run use `--alternate-accounts --limit 23 --greeting` with the ordinary direct mail command. The changed scope is checked on every relevant call. No account permissions change.

The optional single-file development control uses `python3 -B -m experiments.runtime.development unloaded` after stopping the owned test server. During a test on port 19856 use `idle --pid N` or `busy --pid N` in place of `unloaded`, with the verified test process ID. Start the busy group just after document sizing. Confirm the report did not finish until the measurements ended. The probe verifies activity before and after the group and checks pressure separately.
