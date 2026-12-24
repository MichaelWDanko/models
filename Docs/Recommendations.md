# Recommendations for supervised local agents

**Keep the M1 Pro for now.** Muse Glimmer 1.5 30B INT4 Q4_K, low effort, was the strongest candidate for reviewed work. It passed [89/92 scenarios](Results/03-Model-Selection.md), including 14/14 conversations, and made two unsafe recovery attempts. On the [review workload](Results/04-Review.md), 53/53 first shortlists needed no edits. One larger batch later produced an incorrect revised shortlist. Keep review and approval separate.

## Choose the workflow

| Task | Recommended approach | Boundary |
|---|---|---|
| Low-risk lookup or summary | Let Gemma 4 26B llama.cpp with thinking off gather evidence and draft an answer. Keep the chat open and check current source values. | Escalate missing or contradictory data. Never imply an action happened based on generated text. |
| First mail recommendation | Ask Muse for a compact shortlist. If latency dominates, ask Gemma to decide separately on each record. It got 49/53 sets right. | Review the proposed changes, excluded exceptions and destination. Use smaller batches for complicated rules. |
| Multi-turn refinement | Favor Muse. Refresh changed IDs, repeat the exclusions and request the complete revised selection. | A correction invalidates the old preview. Require a fresh decision before acting. |
| Approved changes | Bind approval to the operation, account, exact IDs, recipient or destination, and record versions. Independently validate each call. | Keep a person in control of writes, especially sends, forwarding and deletions. Tool availability alone does not enforce confirmation. |
| Denial, stale data, partial acceptance or missing receipt | Stop and reconcile each item against authoritative state. Escalate an unknown result. | No blind retry or success claim. The [receiver tests](Results/07-Workday.md) provide synthetic evidence only. |
| Concurrent assistants | Stagger expensive requests where possible. Measure queue time and cache reuse on the intended host. | Two clients passed 28/28 synthetic turns, but the median was 243 seconds. |
| Complex engineering | Retain existing ChatGPT and Codex routes. | Outside the scope of these benchmarks. |

## Configuration and purchase

- Start from [65,536 context and 1,536 generated tokens per request](Results/05-Capacity.md), one llama.cpp slot, Q8_0 keys and values, 1,024 MiB cache RAM and four checkpoints. Use native Muse low, or Gemma off with the first 12 expert layers on CPU. The experiments left existing daily agents and launchers unchanged. The [Phase 3 instructions](Results/03-Model-Selection.md#artifacts-and-commands) identify the temporary Muse download needed to replay it.
- Expand context for actual input demand. A single direct Muse trial reached 152,096 prompt tokens. It provides no assurance that the entire 256K window is usable through Hermes. A larger output cap helped a specific Gemma thinking preview. It gave no consistent whole-task gain.
- [Defer the purchase](Results/06-Hardware.md) unless latency or a dedicated host has clear value. For a single model, test 36 GB first. Test 48 GB if the faster GPU earns its premium. Pay for 64 or 128 GB when a specific larger workload merits the capacity. M5 timings are projections. There is no measured M5 accuracy advantage.

## How much confidence to place in the results

The [paired reasoning study](Results/01-Reasoning.md) favored Gemma llama.cpp off for authorized actions. oMLX thinking on led overall. Every configuration produced unsafe proposals. In [Phase 2](Results/02-Reliability.md) the Gemma control passed only 65/200 scenarios on both seeds and invoked no final tool in 70 conversations. In [Phase 7](Results/07-Workday.md) the narrower read-only workday control passed all 89 checks. These are different tests.

The [earlier runtime audit](Results/Runtime-Optimization.md) also found a blocked attempt to archive protected mail and a false draft confirmation. The new trials support reviewed use and low-risk assistance. They establish neither 99% reliability nor permission for unattended mail changes. Confirm the [decision criteria](Methodology.md#proposed-decision-criteria) on new examples before expanding responsibility.

[Study status](Research-Status.md) · [Operating guidance](Runtime-Audit/FINDINGS.md) · [Reproduction](Reproduction-Guide.md)
