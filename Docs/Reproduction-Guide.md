# Repeating the study on another Mac

**First run on your Mac?** Use the [guided benchmark command](Run-Benchmarks.md) for the Gemma cache workload or a supported Phase 3 model. It handles the checks, temporary server and aggregate export. See [how to contribute](CONTRIBUTING.md) for review.

The sections below preserve the research protocol for manual comparisons, additional workloads and full controls. Read the [current status](Research-Status.md) first. The existing [runtime results](Results/Runtime-Optimization.md) are the reference.

## 1. Identify the comparison

**Matched run.** Change only the host where possible. Use the same project revision, model artifacts, runtime versions, templates, tool schemas, scoring, inputs, seeds, test order and cache conditions. Record unavoidable differences such as macOS version or power mode. If the harness changes, run the revised version on both machines before attributing a difference to hardware.

**Optimized run.** After the matched run, tune the configuration for the new machine. Keep the scored tasks fixed. Identify which changes made an improvement possible, including precision, context, reasoning and agent design. Preserve both sets of results.

## 2. Verify the checkout and inputs

Some original scripts expect `~/Models`. The guided command works in any checkout. These manual commands identify the checkout, show local changes and run offline tests. They load no model.

```sh
cd "$HOME/Models"
git rev-parse HEAD
git status --short
python3 -B -m unittest discover -s experiments -p 'test*.py'
```

The benchmark command checks the listed scripts and fixtures against the [runtime audit](Benchmarks/Runtime-Audit.sha256) and [agent study](Benchmarks/Agent-Study.sha256) manifests before running. The lists reflect the current test paths and imports.

Record the commit and any local changes with each run. If scripts or synthetic inputs differ, save the changes alongside the run record before comparing results. The original study used commit `6364ba5` with local additions, so that commit alone cannot reproduce the study. See the [results index](Research-Status.md) for each phase's commands and settings.

Run individual [experiment modules](../experiments/README.md) from the repository root with `python3 -B -m experiments.<package>.<module>`. The published measurements predate the package layout. The commands in the results pages use the current paths.

Several drivers and scorers hash source text, including imports. Moving the modules changed these fingerprints. Use the original checkout and local additions to resume a prior run, rescore its records or validate a previously exported summary. Start a fresh output directory for runs with the current checkout.

- Use the [M1 Pro configuration](Hardware/M1-Pro-32GB.md) for the model names, revisions, cache budgets and versions. Obtain weights separately after verifying publisher, revision, license and format. Keep inference offline. Record artifact digests when available.
- The [runtime driver](../experiments/runtime/checkpoints.py) uses the external wrapper `~/.local/opt/llama-1.2.0-local/start-llama-stable.sh`. Match the b13368 runtime, library environment, localhost, single slot, 1,024/256 batches, GPU offload, Flash Attention auto, reasoning off, prompt cache, continuous batching and Jinja setting. The driver supplies the model-specific flags. Its default RAM limit is 512 MiB. Specify `--ram 1024` for the adopted settings.
- Hermes checks require the managed Hermes Python environment and macOS sandbox. Build the 14-tool read-only catalog from the reviewed Cove Mail source at `c613d14` using the [catalog instructions](Runtime-Audit/BENCHMARKS.md#reproduction). The optional native fixture also checks compiled object fingerprints. Review changed builds separately. Use only a synthetic in-memory store.
- The [37-tool study loader](../experiments/agents/study_catalog.py) verifies a schema-only JSON list of ordered `name`, `description` and `inputSchema` values. Use `--catalog` with an approved matching export on a new host. Keep that snapshot outside Git. The original provider profile and raw traces are unnecessary. A different catalog needs a new baseline.
- For the 46-task study, follow the [full-catalog design](Phases/01-Reasoning.md#establish-the-control) and establish a fresh paired control. Do not substitute the 14-tool catalog or a personal Hermes profile.

## 3. Protect the Mac and isolate the trial

Inspect the selected drivers first. Record running processes and listeners, model identity, power source, disk space, pressure and swap counters. Use one owned loopback server at a time. Preserve existing services, user caches and desktop workloads. The driver uses port 19856, the timing relay uses 19866 and temporary Hermes gateways use 19843 and 19844. Check that the required ports are free.

Use temporary homes with external networking, personal paths and external actions blocked. Never connect the fixture to live mail. Do not change everyday agents or their grants. Validate tool arguments and state independently.

Apply the [resource gates](Runtime-Audit/FINDINGS.md#resource-gates-for-new-comparisons) throughout. Check monitoring on the new host before loading weights. In particular, the [current sampler](../experiments/runtime/pressure.py) expects a battery percentage from `pmset -g batt`. On a desktop that reports only AC power, validate desktop power handling first. Never bypass a failed monitor.

## 4. Select the recorded workload

Use the [inventory](Benchmarks/README.md) and the [detailed command reference](Runtime-Audit/BENCHMARKS.md#reproduction). For example, this is the 14-request cache workload with the adopted Gemma settings. **It starts a temporary inference server.** Run only during an authorized trial after the checks above.

```sh
python3 -B -m experiments.runtime.checkpoints 4 --ctx 65536 --q8 --cpu-moe 12 --no-repack --ram 1024 --turns 5
```

For the interrupted-mail RAM comparison, use the documented `--ram-sweep` command with its original defaults. For the two-hour schedule, preserve real idle time, `--mixed-mail`, the stable temporary home, fixture seed 719 and the same choice of native control. Report a reduced schedule separately. A short mocked test is never endurance evidence.

## 5. Record and compare

Check model and listener identity, actual prompt length, tool names, arguments, outcomes, counter totals and resource samples. Keep cold starts, warm follow-ups and interrupted sessions separate. Stop only owned test processes and verify the original service state afterward. Discard private temporary state.

Complete the [run record](Methodology.md#run-record) with the baseline, matched result and optimized result in separate columns. Record failed and stopped runs. Link the summary from the [status page](Research-Status.md) and update the [recommendation](Recommendations.md) if warranted.
