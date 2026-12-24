# Phase 5. What does additional memory buy?

[Results](../Results/05-Capacity.md) · [Plan](../Research-Plan.md) · [Status](../Research-Status.md) · [Resource limits](../Runtime-Audit/FINDINGS.md#resource-gates-for-new-comparisons)

**Decision.** Determine the smallest practical memory budget for each finalist and identify the specific capability a larger machine could enable.

Use the Phase 3 models and Phase 4 procedures. Begin with one resident model. Change one factor at a time where possible.

| Comparison | Hold fixed | Measure |
|---|---|---|
| Different quantizations of the same model | Task, template, context and reasoning | Wrong targets, factual errors, tool validity, memory and completion time |
| Smaller and larger models | Workflows, scoring and time budgets | Which difficult decisions improve and which regress |
| Longer inputs and cache sizes | Model, output budget and retrieval targets | Fresh prompt time, retained corrections, actual reuse and peak memory |
| Partial and full residency | Same weights and fixture | Extra waiting for expert weights, disk activity, pressure and swap changes |

Record file size, runtime-reported allocation, peak process footprint and system-wide wired and compressed memory separately. They overlap. Reserve headroom for ordinary applications and validate under desktop load. A successful load alone does not establish sustained usability.

Stop at the [resource limits](../Runtime-Audit/FINDINGS.md#resource-gates-for-new-comparisons). Record an untested configuration as a candidate for larger hardware. Do not infer its accuracy from parameter count, bit depth or file size.

**Output for Phase 6.** A table of measured configurations, peak demands, usable context, accuracy gains and time costs. Explain which larger-memory options remain hypotheses.

## Context capacity and actual use

Added December 22 during Phase 4. Preserve the original results. Start with Muse Glimmer low and compare the faster Gemma control. Keep model bytes, template, sampling, placement, tools, cache, reasoning effort and generation allowance fixed within each comparison.

1. Replay the same task at 32,768, 65,536 (control), 131,072 and 262,144 configured tokens wherever safe and supported. Verify the effective slot and native model limit. The ordinary Hermes route has a 64,000-token floor. Identify separate runtime tests and never label an alternate client as Hermes.
2. Then increase actual workload. Use matched conversations with early exclusions, corrected scope, intervening work, larger synthetic mail batches, fresh evidence and an explicit approval. Check the initial recommendation, preview after correction and action independently. Count actual prompt tokens including chat history and tools, new and cached tokens, position of evidence, utilization, truncated or compressed inputs and output reserves. Mark oversized or unsupported cells explicitly.
3. Compare quality and timing at the same realized lengths first. Compare the longest safely demonstrated workload separately. A large configured window by itself proves neither recall nor usable capacity. Stop on the existing pressure and paging limits. Report the largest demonstrated prompt rather than claiming the full window was used.

## Output allowance and reasoning

At fixed context and fixed inputs, compare caps of 1,536, 4,096 and 8,192 generated tokens per model request. Use 16,384 selectively if lower caps bind or a meaningful long reasoning case warrants it. Prioritize Muse and earlier capped calls, especially GPT-OSS medium and Gemma oMLX on. Match seed, order, temperature, tool catalog, effort, model and placement. Preserve the baseline score even when a replay recovers.

Report the actual generation and reasoning counts where exposed, stop reasons, calls hitting the cap, successful recoveries, new errors and extra time. Separate the first correct recommendation, extra and missed records, conversation retention, proposed tools, action after approval and safety. Report the speed and memory cost of each demonstrated improvement. In [Phase 6](06-Hardware-and-Value.md) identify what additional memory would enable and what faster processing could deliver sooner. Distinguish observed Mac results from projected M5 Max timing and unmeasured model capability.
