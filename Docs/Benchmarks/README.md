# Benchmark inventory

Choose the workload that answers the question. Passing a direct model test, reaching a simulated tool and validating the resulting state provide different evidence.

| Workload | Inputs or implementation | What the recorded result means |
|---|---|---|
| Runtime and cache | [Request driver](../../experiments/checkpoints.py), [document generator](../../experiments/document.py) | Controlled changes to prompt endings, tool results, context and repeated requests. Compare actual server counters. |
| Narrow Hermes checks | [Isolated profile](../../experiments/cove.py), [synthetic service](../../experiments/synthetic_mail.py) | One or four search-related tools, four CLI iterations. Check fresh data and arguments. |
| Interactive read-only Hermes | [14-tool builder](../../experiments/cove_catalog.py), [20 cases](../../experiments/mail_cases.py), [terminal driver](../../experiments/interactive.py), [relay](../../experiments/bridge.py) | Real CLI, eight iterations, simulated results. Specialized controls include alternate accounts and interruption. |
| Native metadata check | [Python adapter](../../experiments/metadata_probe.py), [Swift fixture](../../experiments/metadata_probe.swift) | Four dependent metadata steps against the in-memory handler from a pinned Cove build. |
| Endurance | [Two-hour schedule](../../experiments/endurance.py), [pressure monitor](../../experiments/pressure.py), [development control](../../experiments/development.py) | One server, wall-clock waits, mixed reads and reports. The 93-check result included the optional native fixture. |
| Direct decision screen | [Synthetic decisions](../../experiments/mail_decisions.json), [grading](../../BENCHMARKS.md#local-model-decisions-for-cove-mail) | Seven simplified tools, 20 initial proposals plus six follow-ups. Never dispatch these proposals. |
| Full-catalog Hermes study | [Trial protocol and evidence](../../BENCHMARKS.md#full-cove-mail-catalog-through-hermes), [summary](../Results/Runtime-Optimization.md) | Historical 37 Cove definitions plus four utilities with simulated operations, 12 iterations and independent receipt checks. |
| Offline unit tests | [Fixture and scoring tests](../../experiments/test_trials.py) | Tests of the drivers and monitors. They produce no model-quality measurements. |

## Choosing a comparable run

The direct decision screen used temperature 0, seed 719 and 1,536 maximum output tokens. Keep these distinct from the fixture seeds used to vary synthetic lookup data. The historical full-catalog study used temporary tool definitions and a simulator. For future comparisons, version the simulated catalog, expected results, receipt checks and prompt formatting together. Run both controls against that same version.

For exact historical arguments, see the [runtime commands](../../BENCHMARKS.md#reproduction). For another machine, start with the [reproduction guide](../Reproduction-Guide.md).
