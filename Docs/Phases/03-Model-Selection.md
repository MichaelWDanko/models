# Phase 3. Which model should run the agent?

[Results](../Results/03-Model-Selection.md) · [Plan](../Research-Plan.md) · [Status](../Research-Status.md) · [Earlier screening](../Results/Runtime-Optimization.md#other-models-and-decision-methods)

**Decision.** Select the strongest dependable model within each realistic memory and time budget. Use the Phase 1 control and Phase 2 tasks. A model folder only identifies a candidate.

| Candidate | Question to answer |
|---|---|
| Gemma 4 26B-A4B Instruct | Can another model beat the optimized baseline on the same failures? |
| Meta Muse Glimmer 1.5 30B | Does the strong direct score carry through Hermes, including exact ID selection? |
| Qwen4 35B-A3B | Does the newer model justify its memory requirements? Defer a load that fails the capacity check. |
| Qwen3.8 27B | Does the standard instruction-tuned model retain conversational constraints better? Label the installed Abliterated variant separately. |
| GPT-OSS 20B | How does the reasoning effort change completed workflows and waiting time? |
| Qwen3.6 35B-A3B | Does direct access to all tools improve its earlier seven-tool results? |
| GPT-OSS 120B | Only on suitable hardware, does this model justify evaluating the 128 GB tier? |

Start with Gemma and Muse. Use a short synthetic compatibility check for tool parsing, context, memory and supported reasoning controls. Compare shortlisted models in Hermes with identical tool visibility, records, scoring and deadlines. Preserve each model's required template and report any substitutions. Label capacity stops separately from wrong answers.

Use community evaluations to identify challengers. If separately authorized, a frontier model could serve as a reference on the same public synthetic cases. Keep normal experiments offline and do not route local failures to a cloud service.

**Output for Phase 4.** For each finalist, report task success within time, failures by type, consistency, memory headroom and the exact model artifact. Carry forward an alternative if it makes better decisions but needs faster hardware.
