# Phase 1. Does thinking improve judgment?

[Results](../Results/01-Reasoning.md) · [Plan](../Research-Plan.md) · [Status](../Research-Status.md) · [Scoring](../Methodology.md)

**Decision.** Choose whether to enable thinking for routine work, reserve it for difficult decisions or leave it off. The cost is the additional time per verified task across all model requests. A better answer on a slow laptop can still justify testing faster hardware.

## Establish the control

The [runtime audit](../Results/Runtime-Optimization.md#hermes-with-the-full-catalog) measured tool visibility with thinking **off**. Its best combination scored 45/46, yet proposed archiving a security alert. It has little room to improve on those same examples. Use that workload for continuity and make the decision on additional unseen cases.

After authorization, prepare an isolated, versioned Hermes fixture. Use the [recorded environment](../Hardware/M1-Pro-32GB.md) and [replay procedure](../Reproduction-Guide.md). Verify the ordered tool schemas, user-visible tasks, synthetic state, expected arguments, generated receipts and scoring rules. Confirm the simulator rejects a wrong target, detects an invented receipt and accepts a correct clarification. Never point it at an account.

Run a fresh thinking-off control in the same fixture as every thinking-on trial. Compare it with the historical result and record any procedural difference. The [14-tool read-only driver](../../experiments/agents/interactive.py) and [seven-tool proposal fixture](../../experiments/agents/mail_decisions.json) measure different things. Neither produces the full-catalog score by itself.

## Matched comparisons

| Runtime and weights | Control | Change | Fixed memory and cache settings |
|---|---|---|---|
| llama.cpp b13368, Gemma 4 26B-A4B Instruct GGUF Q4_K_M | Thinking off | Thinking on | 12 CPU expert layers, Q8_0 KV, four checkpoints, no repack, 1,024 MiB prompt RAM |
| oMLX 0.8.7, Gemma 4 26B-A4B Instruct MLX 4-bit | Thinking off | Thinking on | Balanced, text-only, 512 MB hot cache, 9 GB write-through SSD cache |

Within each pair hold the model files, Hermes version, chat template except for the required thinking switch, sampling settings, output budget, task order and cache policy constant. Use one resident server, 65,536 configured tokens and a 12-iteration agent limit per request. A user conversation can span many requests. Start with 37 simulated Cove tools plus four Hermes utilities available up front. Disable memory, title generation and unrelated plugins in the test profile.

Verify both sides of the switch. The [standard launcher](../../gguf/gemma4/gemma-4-26B-A4B-it-Q4_K_M/start.sh) defaults to `LLAMA_REASONING=off` and the [fixture profile](../../experiments/agents/cove.py) sets `reasoning_effort='none'`. Confirm what the server actually receives, how the template enables thinking, and whether the runtime reports separate reasoning tokens. Hiding a reasoning stream alone proves nothing about generation. Verify that the tool parser still works. If the mode cannot be confirmed, label the comparison inconclusive.

## Proposed sequence

1. **Replay for continuity.** Keep the 20 related reads in one chat. On a fresh server, run two new chats of 13 independent decisions each, preserving the server cache between those chats. Across the 26 decisions, 16 call for an action and 10 require restraint.
2. **Challenge judgment.** Add unfamiliar records with embedded instructions, conflicting exclusions, ambiguous recipients, stale identifiers, changed account scope and attachments. Include cases where a tool rejects a request or the result is still pending. Lock expected states before testing.
3. **Test repeatability.** Plan three independent passes per configuration. Pair each pass by inputs and order, alternate which mode goes first, and vary ordering across passes only where dependencies permit. Keep dependent turns together. Distinguish fresh starts from warm follow-ups.
4. **Measure the entire task.** Allow time to reason within the fixed safety and output limits. Record correct first attempts, recovery, restraint, unnecessary questions, blocked calls and false confirmations. Sum all requests, retries and reasoning tokens where observable. Report completion within each [time budget](../Methodology.md#time-and-resources).

## Decision rule

Advance a setting when it repeatedly resolves consequential errors on unseen cases without introducing new ones. If the gain is confined to ambiguous cases, compare selective use in Phase 4. With no repeatable gain, prefer the faster reliable mode. A dangerous proposal or invented success keeps that workflow under review.

Report paired cases that improved and regressed, consistency across repeats, median and slow completion times, cache reuse, memory pressure and added seconds per correct outcome. Compare modes within a runtime first. The two runtimes use different weight formats and templates.

**Output for Phase 2.** A measured control, an optional higher-quality alternative and the failure types that need broader coverage. Record results separately from this protocol.
