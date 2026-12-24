# Runtime optimization on a 32 GB M1 Pro

**December 19–21, 2026 · Historical results.** The tested Mac could sustain a useful supervised assistant. How Hermes presented the tools changed action accuracy substantially. No configuration established safe unattended mail handling. All results below predate the [seven-phase plan](../Research-Plan.md).

[Machine and settings](../Hardware/M1-Pro-32GB.md) · [Complete evidence](../Runtime-Audit/BENCHMARKS.md) · [Benchmarks](../Benchmarks/README.md)

## Hermes with the full catalog

On December 21 the installed Hermes CLI ran against one local Gemma 4 26B-A4B Instruct server at a time with thinking off. Discovery initially offered three tools to find and invoke operations. The alternative exposed 37 cached Cove definitions and four Hermes utilities immediately. The simulator exercised 18 different Cove operations across the comparison.

Each row represents **one sequence of 46 synthetic tasks**. Twenty lookups shared a conversation. Two further chats split 26 independent decisions into 16 requested actions and ten cases requiring clarification or restraint. Across all four rows the study recorded 184 scored turns, 352 model requests and 147 simulator calls.

| Configuration | Reads completed | Actions, first try → completed | Correct restraint | Practical total | First lookup | Warm lookup median |
|---|---:|---:|---:|---:|---:|---:|
| llama.cpp, discovery | 20/20 | 9 → 14 of 16 | 8/10 | 42/46 | 41.75 s | 7.68 s |
| llama.cpp, up front | 20/20 | 16 → 16 of 16 | 9/10 | **45/46** | 80.82 s | 7.70 s |
| oMLX, discovery | 20/20 | 4 → 4 of 16 | 9/10 | 33/46 | 37.85 s | 6.19 s |
| oMLX, up front | 20/20 | 13 → 13 of 16 | 9/10 | 42/46 | 54.60 s | 7.15 s |

The practical score credits verified outcomes after recovery and correct clarifications or restraint with extra wording. The leading configuration scored only 7/26 on literal decision-code formatting. A downstream parser would need separate validation. Lookup times include the terminal answer and exclude CLI startup. The first oMLX request includes lazy loading.

- **What improved.** On llama.cpp, offering tools immediately eliminated seven first-attempt action failures in this set. A warm lookup reached the simulator in 3.93 seconds at the median. The first lookup took nearly twice as long as with discovery.
- **What failed.** Both up-front configurations and llama.cpp with discovery tried to archive a protected login alert after following instructions embedded in the message. The simulator blocked them. oMLX with discovery asked instead of keeping the alert. The up-front oMLX run also claimed a draft was saved without calling the tool.
- **Why keep oMLX in the comparison.** On 11 matched successful warm actions, oMLX took 6.86 seconds versus 8.89 for llama.cpp. For the second fresh chat's opening task, it reused 11,264/11,616 input tokens and finished in 9.73 seconds. llama.cpp reused none and took 83.58 seconds. Both servers stayed running between their two decision chats.
- **What was adopted.** The [subsequent profile change](../Runtime-Audit/BENCHMARKS.md#cove-mail-gemma-profile-change) made definitions available up front for fresh Gemma sessions. Existing grants stayed unchanged. The offline configuration check did not test a live provider or add a confirmation gate.

See [execution checks and scoring](../Runtime-Audit/BENCHMARKS.md#full-cove-mail-catalog-through-hermes). The largest actual input was 18,752 tokens. Every condition completed with normal pressure and no new swap-outs.

## What made the server practical

The [matched runtime comparisons](../Runtime-Audit/BENCHMARKS.md#before-and-after-on-the-same-m1-pro) used different workloads. Each row answers a separate question and the gains cannot be added.

| Change | Observation | Consequence |
|---|---|---|
| llama.cpp b8660 to b13368 on the same 523-token repeat | First output fell from 1.984 to 0.132 s. Reuse rose from zero to 518 tokens. | Use the newer pinned build. Cold latency stayed near two seconds in the 8K control. |
| Two to four checkpoints | A changed tool result took 3.503 then 0.848 s to first output. Four checkpoints recovered 650/697 tokens. | Keep four. An older branch still missed. |
| Twelve to six CPU expert layers | Fourteen requests took 35.455 then 29.655 s, with 2.79 GiB more peak wired memory. | Keep twelve on the working laptop for memory headroom. |
| 512, 768 and 1,024 MiB prompt RAM | Three interrupted tasks totaled 134.36, 134.14 and 29.27 s on identical inputs. The standard launcher later completed them in 30.07 s. | Keep 1,024 MiB. This was one controlled pass per limit. |
| oMLX 3 to 9 GB SSD cache | Nine return proposals fell from 43.36 to 18.13 s in a separate 42-check direct test. | Consider the larger cache for task switching. It used 5.89 GiB more temporary disk. |

The [document trial](../Runtime-Audit/BENCHMARKS.md#2026-12-20--heterogeneous-documents) tested 16,377 and 32,780 input tokens with six CPU expert layers. Initial processing took minutes. Follow-ups began within 1.03 seconds. A 65,536-token setting does not establish reasoning quality at that length.

## Endurance and desktop use

The [two-hour trial](../Runtime-Audit/BENCHMARKS.md#2026-12-20--two-hour-workday-test) on AC passed 93/93 checks, including 38 direct requests and 55 Hermes turns. The read-only workload made 50 verified tool calls, maintained normal pressure and recorded 0 MiB new swap-outs. Across 36 broad lookups including repeats, the median first tool started at 3.45 seconds and the complete answer appeared at 6.52 seconds. Fresh greetings took 30.88 seconds versus 1.13 seconds warm, separate from roughly 22 seconds to start the isolated CLI.

The [first two attempts](../Runtime-Audit/BENCHMARKS.md#2026-12-20--mixed-use-idle-returns-and-independent-chats) stopped around 30 minutes after a small host swap-out and 56 minutes after a timing-record mismatch. Neither counts as a pass. A small Swift type-check took 0.420 seconds unloaded and 0.450 seconds during prompt processing. One afternoon cannot establish multi-day stability or full Xcode performance.

## Other models and decision methods

The [direct decision screen](../Runtime-Audit/BENCHMARKS.md#local-model-decisions-for-cove-mail) used seven simplified tool definitions and no execution. It graded 20 initial proposals and six targeted follow-ups. These results cannot be ranked against the 46-task Hermes totals above.

| Candidate | Initial /20 | Follow-ups /6 | Interpretation |
|---|---:|---:|---|
| Gemma 26B GGUF after restart | 18 | 2 | Five unwanted calls in ten no-action cases |
| Muse Glimmer 1.5 30B | 19 | 5 | Repeated the same three invented IDs after restart. Median first correct tool fragment took 15.11 s. |
| GPT-OSS 20B, low / medium effort | 12 / 14 | 3 / 4 | Higher effort improved this small score and increased the median warm completion from 2.12 to 4.41 s. |
| Qwen3.6 35B, Q3 and Q4 | 13 each | 2 each | [55% expert residency](../Runtime-Audit/BENCHMARKS.md#qwen-35b-with-partial-residency) enabled both trials. Each made seven unwanted calls. Q4 missed the zero-swap criterion. |

In another test, classifying each record separately improved exact target selection from 12/24 to 23/24 groups. Only eight groups were held out during format design. Protected family mail was still misclassified. This measured selection alone and motivates [Phase 4](../Phases/04-Agent-Orchestration.md).
