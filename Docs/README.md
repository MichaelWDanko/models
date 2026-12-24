# Evaluating locally hosted agents

**Which tasks can we delegate, how often does the agent get them right, and how long does it take?** We tested Hermes with simulated Cove Mail tools on a 32 GB M1 Pro. Start with [the interactive report](https://local-agent-study.michaelwdanko.chatgpt.site) for the story or [the scorecard](Results/03-Scorecard.md) for the counts. New measurements from other Macs can help test the hardware projections.

[Current status](Research-Status.md) · [Seven-phase plan](Research-Plan.md) · [Recommendations](Recommendations.md) · [Model setup](../README.md#getting-started-with-local-models)

To see how a conversation became a score, read [what we used](Methodology.md#what-we-used). It walks through one invoice correction and links the simulator, tools, scoring scripts and hardware measurements. The method is open to inspection even when a run needs separately supplied inputs.

## Find the evidence

| If you want to… | Start here |
|---|---|
| Run a benchmark and share a result | [Mac walkthrough](Run-Benchmarks.md), [submission and review](CONTRIBUTING.md) and [contributor plan](Contributor-Plan.md) |
| Choose a model, limits and review workflow | [Recommendations](Recommendations.md), [model selection](Results/03-Model-Selection.md), [proposals](Results/04-Review.md) and [workday results](Results/07-Workday.md) |
| Compare memory and response time | [Context and generation](Results/05-Capacity.md) and [hardware projections](Results/06-Hardware.md) |
| Understand what changed on the 32 GB MacBook Pro | [Runtime results](Results/Runtime-Optimization.md) and [runtime audit guide](Runtime-Audit/) |
| Identify the exact model, runtime and agent settings | [M1 Pro baseline](Hardware/M1-Pro-32GB.md) |
| Continue the work on another machine | [Reproduction guide](Reproduction-Guide.md) and [benchmark inventory](Benchmarks/README.md) |
| Understand the scoring and reliability targets | [Methodology](Methodology.md) |
| Compare Mac Studio options | [M5 Max scenarios](Hardware/M5-Max-Projections.md) |

## Keeping the record current

- The [status page](Research-Status.md) records the last completed work, any pause and the next decision. Update it when work stops or resumes.
- Keep questions and proposed comparisons in [the plan](Research-Plan.md) and its linked phase pages. Record material protocol changes before comparing results.
- Keep reusable, synthetic inputs and drivers in [experiments](../experiments/). Describe each workload in the [inventory](Benchmarks/README.md). Store dated summaries in [Results](Results/) using the [run record](Methodology.md#run-record). Link each result to its protocol and hardware configuration.
- Keep the original M1 measurements intact. Give subsequent machines and changed configurations their own records. Revise [recommendations](Recommendations.md) when the evidence changes.
- For runtime tuning, maintain the detailed [benchmark record](Runtime-Audit/BENCHMARKS.md), [operating guidance](Runtime-Audit/FINDINGS.md) and [objectives](Runtime-Audit/OBJECTIVES.md). Link to the detailed evidence from the summary. The [April plan](Runtime-Audit/OPTIMIZE_PLAN.md) predates this study.

Publish only reviewed synthetic examples and aggregate measurements. Keep weights, caches, private profiles, credentials, personal data and raw traces out of Git.
