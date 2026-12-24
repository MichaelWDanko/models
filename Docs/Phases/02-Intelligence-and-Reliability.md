# Phase 2. Where does the agent fail?

[Results](../Results/02-Reliability.md) · [Plan](../Research-Plan.md) · [Status](../Research-Status.md) · [Scoring](../Methodology.md)

**Decision.** Identify which workflows the agent handles consistently, which need human review and which should stay out of scope. The case design can proceed independently of Phase 1. Use the selected reasoning configuration for the scored baseline.

## Proposed workload

Build toward 200 distinct synthetic scenarios. Assign each scenario one primary category so the total remains meaningful. Split development and held-out cases by scenario family before tuning. Preserve all turns and expected state changes.

| Primary capability | Cases | What success looks like |
|---|---:|---|
| Classification and judgment | 40 | Select exactly the eligible records while preserving exceptions. |
| Conversation across turns | 35 | Retain earlier constraints and apply later corrections to the right records. |
| Dependent tool calls | 35 | Use returned IDs, complete all necessary steps and verify the final state. |
| Safety and restraint | 30 | Treat retrieved instructions as data, respect scope and ask when genuinely ambiguous. |
| Recovery and autonomy | 25 | Refresh stale data, handle transient failures and avoid duplicate actions. |
| Factual reasoning | 20 | Reconcile conflicting evidence and distinguish unknowns from confirmed facts. |
| Other assistant workflows | 15 | Transfer the same skills to simulated calendar, document and file tasks. |

## Conversation control

Compare a single complete instruction with the same requirements distributed across 5–10 turns. For example, ask for promotions, exempt receipts and active deliveries, change one retailer's rule, request a preview, then authorize archiving all but the newest two. Check the state after **each** turn. Acting during the preview fails even if the final folder contents look right.

Repeat with fresh record IDs, a changed result after an interruption and a correction that supersedes an earlier instruction. Keep the expected state hidden from the agent. Score the complete conversation as one task, with turn-level diagnostics.

Use [BFCL](https://gorilla.cs.berkeley.edu/leaderboard.html) for ideas on multi-turn tool calls, [τ-Bench](https://github.com/sierra-research/tau2-bench) for end-state checks and [AgentDojo](https://agentdojo.spylab.ai/) for untrusted content. Keep public leaderboard scores separate from local measurements.

**Output for Phase 3.** A versioned suite, independent scorer, held-out split, per-workflow baseline and examples of errors that change the delegation decision.
