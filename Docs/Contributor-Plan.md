# Plan for readers and benchmark contributors

Readers should be able to judge the findings without installing a model. A contributor with an Apple silicon Mac should be able to test a specific claim and share a small, reviewable result. An exact replay of all seven phases depends on material the project keeps separately.

## What readers can do now

| Goal | Starting point | How to tell it worked |
|---|---|---|
| Understand a finding | [Report source](../site/index.html), [methods](Methodology.md#what-we-used) and [scorecard](Results/03-Scorecard.md) | A reader can explain the roles of Hermes, Cove Mail, the local model and the simulator, then trace a result to its protocol. |
| Try one workload | [Mac walkthrough](Run-Benchmarks.md) | After the offline tests and prerequisite checks, the 14-request cache run shows first output, reused input, correctness and memory measurements. |
| Check agent behavior | [Optional Phase 3 procedure](Run-Benchmarks.md#3-optional-phase-3-agent-test) | With the approved external tool catalog, one configuration can stop after the first block and resume on the same Mac. Only 18 completed blocks produce a report. |
| Review and share | [Contribution guide](CONTRIBUTING.md) and [issue form](../.github/ISSUE_TEMPLATE/benchmark-result.yml) | The contributor sees the exact JSON before deciding to post. A reviewer can check it offline from a trusted checkout. |

The terminal commands are the common interface. The optional [run skill](../.agents/skills/run-mac-benchmarks/SKILL.md) helps choose a workload and interpret checks. The [sharing skill](../.agents/skills/share-benchmark-results/SKILL.md) helps interpret results and protect private data. Each follows the same guide a person can read.

## Validation so far

- On the study M1 Pro, one end-to-end validation with the existing pinned server and weights returned 14/14, 11,322 cached and 5,109 fresh input tokens, 49 generated tokens and zero new swap-outs. The 14 requests took 39.67 seconds in total, plus 9.34 seconds to start the server. This checks the workflow on one host. It adds no independent hardware evidence.
- A disposable copy with a separate home built the pinned server and installed Hermes. The sandboxed agent reached its prompt with an empty test catalog and exited with no remaining test listener. The offline tests cover interruption, resumption, scoring and rejection of unexpected public fields. A live Phase 3 run through this new command remains unverified.
- The convenience commands add separate adapters for installation, host checks, aggregation and sharing. The [full protocol](Reproduction-Guide.md) remains the reference for historical inputs and other phases.

## Next checks, in order

1. **Review the article and walkthrough together.** Confirm that an unfamiliar reader can find the tools, distinguish measured timings from projections and explain why a cold prompt takes longer. Publish the documentation, issue form and report links together when ready.
2. **Pilot on a second Mac.** Start with a machine that has no study dependencies. Verify installation, model download, power detection, interruption and cleanup. Test AC-only desktop readings on a physical desktop. Repeat the cache workload three times per host under comparable conditions and keep the spread as well as the median.
3. **Pilot one agent configuration if the catalog is available.** Confirm that an approved external snapshot passes both ordering checks. Run a first block and resume it. Compare the exported totals to the frozen scorer on all 18 closed blocks. Keep the catalog, raw records and personal profiles out of Git. Without that input, readers can still inspect the method and run the cache test.
4. **Review the first contribution before automating collection.** Verify the issue format and protocol, check for duplicates and document differences from the reference machine. Keep independently submitted results separate from the original study. Revisit hardware projections only with reviewed, matched evidence.
5. **Expand where contributors have questions.** Prioritize a comparable Gemma agent control, then the separate 53-batch review task. Preserve the original conditions and elapsed time for workday trials. Hardware projections require the underlying request records and stay separate from physical runs.
