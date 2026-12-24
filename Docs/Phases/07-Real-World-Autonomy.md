# Phase 7. What can run reliably throughout the day?

[Results](../Results/07-Workday.md) · [Plan](../Research-Plan.md) · [Status](../Research-Status.md) · [Earlier two-hour trial](../Runtime-Audit/BENCHMARKS.md#2026-12-20--two-hour-workday-test)

**Decision.** For each workflow, recommend independent use, review before action or escalation. Use the Phase 6 finalist, or qualify the current Mac separately if other hardware is unavailable.

Start with the [two-hour schedule](../../experiments/runtime/endurance.py) on a single resident model. Repeat on independent days with a representative desktop workload. Keep the original schedule as a control, then test longer sessions, idle returns, intervening document work and fresh conversations.

| Stress case | Required evidence |
|---|---|
| Two agents sharing one model | Measure queue delays and completions per agent. Check that no account, tool result or conversation crosses sessions. |
| Changed instructions, permissions or record versions | Refresh state, respect the latest scope and stop when permission is missing. |
| Slow tools, partial failures and restart after an accepted action | Reconcile the result before retrying. No duplicate side effects or invented confirmations. |
| Normal development activity | Track pressure, swap changes, response times and a repeatable development task. Record usability concerns separately. |

Use synthetic accounts and isolated tools throughout. Count intervention, unnecessary questions and failures alongside correct completions. Separate naturally occurring issues from injected faults. Preserve partial and stopped runs. A short passing run cannot establish all-day safety.

**Final output.** Publish a per-workflow recommendation, operating configuration, remaining risks, actions requiring review and conditions for retesting. Evaluating unattended behavior in a simulator grants no live permissions.
