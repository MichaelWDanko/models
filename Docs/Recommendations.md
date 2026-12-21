# What the runtime audit supports

**Keep the existing M1 Pro for supervised use.** The best tested configuration for the combined mail workload was Gemma 4 26B-A4B Q4_K_M on llama.cpp with available tools presented at the start of the chat. Keep thinking off as the measured control. Its effect on judgment remains an open question.

| Use | Current recommendation | Evidence that could change it |
|---|---|---|
| Repeated lookups and short document follow-ups | Stay in the same session and verify that the agent fetched current values. | Repeated fresh-chat trials showing equivalent latency and correctness |
| New sessions and long document intake | Budget separately for startup and reading new material. Keep oMLX as a candidate for repeated openings. | Consistent action reliability alongside its observed cache advantage |
| Classification and proposed changes | Review the selected records and exceptions before allowing any consequential action. | Unseen cases with independent checks of scope, exact targets and resulting state |
| Sending, forwarding or destructive operations | Keep human review. Exposing tools directly provides no automatic approval prompt. | Workflow-specific evidence of reliable restraint and a separately authorized deployment decision |
| Complex engineering | Retain the existing ChatGPT and Codex routes. | A separate engineering evaluation, outside this study |

The [runtime results](Results/Runtime-Optimization.md) include both a blocked attempt to archive protected mail and a false draft confirmation on another configuration. A single aggregate score hides these failures. No tested setup qualifies for unrestricted unattended mailbox management.

Consider a [Mac Studio](Hardware/M5-Max-Projections.md) if the preferred agent is accurate but too slow, needs more working memory or must be available independently of the laptop. A hardware upgrade alone has no measured effect on the agent's judgment here.

[Operating guidance](../FINDINGS.md) · [What to test next](Research-Plan.md)
