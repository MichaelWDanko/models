# Benchmark inventory

Choose the workload that answers the question. Passing a direct model test, reaching a simulated tool and validating the resulting state provide different evidence.

| Workload | Inputs or implementation | What the recorded result means |
|---|---|---|
| Runtime and cache | [Request driver](../../experiments/runtime/checkpoints.py), [document generator](../../experiments/runtime/document.py) | Controlled changes to prompt endings, tool results, context and repeated requests. Compare actual server counters. |
| Narrow Hermes checks | [Isolated profile](../../experiments/agents/cove.py), [synthetic service](../../experiments/agents/synthetic_mail.py) | One or four search-related tools, four CLI iterations. Check fresh data and arguments. |
| Interactive read-only Hermes | [14-tool builder](../../experiments/agents/cove_catalog.py), [20 cases](../../experiments/agents/mail_cases.py), [terminal driver](../../experiments/agents/interactive.py), [relay](../../experiments/agents/bridge.py) | Real CLI, eight iterations, simulated results. Specialized controls include alternate accounts and interruption. |
| Native metadata check | [Python adapter](../../experiments/agents/metadata_probe.py), [Swift fixture](../../experiments/agents/metadata_probe.swift) | Four dependent metadata steps against the in-memory handler from a pinned Cove build. |
| Endurance | [Two-hour schedule](../../experiments/runtime/endurance.py), [pressure monitor](../../experiments/runtime/pressure.py), [development control](../../experiments/runtime/development.py) | One server, wall-clock waits, mixed reads and reports. The 93-check result included the optional native fixture. |
| Direct decision screen | [Synthetic decisions](../../experiments/agents/mail_decisions.json), [grading](../Runtime-Audit/BENCHMARKS.md#local-model-decisions-for-cove-mail) | Seven simplified tools, 20 initial proposals plus six follow-ups. Never dispatch these proposals. |
| Full-catalog Hermes study | [Trial protocol and evidence](../Runtime-Audit/BENCHMARKS.md#full-cove-mail-catalog-through-hermes), [summary](../Results/Runtime-Optimization.md) | Historical 37 Cove definitions plus four utilities with simulated operations, 12 iterations and independent receipt checks. |
| Phase 1 paired Hermes study | [Driver](../../experiments/study/phase1.py), [scorer](../../experiments/scoring/score_phase1.py), [ordered catalog](../../experiments/agents/study_catalog.py), [simulator](../../experiments/agents/study_fixture.py), [results](../Results/01-Reasoning.md) | New control with 46 continuity tasks and 12 previously unseen challenges per configuration. |
| Phase 2 reliability | [Driver](../../experiments/study/phase2.py), [scoring](../../experiments/scoring/score_phase2.py), [results](../Results/02-Reliability.md) | Two passes over 200 scenarios and 35 matched controls. |
| Phase 3 model screen | [Driver](../../experiments/study/phase3.py), [scoring](../../experiments/scoring/score_phase3.py), [results](../Results/03-Model-Selection.md) | Seven completed configurations, each covering 46 primary cases twice. |
| Phase 4 reviewed proposals | [Preview](../../experiments/study/phase4.py), [approval](../../experiments/study/approval_trial.py), [results](../Results/04-Review.md) | Shortlist versus one choice per ID and explicit approval after corrections. |
| Phase 5 capacity | [Output caps](../../experiments/study/output_trial.py), [Hermes windows](../../experiments/study/agent_windows.py), [direct inputs](../../experiments/study/context_trial.py), [residency](../../experiments/study/residency_trial.py), [results](../Results/05-Capacity.md) | Match capacity separately from use. Check first and revised proposals, simulated effects and resource costs. |
| Phase 6 hardware value | [Offline estimator](../../experiments/study/hardware_value.py), [scenarios](../Results/06-Hardware.md) | Reprice measured request traces in seconds at alternative rates while preserving all outcomes. |
| Phase 7 workday | [Control](../../experiments/study/workday_control.py), [shared clients](../../experiments/study/shared_workday.py), [recovery](../../experiments/study/reconcile_workday.py), [idle returns](../../experiments/study/idle_returns.py), [results](../Results/07-Workday.md) | Portable two-hour control, paired queues, receiver faults and longer intermittent Hermes sessions. |
| Offline unit tests | [Fixture and scoring tests](../../experiments/tests/test_trials.py) | Tests of the drivers and monitors. They produce no model-quality measurements. |

## Choosing a comparable run

The direct decision screen used temperature 0, seed 719 and 1,536 maximum output tokens. Keep these distinct from the fixture seeds used to vary synthetic lookup data. The historical full-catalog study used temporary tool definitions and a simulator. For future comparisons, version the simulated catalog, expected results, receipt checks and prompt formatting together. Run both controls against that same version.

For exact historical arguments, see the [runtime commands](../Runtime-Audit/BENCHMARKS.md#reproduction). For another machine, start with the [reproduction guide](../Reproduction-Guide.md).
