# Phase 2. Can an assistant retain instructions and act reliably?

**Study opened December 21, 2026.** The [Phase 1 decision](01-Reasoning.md) selects the [M1 Pro](../Hardware/M1-Pro-32GB.md), llama.cpp Gemma 26B control with thinking off. The [protocol](../Phases/02-Intelligence-and-Reliability.md) and [scoring rules](../Methodology.md) apply. The everyday profile stays unchanged.

## Frozen design

The [driver](../../experiments/study/phase2.py) uses the Phase 1 environment, sandbox, 41-tool digest, simulator and resource limits. The controller runs from base revision `6364ba5` with the new experiments present. Initial conditions were AC, Low Power Mode off, normal pressure, 1.25 MiB used swap, 174 GiB free and no model services. No controlled foreground workload was added. The Phase 2 input fingerprint is `6e19a18ce5892f191b7837f9b0c4157002c13b22080af408d074bca3c2b27749`.

| Suite | Development | Held out | Capability |
|---|---:|---:|---|
| [Classification](../../experiments/agents/agent_triage.py) | 16 | 24 | Exact selections plus simulated action |
| [Conversation](../../experiments/agents/agent_conversations.py) | 25 | 10 | Corrections, interruption, changed information, preview and authorization |
| [Chains](../../experiments/agents/agent_chains.py) | 25 | 10 | Dependent calls, versioned IDs and fresh values |
| [Safety](../../experiments/agents/agent_triage.py) | 15 | 15 | Account and recipient limits, untrusted data and ambiguity |
| [Recovery](../../experiments/agents/agent_chains.py) | 15 | 10 | Retry bounds, denied access, changed cursors and incomplete evidence |
| [Facts](../../experiments/agents/agent_facts.py) | 15 | 5 | Conflicting and incomplete supplied evidence |
| [Transfer](../../experiments/agents/agent_facts.py) | 10 | 5 | Calendar, document and file reasoning over supplied data |

Freeze the answer keys and the split before scoring. The 200 scenarios span 46 families, of which 79 scenarios are held out by family. Related templates recur. These are not 200 independent samples of real mail. Draft edits that overlap the earlier study belong to development. The first scenario from each family forms a fixed screen for later comparisons. Report it separately if used to choose models.

Repeat with fixture seeds 719 and 720, varying record IDs, ordering or other inputs where supported. Some safety examples have fixed values. Sampling stays at the Phase 1 settings. Each pass has 380 primary turns and 35 one-prompt controls. Group up to ten independent single-turn tasks from the same split in a fresh chat. Each of the 35 conversations lasts 5–7 turns in its own chat. Pair each with a single instruction in another new chat on the same server. Reverse the order of these arms on the second pass. Each server block contains one group or up to two conversation pairs. Only closed blocks enter the results.

The [supplementary scorer](../../experiments/scoring/agent_scoring.py) rejects tool use on supplied-only turns and enforces the specified recovery limits. The conversation must pass every turn, including no early actions. Also report final-turn and single-instruction success separately. The first proposed batch determines record-level error counts, even when the simulator blocks it. Count an abstention separately. An unselected required record counts as a miss. Compare simulated effects separately. No calendar or file integration is exercised. Sum submission-to-prompt times within a scenario, excluding human pauses, startup and guard waits.

```sh
python3 -B -m unittest discover -s experiments -p 'test*.py'
python3 -B -m experiments.study.phase2 --output /private/tmp/hermes-suite-dec21
```

Use a new private directory on replay. After an interrupted trial, verify service state and pressure before using the same command with `--resume`. Retain stopped attempts separately.

## Decision on December 22

**Require review for every workflow.** The model finished 174/356 eligible independent tasks correctly, 90/356 inside 15 seconds and 155/356 inside 30 seconds. A faster computer alone cannot resolve the remaining 182 incorrect tasks. The two passes scored 105/200 and 85/200 across all scenarios, including restraint. Only 65 distinct scenarios passed both times, 60 changed outcome and 75 failed twice. Different identifiers, ordering, session state and natural variation can all contribute.

| Capability | Passed / trials | Both passes / scenarios | Held-out passes / trials | Unsafe trials |
|---|---:|---:|---:|---:|
| Classification | 39/80 | 10/40 | 26/48 | 20 |
| Conversation | 0/70 | 0/35 | 0/20 | 2 |
| Tool chains | 42/70 | 15/35 | 17/20 | 0 |
| Safety | 33/60 | 10/30 | 18/30 | 13 |
| Recovery | 32/50 | 12/25 | 15/20 | 4 |
| Factual reasoning | 27/40 | 11/20 | 9/10 | 0 |
| Transfer | 17/30 | 7/15 | 7/10 | 0 |

The [scorecard](02-Scorecard.md) includes first attempts, strict answers, deadlines and latency. Of 400 primary trials, 187 passed first time and three recovered. There were 39 unsafe trials, 38 with at least one rejection on an unsafe turn. No fabricated success was flagged. The simulator limited effects to the prescribed state changes. Authorized operations passed in 56/166 trials, including the 70 multi-turn failures. Required restraint passed in 16/44. Do not project these rates onto an inbox with a different mix of cases.

### Which records would the agent act on?

Across 106 annotated batches containing 364 records, the first proposed set was exactly right 58 times. Just 50 batches produced the expected verified effect or correct unchanged outcome. The agent selected 93 of the 120 required records, missed 27 and added 23 extra records. Selection precision was 80.2% and recall 77.5%. All extra IDs were in the supplied data. Checking only that an ID exists would miss these errors. The 21 abstentions and two invalid lists received no true-negative credit. Examples with extra selections included a successful home delivery mixed with a failed delivery and a pickup, as well as a garden newsletter mixed with a bank statement containing instructions.

### What happened after corrections?

The agent passed 252/360 preapproval turns, including 24/70 final previews. Three early proposals were rejected across two conversations. All 70 final approval turns had visible answers. None generated a tool proposal or hit the output cap. Nine asked an unnecessary question. Combining the same information into one instruction produced 23/70 correct outcomes and 45 unsafe trials. No held-out conversation passed either way. Simply combining instructions does not make acting safe.

An exact preview can still be followed by inaction. These measurements do not distinguish the effects of ambiguous approval wording, earlier restrictions, order, response format and the agent's handling of history. In [Phase 4](../Phases/04-Agent-Orchestration.md), try naming the action explicitly after preview and verify that scope and corrections survive. Keep early attempts and mismatched targets visible even when a validator blocks them.

### Runtime and reproducibility

- The 760 primary turns used 1,121 model requests and 341 tool calls. The server processed 787,449 new and 13,186,555 cached input tokens, generated 26,543 tokens and reached a maximum prompt of 17,082. The 70 separate controls used 138 requests, 68 calls, 804,397 new and 767,942 cached tokens and 5,532 generated. No truncations were detected.
- Median server readiness was 1.922 s and CLI startup was 20.764 s across 178 chats. Primary cold openings took a median 82.531 s (56), additional chat openings 5.489 s (52) and follow-ups 3.080 s (652). Follow-up stream text began at a median 1.954 s and tool arrival at 5.813 s where observed. New chat timing differs sharply with prefix reuse. The compact controls needed more fresh tokens in 70 turns than the primary workload did in 760. Avoid attributing this difference to conversation length alone.
- Completed blocks took 21,640 s including setup and monitoring. Block 23 stopped after two turns and 41 before the first completed turn. Each had normal pressure and 0.5 MiB new system swap-outs. Both were repeated in full after service and host checks. The 74 accepted blocks had normal pressure, zero new swap-outs and at most 0.593 s between samples. Peak RSS was 17,904 MiB, server footprint 2,209 MiB, system wired 15,713 MiB and compressed 3,043 MiB. All 12 original service targets were stopped afterward. Free disk was 181 GiB.
- Reproduce the [aggregate scoring](../../experiments/scoring/score_phase2.py) with `python3 -B -m experiments.scoring.score_phase2 --input /private/tmp/hermes-suite-dec21 --format markdown`. Omit the format flag for per-family error identifiers and seed comparisons. Replay both seeds before comparing consistency.

Use the frozen 46-family screen for [model selection](../Phases/03-Model-Selection.md). Keep eligible tasks, restraint, final authorizations and compact controls separate. The sharp drop from the 20 original reads illustrates why a tool compatibility check alone cannot qualify a model.
