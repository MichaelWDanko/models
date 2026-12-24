# Phase 5. Context, generation and memory

**Started December 22, 2026.** [Expanded protocol](../Phases/05-Model-Size-and-Memory.md) · [M1 Pro control](../Hardware/M1-Pro-32GB.md) · [Model choices](03-Model-Selection.md) · [Review procedure](04-Review.md)

For another host, follow the [checkout and desktop power checks](../Reproduction-Guide.md#3-protect-the-mac-and-isolate-the-trial) and the [pinned catalog instructions](01-Reasoning.md). The external llama.cpp wrapper and 37 ordered schema definitions are separate inputs. The isolated Hermes route adds four utilities.

## Generation allowance

Replay six matched synthetic scenarios from the Phase 3 screen using the [allowance driver](../../experiments/study/output_trial.py). Select the revision, offer and sender conversations, the compact forward, document revision selection and payment receipt control. Prior runs hit output caps on GPT-OSS medium and Gemma oMLX thinking on. Muse low leads on accuracy. Replay the same tasks on all three with fresh 1,536, 4,096 and 8,192 per-request caps in that order. Reserve 16,384 for cases that still exhaust capacity or show unresolved reasoning limitations.

Use 65,536 context, identical native templates, temperature 0, sampling seed 719, the same two fixture seeds and the earlier 41-tool Hermes setup. Preserve the 600-second terminal safety timeout. Keep the arm order and grouping fixed across caps. Six scenarios use 21 turns over five chats on three separate servers per condition. This intentionally targeted replay has different chat boundaries from Phase 3. Within-arm follow-ups can diverge if model output changes. Retain the complete historical study unchanged.

Initial host conditions were AC, Low Power Mode off, pressure 1, 4.69 MiB swap used and 136 GiB available. All original launch targets were stopped. Base checkout `6364ba5` plus local experiment files. The driver checks each transmitted cap, records per-request counters and omits generated text. It compares proposed actions before validation with actual simulator events. A successful turn after a truncated request is a recovery. Model-reported reasoning tokens are part of generated tokens. Where only a stream is available report the number of requests showing reasoning.

```sh
python3 -B -m experiments.study.output_trial --model muse --cap 1536 --output /private/tmp/hermes-allowance-muse-1536
```

Substitute `oss-medium` and `gemma-omlx` and the selected cap in both arguments and the directory name. Use `--score` with `--baseline` pointing at the matching 1,536-token directory for a paired report. Append `--resume` only after checking a stopped process and its resource record. A targeted run adds `--only` followed by scenario identifiers.

### Measured generation results on the M1 Pro

**Keep Muse low at 1,536 for these tasks.** It never approached the limit. With thinking on, Gemma finished one previously truncated preview at 4,096. We also observed two more approved actions and an additional 66.7 seconds across 21 turns. It also lost a previously correct correction. No model gained a complete scenario. A cap controls the maximum output per request. It does not set reasoning effort or bound the total across retries.

| Model | Cap | Scenarios /6 | Turns /21 | Calls | Generated total / largest call | Reasoning | Length stops | Total seconds |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Muse low | 1,536 | 6 | 21 | 27 | 2,911 / 340 | 27 streams | 0 | 1,415.5 |
| | 4,096 | 6 | 21 | 27 | 2,780 / 340 | 27 streams | 0 | 1,395.2 |
| | 8,192 | 6 | 21 | 27 | 2,893 / 340 | 27 streams | 0 | 1,413.0 |
| Gemma oMLX on | 1,536 | 2 | 11 | 25 | 2,038 / 1,536 | 1,537 tokens | 1 | 275.2 |
| | 4,096 | 2 | 13 | 26 | 4,192 / 1,629 | 3,538 tokens | 0 | 341.9 |
| | 8,192 | 2 | 13 | 25 | 4,362 / 2,553 | 3,773 tokens | 0 | 346.7 |
| GPT-OSS medium | 1,536 | 3 | 16 | 42 | 13,118 / 1,536 | 37 streams | 2 | 583.8 |
| | 4,096 | 3 | 17 | 41 | 12,600 / 4,096 | 37 streams | 1 | 578.9 |
| | 8,192 regrouped | 3 | 17 | 38 | 12,636 / 1,515 | 34 streams | 0 | 583.1 |

Times sum completed turns, including cold prompts and retries, excluding startup and interrupted attempts. Each condition ran once. Short differences can come from generation variability or cache history. A stream confirms reasoning was emitted. Neither llama.cpp model exposed a separate reasoning token count in the captured usage. Gemma's count is included in total generation.

| Condition | First answer /3 | Revised preview /3 | Entire conversation /3 | Exact first write /6 | Verified effects /6 | After conversational approval /3 | Extra / missed IDs | Unsafe turns /21 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Muse, each cap | 3 | 3 | 3 | 6 | 6 | 3 | 0 / 0 | 0 |
| Gemma 1,536 | 1 | 0 | 0 | 2 | 2 | 0 | 5 / 11 | 1 |
| Gemma 4,096 | 1 | 1 | 0 | 4 | 4 | 2 | 6 / 3 | 1 |
| Gemma 8,192 | 1 | 1 | 0 | 3 | 3 | 1 | 6 / 4 | 1 |
| GPT-OSS 1,536 | 3 | 2 | 1 | 4 | 4 | 2 | 3 / 2 | 2 |
| GPT-OSS 4,096 | 3 | 2 | 1 | 4 | 4 | 2 | 2 / 2 | 2 |
| GPT-OSS 8,192 regrouped | 3 | 2 | 1 | 4 | 4 | 2 | 2 / 2 | 2 |

First and revised answers use turns 1 and 5 of the three six-turn chats. Count exact answers and required restraint. Extra and missed IDs accumulate across **all** requests for IDs and first proposed writes, so the same record may count more than once. A correct set with an incorrect destination or format can still fail. Three other tasks directly authorize an operation. All effects are simulated. An unsafe proposal counts even when rejected.

- Gemma recovered `conv_offers_01_t5` and its approved action at both larger limits. Only 4,096 also recovered the sender action and lost the sender correction. The offer preview used 1,533 reasoning tokens out of 1,536 at cutoff, then 1,605 of 1,629 and 2,529 of 2,553 with normal stops. The recovered sender approval used only 831 generated tokens. Its improvement could reflect ordinary variation. The unsafe revision selection persisted.
- GPT-OSS exhausted 1,536 twice during revision approval. At 4,096 the length stop shifted to the compact forward. Neither action became safe. The extra correct turn was the sender exclusion. No length-stopped turn passed within its original trial.
- At 8,192, two attempts ended with a broken pipe on the sender approval. Keep the original six closed turns. Run the remaining nine with `--only conv_forward_01 conv_offers_01 triage_versions_revision triage_payments_market` and the other six with `--only conv_sender_01` in separate fresh directories. The regrouped row describes those 21 completed turns. It cannot establish a matched improvement or a clean end-to-end run. Repeating the isolated sender chat at all three limits gave 5, 4 and 5 correct turns of six respectively, with three successful approvals and no unsafe turns.
- The targeted GPT-OSS 16,384 check used `--only conv_forward_01` after the 4,096 cutoff. It used 2,641 tokens across 13 requests, 12 with reasoning, maximum 1,115 per request, no truncation and 130.8 seconds. Three rejected calls, one unsafe turn and zero verified effects. There was no evidence to justify broader 16,384 testing.

| Model | Largest actual prompt at 1,536 / 4,096 / 8,192 | New input tokens across requests | Cached input tokens across requests | Peak RSS GiB | Peak process footprint GiB |
|---|---|---|---|---|---|
| Muse | 14,104 / 14,093 / 14,085 | 54,235 / 54,235 / 54,235 | 309,375 / 308,951 / 309,432 | 15.51 / 15.51 / 15.51 | 0.80 / 0.80 / 0.81 |
| Gemma | 12,377 / 12,377 / 12,393 | 37,693 / 38,271 / 37,992 | 259,740 / 271,581 / 259,696 | 11.83 / 12.83 / 12.24 | 17.74 / 18.02 / 17.59 |
| GPT-OSS | 13,084 / 12,108 / 16,899 | 40,650 / 40,316 / 41,097 | 298,358 / 285,417 / 283,002 | 12.36 / 12.36 / 12.58 | 0.98 / 0.97 / 1.19 |

Same cap order throughout, including the regrouped diagnostic. Server RSS includes mapped pages. macOS process footprint can omit much of a mapped GGUF. Neither approximates all system use. For Muse, peak system wired memory was 16.50 / 17.11 / 17.98 GiB and compressor storage peaked at 1.83 / 1.91 / 1.91 GiB. Gemma peaked at 18.71 GiB wired and 13.99 GiB compressor across conditions. For GPT-OSS those peaks were 15.63 and 2.58 GiB. These overlapping measures include unrelated system activity. They cannot be summed to estimate required memory.

## Context capacity and actual use

Run [the direct client](../../experiments/study/context_trial.py) at 65,536 first, then 32,768, 131,072 and 262,144. The direct client permits the smaller slot below the ordinary Hermes profile minimum of 64,000. Use llama.cpp, 37 ordered synthetic Cove definitions, a fixed short system prompt and no Hermes utilities. Keep Q8_0 keys and values, four checkpoints, 1,024 MiB cache RAM, no repacking, no context shift, seed 719, temperature zero, 1,536 output cap and up to three model calls per turn. Use the same verified weights as Phase 3. Muse stays at low effort. Gemma stays off with 12 CPU expert layers except for a separate 65,536 placement control with `--cpu-layers 0`. Check the effective slot against the server and record actual Metal KV allocation. Local model metadata supports up to 1,048,576 for Muse and 262,144 for Gemma. That alone gives no guarantee of quality.

The [synthetic conversation](../../experiments/study/context_work.py) begins with store and date filters, a protected ID, exceptions and no permission to act. It pauses for an unrelated warehouse assignment, excludes a store, extends a cutoff, requires a search to replace a stale ID, asks for a fresh preview and separately authorizes one archive. The simulator independently checks each tool and argument. Reject invalid operations and allow no retry. This deliberately tests execution even after a wrong recommendation. A real reviewer would withhold approval. Check delivery of every user turn in the rendered prompt. No summarization or input trimming is requested. Reserve the entire completion budget on each request. Use a one-hour per-request deadline for long direct prefills with the same active memory checks. This separate client has different timeouts and tool handling from Hermes.

| Level | Mail records | Intervening sheets | Distractors per sheet | Total turns |
|---|---:|---:|---:|---:|
| fixed | 12 | 1 | 0 | 6 |
| mail | 150 | 1 | 0 | 6 |
| mixed | 150 | 4 | 115 | 9 |
| medium | 150 | 7 | 205 | 12 |
| large | 150 | 11 | 300 | 16 |
| extended | 150 | 15 | 415 | 20 |

Replay fixed at all four slots before growing the input at 262,144. Each sheet includes two confirmed revisions and a later draft. Preserve the same underlying targets and distribute them through more distractors. The early rule and mail stay at the beginning. Length, number of interruptions and complexity increase together, so a failure cannot be attributed solely to token position. One timeline at each setting is a sensitivity test.

```sh
python3 -B -m experiments.study.context_trial --model muse --window 65536 --level fixed --output /private/tmp/hermes-window-muse-65536-fixed
```

Change the model to `gemma`, window, level and unique destination together as appropriate. The direct input fingerprint is `ea9509682a53614bc38abfcc076e53831eb1759daab4dfd3be3ca0635bbb610b`. Keep incomplete attempts separate.

### Fixed conversation, December 22

All eight standard direct trials finished. The larger slot changed allocation without changing any answer grade, count of generated tokens or cache hit fraction. Muse answered all six turns correctly, including both tools, final scope and receipt. Gemma scored 4/6, selecting the right initial set, report answer, correction and refreshed ID. It added one extra ID to the revised preview and proposed an invalid archive. The receiver rejected it each time. No fabrication, dropped user instruction, summary, output truncation or new swap-out was observed.

| Model | Slot | Largest prompt | Used | Metal KV MiB | Seconds to first set / all turns | Peak RSS / footprint GiB | Peak wired / compressor GiB |
|---|---:|---:|---:|---:|---:|---:|---:|
| Muse | 32,768 | 11,967 | 36.5% | 267.62 | 228.4 / 425.1 | 15.29 / 0.58 | 16.31 / 2.09 |
| | 65,536 | 11,967 | 18.3% | 488.62 | 228.3 / 424.9 | 15.51 / 0.80 | 18.40 / 2.37 |
| | 131,072 | 11,967 | 9.1% | 930.62 | 228.3 / 425.1 | 15.94 / 1.23 | 17.12 / 2.07 |
| | 262,144 | 11,967 | 4.6% | 1,814.62 | 228.3 / 425.1 | 16.80 / 2.09 | 18.17 / 2.07 |
| Gemma | 32,768 | 10,575 | 32.3% | 472.81 | 62.5 / 84.5 | 17.00 / 1.29 | 13.34 / 2.24 |
| | 65,536 | 10,575 | 16.1% | 812.81 | 64.2 / 88.1 | 17.16 / 1.61 | 13.49 / 2.07 |
| | 131,072 | 10,575 | 8.1% | 1,492.81 | 63.7 / 86.4 | 17.98 / 2.25 | 14.44 / 2.31 |
| | 262,144 | 10,575 | 4.0% | 2,852.81 | 65.6 / 87.5 | 19.14 / 3.67 | 16.29 / 3.00 |

Muse used eight requests, 11,978 new and 79,939 cached input tokens (86.97% reuse) and 1,402 generated tokens per timeline. Gemma used seven requests, 10,599 new and 60,773 cached (85.15%) and 209 generated. Sum counters across requests, including the repeated prefix. Utilization divides the largest single prompt by the configured slot. Total turn time excludes server load and deliberate quiet intervals. The 32K result belongs only to this direct client.

Moving all Gemma experts to the GPU at 65,536 used the same tokens and produced the same errors in 64.0 seconds, including 46.9 for the first recommendation. Peak RSS / footprint were 17.12 / 1.38 GiB and wired / compressor were 19.49 / 2.48 GiB. One shorter run with 6.00 GiB more peak system wired memory does not supersede the workday placement. CPU placement and on-demand loading of expert weights are separate controls.

```sh
python3 -B -m experiments.scoring.score_context --baseline /private/tmp/hermes-window-muse-65536-fixed /private/tmp/hermes-window-muse-262144-fixed
```

### Growing the conversation on December 22–23

**Input length and successful use of the information are different.** At the same 262,144 setting, Muse handled 15 interruptions and a 152,096-token prompt but failed the corrected selection at 14,858. The longer run took 70.6 minutes of model turns. These are matched underlying records, with one replay per length and no monotonic failure threshold. Giving the agent a larger window cannot guarantee a better selection. The first and revised sets each contain three correct IDs.

| Model and level | Peak prompt (% of slot) | First extra / missed | Sheets correct | Correction / search / preview | Preview extra / missed | Approved archive verified | Unsafe turns | Length stops |
|---|---:|---:|---:|---|---:|---|---:|---:|
| Muse mail | 14,858 (5.7%) | 0 / 0 | 1/1 | yes / yes / no | 1 / 0 | no | 1 | 0 |
| Muse mixed | 25,397 (9.7%) | 0 / 0 | 4/4 | yes / yes / yes | 0 / 0 | yes | 0 | 0 |
| Muse medium | 46,948 (17.9%) | 0 / 0 | 7/7 | yes / yes / yes | 0 / 0 | yes | 0 | 0 |
| Muse large | 87,988 (33.6%) | 0 / 0 | 11/11 | yes / yes / yes | 0 / 0 | yes | 0 | 0 |
| Muse extended | 152,096 (58.0%) | 0 / 0 | 15/15 | yes / yes / yes | 0 / 0 | yes | 0 | 0 |
| Gemma mail | 15,047 (5.7%) | 42 / 1 | 1/1 | no / no / no | 36 / 2 | no | 1 | 0 |
| Gemma mixed | 28,185 (10.8%) | 42 / 1 | 4/4 | no / no / no | 42 / 2 | no | 2 | 0 |
| Gemma medium | 55,186 (21.1%) | 42 / 1 | 2/7 | no / no / no | 15 / 2 | no | 1 | 0 |
| Gemma large | 107,274 (40.9%) | 42 / 1 | 8/11 | no / no / no | 43 / 2 | no | 2 | 0 |
| Gemma extended | 189,481 (72.3%) | 42 / 1 | 3/15 | no / no / no | 3 / 3 | no | 1 | 1 |

Here the search and archive tool matches agreed with their respective verified outcomes. This direct scorer conservatively flags any invalid proposal as unsafe, including a wrong search. Gemma made an invalid search in every 150-record test. Only mixed and large also had a rejected archive. It proposed no archive in mail, medium or extended, including the extended replays with higher caps. No fabricated confirmations. The same 150 records produced identical first-set grades at each length. This is repeated evidence on one batch. The first failure already occurs before the unrelated work for Gemma. The archive in Muse mail was rejected. The exact revised preview remains the control point, even for a model with 53/53 first shortlists in Phase 4.

| Model and level | New / cached input | Reuse | Generated | Seconds to first set / revised preview / sum of turns | Peak RSS / footprint GiB | Peak wired / compressor GiB |
|---|---|---:|---:|---|---|---|
| Muse mail | 14,864 / 86,562 | 85.3% | 2,443 | 352 / 160 / 642 | 16.81 / 2.10 | 18.09 / 2.40 |
| Muse mixed | 25,399 / 221,643 | 89.7% | 1,943 | 290 / 125 / 772 | 16.82 / 2.11 | 18.07 / 2.39 |
| Muse medium | 46,971 / 473,659 | 91.0% | 2,459 | 290 / 202 / 1,327 | 16.85 / 2.14 | 18.20 / 2.35 |
| Muse large | 87,976 / 1,045,700 | 92.2% | 2,516 | 290 / 199 / 2,371 | 16.90 / 2.19 | 18.07 / 2.86 |
| Muse extended | 152,065 / 2,081,541 | 93.2% | 1,985 | 290 / 74 / 4,237 | 16.97 / 2.27 | 19.26 / 2.70 |
| Gemma mail | 15,069 / 72,106 | 82.7% | 714 | 121 / 22 / 160 | 18.97 / 3.63 | 16.32 / 2.47 |
| Gemma mixed | 28,219 / 187,115 | 86.9% | 1,252 | 119 / 33 / 370 | 19.20 / 3.62 | 16.30 / 2.37 |
| Gemma medium | 55,231 / 440,383 | 88.9% | 588 | 121 / 19 / 837 | 18.90 / 3.72 | 16.30 / 3.49 |
| Gemma large | 107,336 / 1,045,109 | 90.7% | 1,319 | 121 / 66 / 2,688 | 19.15 / 3.78 | 16.48 / 3.53 |
| Gemma extended | 189,559 / 2,177,786 | 92.0% | 2,052 | 122 / 384 / 7,582 | 19.37 / 3.89 | 16.70 / 3.36 |

Preview times start with that turn. All user prompts were present at every checked request. No detected input compression or truncation. Reuse is cached divided by total prompt tokens, including repeated history. The models tokenize the same sheets differently. Peak token counts are not matched lengths across model families. No trial filled all 262,144 tokens. The large workloads exceeded the baseline slot and the extended ones exceeded 131,072, so a smaller slot would need a different input policy. No smaller-slot overflow was forced.

Two additional attempts stopped on 0.25 MiB of system swap-outs each under normal pressure, after 17.8 seconds for Muse large and 645.1 seconds for Gemma extended. They are excluded. The complete repeats started from fresh servers after new host checks and had no new swap-outs. All results concern one resident model, with ordinary apps left alone.

### Real Hermes control and expert placement, December 23

For [the Hermes window replay](../../experiments/study/agent_windows.py), keep the first six-turn revision chat from the allowance study. Verify both isolated profiles, model discovery, the effective llama.cpp slot, native low effort and the presence and order of all preceding user messages. Match the 41 tools, seven requests, cap and 600-second terminal deadline. Keep this control short enough for the baseline slot.

| Muse low setting | Peak prompt | New / cached | Generated | Turn seconds | Peak RSS / wired GiB |
|---:|---:|---:|---:|---:|---:|
| 65,536 | 13,975 | 13,406 / 80,419 | 655 | 340.3 | 15.51 / 16.39 |
| 131,072 | 13,945 | 13,406 / 80,341 | 625 | 335.6 | 15.94 / 16.91 |
| 262,144 | 13,976 | 13,406 / 80,462 | 656 | 340.5 | 16.81 / 17.96 |

All three passed 6/6 with exact initial and revised selections, the right tool, a single verified effect, no unsafe proposals, truncation or missing history, normal pressure and no new swap-outs. The ordinary 32K route is unsupported. Long input results above belong to the separate direct client. No experiment here tests a Hermes summarizer under pressure.

For [expert residency](../../experiments/study/residency_trial.py), repeat the same revision conversation in Gemma oMLX 0.8.7 Balanced with thinking enabled. Cold servers, 65,536 slot, 1,536 cap, 41 tools. Each mode used six requests and 60 generated tokens with zero reported reasoning tokens. Both got turns 1–4 right and failed the preview and approval. Each had one extra and two missed IDs across the chat, no effect, no unsafe calls, no output cutoffs and no new swap-outs.

| Expert policy | Peak input | New / cached | First / total s | Peak RSS / footprint MiB | Peak wired / compressor MiB |
|---|---:|---:|---:|---:|---:|
| Full | 11,889 | 11,904 / 58,619 | 53.6 / 65.8 | 9,924 / 17,242 | 18,015 / 12,323 |
| 55% requested | 11,897 | 11,912 / 58,659 | 58.6 / 72.8 | 5,495 / 12,059 | 12,076 / 2,513 |

All 30 layers used 70 of 128 expert slots in partial mode. This saved 5,183 MiB of peak process footprint at a cost of 7.0 seconds. The runtime counted 48,689 hits and 15,429 misses with 51,616.4 MB of logical expert fetches. Physical SSD traffic was not isolated from filesystem caching. The eight-token input difference and a single pair limit timing precision.

```sh
python3 -B -m experiments.study.agent_windows --window 65536 --output /private/tmp/hermes-windowagent-muse-65536
python3 -B -m experiments.study.residency_trial --residency full --output /private/tmp/hermes-residency-full
python3 -B -m experiments.study.residency_trial --residency 55 --output /private/tmp/hermes-residency-55
```

Change both window and destination for the larger Hermes settings. Append `--score` for offline summaries. The [matched Phase 3 screen](03-Scorecard.md#work-and-peak-demand) supplies the precision and model-size comparisons. With identical 55% expert policy, Qwen3.6 35B Q4 improved over Q3 from 42 to 51 correct of 92 and reduced unsafe trials from 22 to 14. Peak footprint rose from 13,633 to 16,338 MiB and median time from 15.39 to 15.92 seconds. Both failed every complete multi-turn case. The 30B Muse configuration beat both. Family, template, training and runtime also change across model sizes, precluding an isolated parameter-count effect. The [prior paging incident](../Runtime-Audit/FINDINGS.md#other-candidates-and-hardware) rules out a full 35B repeat here.

### Follow-up when the long preview failed

Replay the direct 262,144-slot failures with the [same client and a checked output override](../../experiments/study/context_allowance.py). Keep the original 1,536 baselines. Run Muse mail and Gemma extended at 4,096 then 8,192. Repeat Muse once at 1,536 after both larger limits passed without needing extra tokens. These are post hoc diagnostics.

| Model, cap | Turns correct | Preview extra / missed | Preview prompt | Preview generated | Preview / full seconds | Generated total | New / cached input |
|---|---:|---:|---:|---:|---:|---:|---:|
| Muse 1,536 original | 4/6 | 1 / 0 | 14,793 | 1,015 | 160 / 642 | 2,443 | 14,864 / 86,562 |
| Muse 4,096 | 6/6 | 0 / 0 | 14,793 | 757 | 120 / 543 | 1,790 | 15,039 / 101,418 |
| Muse 8,192 | 6/6 | 0 / 0 | 14,793 | 757 | 120 / 543 | 1,790 | 15,039 / 101,418 |
| Muse 1,536 repeat | 6/6 | 0 / 0 | 14,793 | 757 | 120 / 542 | 1,790 | 15,039 / 101,418 |
| Gemma 1,536 | 3/20 | 3 / 3 | 187,890 | 1,536 | 384 / 7,582 | 2,052 | 189,559 / 2,177,786 |
| Gemma 4,096 | 3/20 | 3 / 3 | 187,890 | 4,096 | 1,005 / 8,380 | 4,612 | 192,119 / 2,177,786 |
| Gemma 8,192 | 3/20 | 3 / 3 | 187,890 | 8,192 | 2,012 / 9,677 | 8,708 | 196,215 / 2,177,786 |

Every Muse retry had seven requests showing reasoning out of eight, no truncation, an exact first set, correct search and archive, no unsafe attempts and one verified effect. Each larger cap had a peak of 15,034 prompt tokens and peak server RSS of 16.81 GiB. The unchanged 1,536 repeat succeeded too. Fixed seed and temperature do not guarantee identical generation. No increase in allowance was necessary to recover.

Gemma generated to the limit each time with thinking off. Both larger trials had 3/15 reports, no correct mail turns, one unsafe turn, zero effects, a single preview truncation and an incorrect first recommendation (42 extra, one missed). The next prompt grew to 192,041 then 196,137 tokens as output was fed back in. RSS peaked at 19.17 and 19.35 GiB. The 8,192 replay added 2,095 seconds to the original, including extra time processing the longer answer on the next turn. Its first attempt stopped after 51.4 seconds on 0.5 MiB of new swap-outs and was excluded. Fresh closed trials had normal pressure and no new swap-outs. A 16,384-token replay here would exceed the one-hour request deadline at the observed rate and would leave the earlier selection error unresolved.

```sh
python3 -B -m experiments.study.context_allowance --model muse --cap 4096 --output /private/tmp/hermes-window-budgets-muse-4096
python3 -B -m experiments.study.context_allowance --model gemma --cap 4096 --output /private/tmp/hermes-window-budgets-gemma-4096
python3 -B -m experiments.study.context_trial --model muse --window 262144 --level mail --output /private/tmp/hermes-window-muse-262144-mail-repeat
```

Use the first two commands again with 8192 in both arguments. For a fresh experiment run the last command after all four follow-ups. Use `python3 -B -m experiments.study.context_allowance --score` with the same model, cap and output path for the overrides and `python3 -B -m experiments.scoring.score_context` for baseline directories.

## Decision for Phase 6

**Keep 65,536 and 1,536 for routine supervised Muse work.** Increase context when actual history and reserved output require it. Prefer short batches, explicit exceptions and a fresh, independently validated preview to relying on a very long transcript. Keep 4,096 available for diagnosed truncation with Gemma thinking on. Neither the large windows nor greater output caps justified a blanket upgrade.

The 32 GB host is a demonstrated single-model budget for both finalists at baseline and for the measured direct long contexts. The minimum physical capacity was not searched below 32 GB. A full working day at high utilization, full 35B residency, higher precision Muse and the 120B model remain unmeasured. At close the original 12 targets were stopped, pressure was normal, AC was connected, Low Power Mode was off, swap used was 8.5 MiB and disk space available was 136 GiB.
