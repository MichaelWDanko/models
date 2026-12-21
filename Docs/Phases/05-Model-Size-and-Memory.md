# Phase 5. What does additional memory buy?

[Plan](../Research-Plan.md) · [Status](../Research-Status.md) · [Resource limits](../../FINDINGS.md#resource-gates-for-new-comparisons)

**Decision.** Determine the smallest practical memory budget for each finalist and identify the specific capability a larger machine could enable.

Use the Phase 3 models and Phase 4 procedures. Begin with one resident model. Change one factor at a time where possible.

| Comparison | Hold fixed | Measure |
|---|---|---|
| Different quantizations of the same model | Task, template, context and reasoning | Wrong targets, factual errors, tool validity, memory and completion time |
| Smaller and larger models | Workflows, scoring and time budgets | Which difficult decisions improve and which regress |
| Longer inputs and cache sizes | Model, output budget and retrieval targets | Fresh prompt time, retained corrections, actual reuse and peak memory |
| Partial and full residency | Same weights and fixture | Extra waiting for expert weights, disk activity, pressure and swap changes |

Record file size, runtime-reported allocation, peak process footprint and system-wide wired and compressed memory separately. They overlap. Reserve headroom for ordinary applications and validate under desktop load. A successful load alone does not establish sustained usability.

Stop at the [resource limits](../../FINDINGS.md#resource-gates-for-new-comparisons). Record an untested configuration as a candidate for larger hardware. Do not infer its accuracy from parameter count, bit depth or file size.

**Output for Phase 6.** A table of measured configurations, peak demands, usable context, accuracy gains and time costs. Explain which larger-memory options remain hypotheses.
