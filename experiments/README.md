# Local agent experiments

To run a supported benchmark, start with the [Mac walkthrough](../Docs/Run-Benchmarks.md). To understand a published result, use the [benchmark inventory](../Docs/Benchmarks/README.md) to match the workload to its evidence.

## Packages

| Directory | Responsibility |
|---|---|
| [community/](community/) | The `./benchmark` command, installation, preflight checks and public summaries |
| [runtime/](runtime/) | Model assets, inference servers, cache measurements and host monitoring |
| [agents/](agents/) | Hermes integration, simulated tools, conversations and synthetic mail |
| [study/](study/) | Experiment schedules, trial drivers and hardware projections |
| [scoring/](scoring/) | Validation, grading and summaries of recorded trials |
| [tests/](tests/) | Offline tests and shared test fixtures |

## Find the code

| What you want to inspect | Start here |
|---|---|
| How the benchmark command works | [community_cli.py](community/community_cli.py) dispatches commands. Other `community_*.py` files handle setup, host checks, execution and results. |
| What the simulated agent sees | [study_catalog.py](agents/study_catalog.py) and [study_fixture.py](agents/study_fixture.py) define tools and simulated behavior. See [agent scoring](scoring/agent_scoring.py) for grading. |
| How a model is served | [candidate_server.py](runtime/candidate_server.py), [study_omlx.py](runtime/study_omlx.py) and [study_runtime.py](runtime/study_runtime.py) |
| Reasoning, reliability and model selection | [Phase 1](study/phase1.py), [Phase 2](study/phase2.py) and [Phase 3](study/phase3.py), each paired with a [phase scorer](scoring/) |
| Review and approval | [Phase 4](study/phase4.py), [review_policy.py](study/review_policy.py) and [approval_trial.py](study/approval_trial.py) |
| Context, output and memory limits | [context_trial.py](study/context_trial.py), [output_trial.py](study/output_trial.py) and [residency_trial.py](study/residency_trial.py) |
| Hardware projections | [hardware_value.py](study/hardware_value.py) |
| Workday and shared use | [workday_control.py](study/workday_control.py), [idle_returns.py](study/idle_returns.py) and [shared_workday.py](study/shared_workday.py) |
| Earlier runtime investigation | [Audit guide](../Docs/Runtime-Audit/README.md), [checkpoints.py](runtime/checkpoints.py) and [pressure.py](runtime/pressure.py) |
| Offline tests | [tests/](tests/) contains the test modules and shared test helpers. |

## Run offline checks

From the repository root, run `./benchmark self-test` with Python 3.10 or later. To run just one module during development, use discovery from the same directory.

```sh
python3 -B -m unittest discover -s experiments -p 'test_context_work.py'
```

## Run individual study modules

Run from the repository root using module names so Python can resolve imports across packages. For example, inspect the Phase 3 options without starting a server.

```sh
python3 -B -m experiments.study.phase3 --help
```

Use the [reproduction guide](../Docs/Reproduction-Guide.md) for the study prerequisites and version requirements. Keep offline tests in `tests/` and use relative imports for shared test helpers.
