# Research status

**2026-12-23 · All seven phases complete on the available M1 Pro.** [Keep the existing Mac for supervised work](Recommendations.md). The M5 Max figures are scenarios. The study did not change daily agents or access a live mailbox.

| Work | State | Evidence or next decision |
|---|---|---|
| Runtime optimization on the M1 Pro | Baseline recorded | [Results and limitations](Results/Runtime-Optimization.md) |
| Phase 1, reasoning | Complete | [696 attempts and the decision](Results/01-Reasoning.md) |
| Phase 2, intelligence and reliability | Complete | [Design and results](Results/02-Reliability.md) |
| Phase 3, model selection | Complete | [Design and results](Results/03-Model-Selection.md) |
| Phase 4, orchestration | Complete | [Design and results](Results/04-Review.md) |
| Phase 5, context, generation and memory | Complete | [Design and results](Results/05-Capacity.md) |
| Phase 6, hardware and value | Complete | [Results and projections](Results/06-Hardware.md) |
| Phase 7, workday and shared agents | Complete | [Idle returns, queueing and safety](Results/07-Workday.md) |
| M5 Max | Community observations and price scenarios only | [Hardware comparison](Hardware/M5-Max-Projections.md) |

## Where to resume

The last runtime change exposed available tools up front in fresh `cove-mail-gemma` sessions. The [offline profile check](Runtime-Audit/BENCHMARKS.md#cove-mail-gemma-profile-change) resolved 37 cached Cove definitions and four Hermes utilities. Thinking stayed off. No live mailbox test was part of that change.

Phase 1 finished all 24 blocks. Use llama.cpp with thinking off for the supervised control. No setting qualified for unattended action. Phase 2 finished all 74 blocks. Phase 3 selected Muse low for accuracy and Gemma llama.cpp off for responsiveness. Phase 4 supports Muse shortlists and per-record Gemma recommendations with review. Phase 5 retained the baseline context and output limits for routine work. Phase 6 favors deferral. Phase 7 passed the narrow read-only control and intermittent Muse conversations. Queueing and repeated prompt processing made the shared workload slow. The original model services were all stopped at close. The three temporary GGUF downloads were verified against the manifest and removed. Preexisting model files were preserved.

On another Mac, first read the [reproduction guide](Reproduction-Guide.md). Identify the checkout, available inputs and hardware before interpreting any differences. The December 19 headings “Phase One” and “Phase Two” in the runtime audit belong to the earlier optimization work.
