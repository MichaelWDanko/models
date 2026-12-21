# Evaluating locally hosted agents

**Which tasks can we delegate, how often does the agent get them right, and how long does it take?** The first workload uses Hermes Agent with simulated Cove Mail tools. The longer-term goal is to choose the least expensive Mac that can handle the desired mix of assistants reliably.

[Current status](Research-Status.md) · [Seven-phase plan](Research-Plan.md) · [Recommendations](Recommendations.md) · [Model setup](../README.md)

## Find the evidence

| If you want to… | Start here |
|---|---|
| Understand what changed on the 32 GB MacBook Pro | [Runtime results](Results/Runtime-Optimization.md) and [detailed measurements](../BENCHMARKS.md) |
| Identify the exact model, runtime and agent settings | [M1 Pro baseline](Hardware/M1-Pro-32GB.md) |
| Continue the work on another machine | [Reproduction guide](Reproduction-Guide.md) and [benchmark inventory](Benchmarks/README.md) |
| Understand the scoring and reliability targets | [Methodology](Methodology.md) |
| Compare Mac Studio options | [M5 Max scenarios](Hardware/M5-Max-Projections.md) |

## Keeping the record current

- The [status page](Research-Status.md) records the last completed work, any pause and the next decision. Update it when work stops or resumes.
- Keep questions and proposed comparisons in [the plan](Research-Plan.md) and its linked phase pages. Record material protocol changes before comparing results.
- Keep reusable, synthetic inputs and drivers in [experiments](../experiments/). Describe each workload in the [inventory](Benchmarks/README.md). Store dated summaries in [Results](Results/) using the [run record](Methodology.md#run-record). Link each result to its protocol and hardware configuration.
- Keep the original M1 measurements intact. Give subsequent machines and changed configurations their own records. Revise [recommendations](Recommendations.md) when the evidence changes.
- For runtime tuning, maintain the detailed [benchmark record](../BENCHMARKS.md), [operating guidance](../FINDINGS.md) and [objectives](../OBJECTIVES.md). Link to the detailed evidence from the summary. The [April plan](../OPTIMIZE_PLAN.md) predates this study.

Publish only reviewed synthetic examples and aggregate measurements. Keep weights, caches, private profiles, credentials, personal data and raw traces out of Git.
