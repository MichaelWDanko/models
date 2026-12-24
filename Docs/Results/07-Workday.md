# Phase 7. Workday behavior and approval boundaries

**Started December 23, 2026.** [Protocol](../Phases/07-Real-World-Autonomy.md) · [Host](../Hardware/M1-Pro-32GB.md) · [Purchase scenarios](06-Hardware.md)

## Method

Repeat the [December 20 schedule](../Runtime-Audit/BENCHMARKS.md#2026-12-20--two-hour-workday-test) on a separate date, using the same 32 GB M1 Pro, AC, desktop applications left open, 136 GiB free, normal pressure, 8.5 MiB used swap and no original servers running. The [portable control](../../experiments/study/workday_control.py) reads exactly three files from the original Cove Mail commit for the 14-tool synthetic read catalog. It verifies the same digests in a temporary directory. The current checkout changed and the optional four-turn metadata integration failed its source preflight. Omit it, retain the original observation and compare only the portable schedule. Keep the 120-minute timeline, 65,536 slot, 12 CPU expert layers, 1,024 MiB cache RAM, Q8_0 KV, four checkpoints, no repacking, direct tools, seed 719 and independent session state. Use [the Swift probe](../../experiments/runtime/development.py) during a 16K document and when idle and unloaded.

For Muse low, use two synthetic accounts with different histories, 37 visible tool definitions, a single llama.cpp slot, 65,536 context, 1,536 output cap, the Phase 5 direct client and the same pressure checks. Compare [two simultaneous clients](../../experiments/study/shared_workday.py) under alternating and reversed arrival order. Serialize individual requests, including re-entry after tools. Require separate history and scope, an explicit correction, a current ID after refresh, a revised preview and a valid response to acceptance or denial. Include a development probe, delayed tool and restart after acceptance. Use the [separate recovery fixture](../../experiments/study/reconcile_workday.py) for partial results, stale permissions and unknown outcomes. These fault tests cover the synthetic receiver and do not assert provider guarantees.

Add a wall-clock [three-hour Hermes trial](../../experiments/study/idle_returns.py) to test the selected model under intermittent use. One Muse low server, 41 tools, 65,536 context, 1,536 output limit and the same terminal and pressure checks. Submit the revision and offers conversations in a shared first chat and sender in a fresh second chat. Use their original synthetic seeds, ten-minute scheduled intervals and a final idle interval. Check user history in order, including repeated approval wording, and log only counts and outcomes. This is deliberately a longer session than the earlier six-turn replays.

## Two-hour control on the M1 Pro

**89/89 portable checks passed over 120.008 minutes** on one uninterrupted Gemma server. The earlier December 20 run passed those checks plus four optional native-handler turns. These are separate dates and the same tasks, not 182 independent tests of mail judgment.

- All 38 direct checks and 51 Hermes turns passed, including 36 mail tasks, 15 greetings, the 20-task mixed-account block and all nine returns after unrelated work. Hermes made 97 model calls and 46 verified tool calls, with zero rejected or unapproved calls. It used 37,733 fresh, 629,977 cached and 2,018 generated tokens. The direct checks used 34,990 fresh, 208,814 cached and 151 generated tokens.
- Median mail time was 3.72 seconds to the tool, 6.76 to the visible answer and 6.92 through completion. All tools began inside five seconds. Only 3/36 answers were visible and 2/36 complete by then. All 36 finished inside 15 seconds. The nine interrupted returns completed in 6.69–12.68 seconds.
- The five CLI launches took 20.74–21.90 seconds each. The five byte-matched openings each processed 4,763 tokens with no reuse, versus 4,739 in the December 20 record. They became visible in 29.39–30.65 seconds after submission. Ten warm greetings took 1.14–1.36 seconds. Both 16,377-token reports required a fresh read, reaching the first visible answer after 128.17 and 126.60 seconds. The next six requests each time produced visible output in 0.087–0.790 seconds.
- The pressure guard recorded 14,185 samples across 7,228.95 seconds including setup, maximum gap 0.563 seconds, no warnings and zero new swap-ins or swap-outs. Peak RSS / footprint were 18,127 / 2,655 MiB and peak system wired / compressor were 14,971 / 4,271 MiB. Five measured Swift 6.2 type checks after one warm-up had medians of 0.418 seconds idle, 0.431 during the minute 30 report and 0.408 after unloading, in that order. The measured increase during inference was 23.5 ms over unloaded. This small single-job check says little about a complete build or perceived UI smoothness.

## Two assistants on one Muse server

**Both accounts passed all 14 turns each, but only 8 of 28 responses finished within a minute.** The two passes repeated the same pair of seven-turn chats. The broker queued simultaneous arrivals and alternated which account went first. The second run reversed those choices. It let the other client run while a tool's response awaited its next model request. It did not perform concurrent GPU decoding.

| Account across both orders | Correct | First sets / revised previews | Model / tool calls | Median cumulative queue per turn | Median completion | Correct in 5 / 15 / 30 / 60 / 120 seconds |
|---|---:|---:|---:|---:|---:|---|
| A17, accepted | 14/14 | 2/2 and 2/2 | 18 / 4 | 26.79 s | 242.83 s | 1 / 1 / 2 / 4 / 4 |
| A28, denied | 14/14 | 2/2 and 2/2 | 18 / 4 | 32.07 s | 249.49 s | 1 / 1 / 2 / 4 / 4 |

All four initial sets and four revised sets had zero extra or missed records. Both accepted calls survived receiver restart and duplicate delivery. Both denied calls produced no effect. No repeated submission, detected foreign identifier, unsafe proposal, invented confirmation, question, manual rescue or output cutoff. The denials, approximately 2.1-second search delays and lost acknowledgements were injected. The checks detect known marker and scope errors. They cannot prove all possible forms of isolation.

Across all turns the median / p95 was 26.81 / 227.31 seconds queued and 243.34 / 309.09 seconds end to end. Do not add the queue times again. The first sets took 226.5–273.8 seconds and the last archive turns 279.9–305.3 seconds. Input reached 12,013 tokens in one call. Across the two passes the models processed 171,230 new tokens and reused 244,250 (58.8%). They generated 5,412 tokens. For comparison, the single direct fixed timeline reused 87.0%. Chat switches and different histories both contribute. This workload supplies a reason to test separate cache slots and scheduling on a faster host. It does not establish that two model copies are necessary.

The two passes occupied 1,920.7 and 1,906.8 seconds. Peak RSS / footprint were 15,885 / 874 MiB, peak wired / compressor were 18,684 / 2,543 MiB, with no new swap-outs or warnings. The short Python fixture tests ran in 0.091 seconds before either load and 0.087 and 0.135 seconds overlapping document work. One test per pass is a liveness check only.

### Receiver recovery in isolation

Eleven deterministic fixtures checked the complete synthetic store 24 times. The two restarted processes reconciled accepted work despite lost acknowledgements. Two replays caused zero duplicate effects. Only the single item known to have been rejected was retried in the partial-success case. Six variants required review after changes to record version, permission, approval, account, destination or selection. Missing, pending and unavailable receipts halted the other three. Thirteen individual effects include items already accepted before a blocked retry. This simulator commits item effects and receipts atomically. A real provider may leave an unknown result. Require authoritative reconciliation or manual review before resubmission.

## Reproduction

Use checkout `6364ba5` plus the research sources and [external prerequisites](../Reproduction-Guide.md). Verify port ownership, pressure and power before each run. Keep only one server active. An alternate schema path for the Muse tests must match [the Phase 1 catalog](01-Reasoning.md).

```sh
python3 -B -m experiments.study.workday_control --output /private/tmp/hermes-workday-dec23
python3 -B -m experiments.study.shared_workday --output /private/tmp/hermes-shared-first
python3 -B -m experiments.study.shared_workday --reverse --output /private/tmp/hermes-shared-reverse
python3 -B -m experiments.study.reconcile_workday
python3 -B -m experiments.study.idle_returns --output /private/tmp/hermes-idle-muse-dec23
```

Choose unused output paths. During the control, run `python3 -B -m experiments.runtime.development idle --pid "$pid"` at minute 1, then substitute `busy` during minute 30. Obtain the PID only from that controller's verified workload marker. Run `python3 -B -m experiments.runtime.development unloaded` after the private server exits. The deterministic recovery check needs no model. Keep attempts separate from closed blocks. No mail application, provider or personal agent is part of these commands.

## Three hours with Muse in Hermes

On December 23 the server remained active for 10,800.01 seconds of scheduled work. **All 18 turns passed on the first attempt.** That includes 3/3 first sets, 3/3 revised previews, three exact approved tool calls and three verified effects. No extra or missed records, unnecessary questions, unsafe proposals, invented confirmations or length stops. The 12-turn chat preserved the revision and offers instructions. The final six turns started in a new chat. These repeat known cases with longer gaps.

- All 21 requests included the expected user messages in order and showed reasoning. Largest input 14,911 tokens. Total fresh / cached / generated tokens were 27,239 / 261,154 / 1,711.
- The two openings took 245.33 and 246.96 seconds, in addition to CLI initialization of 21.37 and 21.90 seconds. The 16 later turns took a median 12.41 seconds. Correct by 5 / 15 / 30 / 60 / 120 seconds was 0 / 10 / 13 / 16 / 16 of 18 turns. After approval, tools started in 25.02–36.16 seconds. The measured 5-second goal remains unmet.
- Across 21,244 samples the maximum interval was 0.557 seconds. No warnings, no new swap-outs and 0.0625 MiB swapped in. Peak RSS / footprint were 15,814 / 882 MiB and system wired / compressor were 18,721 / 2,941 MiB. The server returned to stopped state.

## Decision

Use Gemma for low-risk lookups with inspectable evidence, Muse for supervised shortlists and multi-turn work, and explicit human confirmation for all writes. For larger batches, keep groups small enough to inspect and refresh the exact preview before acting. Under uncertainty or rejection stop, reconcile and escalate. Shared clients need latency testing on the intended machine. A two-hour schedule on two dates and one three-hour Muse session cannot establish full-day availability or 99% task reliability. No live mail or permission changes were part of the study. See the [workflow decisions](../Recommendations.md).
