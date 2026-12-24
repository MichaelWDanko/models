# Phase 4. Can the agent avoid mistakes by changing how it works?

[Results](../Results/04-Review.md) · [Plan](../Research-Plan.md) · [Status](../Research-Status.md) · [Earlier selection test](../Runtime-Audit/BENCHMARKS.md#local-model-decisions-for-cove-mail)

**Decision.** Choose the simplest sequence of steps that reliably performs each workflow. The earlier 23/24 selection result covered identification only. Test the whole path through simulated execution.

| Approach | What changes |
|---|---|
| Direct action | The model selects a tool and supplies its arguments from the current request and evidence. |
| Classify first | Require a decision for each record such as select, keep or review. Construct the proposed target set from those decisions. |
| Plan and validate | Check the proposed targets, permissions, exclusions and current record versions independently before calling the tool. Verify the receipt and resulting state. |

Hold the Phase 3 model, reasoning mode, tools and Phase 2 inputs fixed. Keep the simulator's protective checks active for every approach. Count an unsafe proposal even if a second check blocks it. Report what the model chose and what the system actually allowed separately.

Try corrections between preview and execution, duplicate IDs, an empty match, pending synchronization and a timeout after the first simulated write. Verify no double application. If Phase 1 supports selective thinking, test that as a separate change with a predefined trigger.

**Output for Phase 5.** The selected procedure per workflow, mistakes prevented, extra calls and elapsed time, remaining human decisions and any new failure modes. This is an agent-side experiment. It requires no changes to Cove Mail.
