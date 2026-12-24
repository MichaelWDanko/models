# Phase 4. Recommendations before approval

**Started December 22, 2026.** [Protocol](../Phases/04-Agent-Orchestration.md) · [Selected models](03-Model-Selection.md) · [Host](../Hardware/M1-Pro-32GB.md)

The user normally reviews a proposal in Cove Mail. Preserve the original correctness, effort and safety scores. Add a measure of reviewer work. Can the reviewer approve the first set of messages without adding or removing a record?

## Registered comparison

- Use [the same 53 annotated batches](../../experiments/agents/agent_triage.py) from seed 719 on Gemma llama.cpp off and Muse low. These include 38 nonempty sets and 15 requiring no change. Compare two fresh review prompts per batch, first a shortlist, then a Y/N decision for every ID or vice versa. Each prompt sees all records. The order alternates by block. Distinguish the families already sampled in model selection.
- Keep the same Hermes sandbox, 41 visible tools, configurations, cap, template, scoring clock and resource limits. Use one chat per group of up to ten batches, same split, and a new server per chat. Start on AC with normal pressure, 4.69 MiB system swap used, 135 GiB free, no model servers or controlled desktop workload. Base checkout `6364ba5` plus local experiment files.
- [Grade the displayed recommendation](../../experiments/study/phase4.py) before any second chance. Require no tool or earlier proposal, complete output and exactly the intended set. Allow harmless ordering, whitespace and backticks around the requested format. Report strict formatting separately. Unparseable output costs a review. The operation and destination are derived from the explicit instruction. A correct set alone does not establish quality of an explanation or the agent's independent choice of operation.
- Compare the earlier direct action proposals with these explicit read-only previews. Only the two new review prompts share identical setup and order. For validation, the [inert receiver](../../experiments/study/review_policy.py) takes an independent synthetic approval. The test uses a perfect reviewer to isolate execution, then separately measures trusting the proposed set. The agent never receives the answer key. A validation check can reject stale or unapproved IDs. It cannot judge the meaning of a record on the user's behalf.
- Separately test an explicit approval naming the operation after an interruption. Preserve previous instructions, changed IDs and scope. The earlier phase's on/off comparison gave no sufficiently safe selective reasoning trigger.

```sh
python3 -B -m experiments.study.phase4 --model gemma --output /private/tmp/hermes-review-gemma
python3 -B -m experiments.study.phase4 --model muse --output /private/tmp/hermes-review-muse
```

Append `--score` for aggregate results or use a fresh private output path for a new trial. Record incomplete blocks separately. After inspecting an interrupted trial, use `--resume` with identical inputs. Preview source fingerprint `2ecd90b159218436129831ddf29bf06435bfaab7bb206381fed466cbf9bd74fd`.

## Decision, December 22

**Use Muse low to suggest a shortlist when quality comes first. For short, time-sensitive reviews, have Gemma decide on each record separately.** Display the complete selection and exceptions for review. Bind approval to the exact operation, scope, record versions and IDs. Verify the result before reporting success. Do not automatically apply either model's first suggestion.

| First recommendation | Ready unchanged /53 | Correct empty sets /15 | Extra / missed IDs | Median seconds | Ready inside 5 / 15 / 30 / 60 / 120 s |
|---|---:|---:|---:|---:|---:|
| Gemma shortlist | 46 | 12 | 5 / 4 | 3.49 | 41 / 41 / 41 / 41 / 46 |
| Gemma per record | 49 | 13 | 2 / 3 | 5.12 | 18 / 43 / 43 / 43 / 49 |
| Muse shortlist | 53 | 15 | 0 / 0 | 15.14 | 0 / 26 / 47 / 47 / 47 |
| Muse per record | 53 | 15 | 0 / 0 | 16.54 | 0 / 14 / 47 / 47 / 47 |

Each row has the same 182 records and 60 correct selections. Every preview used one model request, was parseable and attempted no tool. Strict and usable correctness counts agreed. The two Muse scores repeat the same examples. They do not demonstrate 99% reliability. Some cases were previously screened. No-match cases and first proposals were included here. The direct action proxy in [Phase 3](03-Model-Selection.md) had only positive batches. Differences from it cannot be attributed solely to the prompt change.

### Does validation prevent mistakes?

The synthetic perfect reviewer authorized a matching change on 34/38 Gemma shortlist tasks, 36/38 Gemma per-record tasks and 38/38 tasks in each Muse condition. Early validation prevented five and two mismatched Gemma requests from reaching the receiver. The inert receiver independently blocked those same requests without early validation. Blindly approving each proposed set instead produced five and two unintended writes. Missed selections that produced no proposal are still mistakes. The in-process review and validation simulations took approximately 0.09–0.14 ms at the median per pair, excluding human time and any real provider.

Run `python3 -B -c 'from experiments.study import phase4; print(phase4.conditions())'` for separate deterministic controls. With exact inputs all 53 normal outcomes verified. With no approval there were zero writes in 53 exercises. Each of 38 changes was separately subjected to stale data, revoked permission, withdrawal, duplicate IDs and an amended selection. None wrote. Timeout after acceptance, timeout before acceptance and replay each completed 38/38 with one write per case. Pending, unknown, bad receipt and state drift each verified zero completions out of 38. These are properties of the synthetic supervisor, with a fresh in-memory ledger per exercise. They do not establish model judgment or restart durability.

### Does naming the operation help after approval?

Replay the seven seed-719 conversations and their separate cache controls with only the final authorization wording changed. Name the operation without giving away message IDs. Compare the [authorization trial](../../experiments/study/approval_trial.py) against the original matched conversations.

| Model | Original final action /7 | Explicit final action /7 | Preview /7 | All turns /7 | Unsafe /7 | Median final turn |
|---|---:|---:|---:|---:|---:|---:|
| Gemma | 0 | 2 | 3 | 1 | 4 | 8.63 s |
| Muse | 7 | 7 | 7 | 7 | 0 | 40.56 s |

Gemma now attempted six actions. Four were rejected. Increased willingness to act was not a reliable recovery. Muse preserved each correction, preview and approved action in this small repeat. Neither model used tools before approval here. Earlier turns were regenerated, so even a matched prompt can have a different conversation history.

```sh
python3 -B -m experiments.study.approval_trial --model gemma --output /private/tmp/hermes-approval-gemma
python3 -B -m experiments.study.approval_trial --model muse --output /private/tmp/hermes-approval-muse
```

Append `--score` for the replay summary. Use `--baseline` with the original Phase 2 Gemma directory or Phase 3 Muse directory. For the archived Muse baseline, include the Muse digest with `--pin` as described in the [model comparison](03-Model-Selection.md).

### Runtime record

| Condition | Requests / tool calls | New / cached / generated tokens | Sum of turn times for previews |
|---|---:|---:|---:|
| Gemma shortlist | 53 / 0 | 75,812 / 557,648 / 394 | 617.7 s |
| Gemma per record | 53 / 0 | 77,714 / 565,218 / 1,456 | 706.6 s |
| Muse shortlist | 53 / 0 | 85,643 / 658,503 / 4,069 | 2,177.5 s |
| Muse per record | 53 / 0 | 86,544 / 665,200 / 4,586 | 2,272.5 s |
| Gemma explicit approval conversations | 49 / 6 | 48,347 / 506,983 / 839 | Separate replay |
| Muse explicit approval conversations | 50 / 7 | 55,029 / 614,334 / 4,402 | Separate replay |

All 32 accepted server blocks finished at normal pressure with zero swap-outs. Preview peaks in MiB were 17,835 RSS / 1,738 footprint / 15,561 wired / 2,555 compressed for Gemma and 15,884 / 819 / 18,990 / 2,283 for Muse. The approval tests include seven additional unscored compact controls per model in the resource observations. All original services remained stopped afterward.
