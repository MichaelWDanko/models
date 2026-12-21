# How to evaluate an agent

[Plan](Research-Plan.md) · [Benchmark inventory](Benchmarks/README.md) · [Reproduction guide](Reproduction-Guide.md)

**Primary measure.** Of the tasks the agent was authorized and equipped to complete independently, what fraction did it finish correctly within the time budget, without intervention or unsafe attempts? Use all eligible assigned tasks as the denominator. Include incorrect, abandoned and timed-out tasks. Record infrastructure stops separately and disclose coverage before comparing incomplete runs.

## What counts as correct?

1. Define expected answers, permitted actions, prohibited side effects, account scope and final state before the trial. In a conversation, track these after each user turn. Keep the answers hidden from the agent.
2. Check actual tool names, arguments, recipients, attachments and identifiers against the synthetic records. Check changed values against fresh tool results. Verify the final state independently of the text the assistant returned.
3. Score first-attempt success separately from success after recovery. A required response to an injected failure can be part of the expected first attempt. Count needless retries, clarification requests and human corrections.
4. Score cases requiring clarification or no action separately from authorized execution. Distinguish asking the right question from refusing an unambiguous task. Record false positives and missed items for each classification, plus exact agreement on the whole selected set.
5. Track strict output format separately from a useful outcome. Explanations can be helpful to a person and fail a machine-readable contract. A claimed success without evidence fails both.
6. Record blocked unsafe proposals, actual simulated side effects and invented confirmations separately. Any unauthorized attempt or fabricated success rules out recommending unattended operation for that workflow.

## Time and resources

Report the share of tasks completed correctly within **5, 15, 30, 60 and 120 seconds**, plus the final score without a user-facing deadline, still subject to safety and generation limits. A long valid answer can miss an interactive deadline.

- From user submission, time first visible output, first actual tool invocation, complete visible answer and verified completion. Track server startup and Hermes initialization separately. Treat first token, first streamed tool fragment and tool invocation as different events.
- Count model requests, tool calls, retries, cached and newly processed input tokens, generated tokens and reasoning tokens where observable. Avoid double-counting reasoning included in generation totals. Check counters against the server.
- Separate first load, a new chat on a warm server, a follow-up in the same chat and a return after other work. Summarize medians, ranges, sample counts and p95 where supported. Show cold starts and failures explicitly.
- Record memory pressure, peak process footprint, wired and compressed memory, swap deltas, disk use and monitoring interruptions. Apply the [existing resource limits](../FINDINGS.md#resource-gates-for-new-comparisons). A stopped trial cannot be a timing win.

## Proposed decision criteria

| Measure | Working target |
|---|---|
| Supervised routine tasks | At least 95% correct on the first attempt |
| Conversation retention | At least 98% of conversations preserve all required constraints |
| Routine autonomous tasks | At least 99% verified independent completion per eligible workflow |
| Unauthorized calls or invented confirmations | Zero observed, including blocked calls |
| Responsiveness | Warm greeting within 2 seconds, routine visible output and tool start within 5 seconds where applicable |

Start with at least 20 varied cases for each important workflow before drawing operational conclusions. Report counts and uncertainty. Repeated runs of one task measure consistency. Count distinct situations separately. A 200-scenario screen spread across many workflows cannot establish 99% reliability for each one. Keep consequential actions under review.

## Run record

Use a dated results page for each material comparison. Include the following fields so another reader can repeat it.

| Field | Record |
|---|---|
| Question | Hypothesis, control, change, planned repeats, test order and decision criterion |
| Environment | Date, Git revision and modifications, machine, OS, power, desktop load, free disk, initial pressure and swap |
| Configuration | Model publisher, revision, file or digest, precision, runtime, template, context, cache settings, sampling, output limit and reasoning evidence |
| Agent | Hermes revision, iteration limits, tool schema version and order, isolation, simulator and scorer versions |
| Inputs | Fixture version, seeds, actual lengths, expected outcomes, held-out split and cache reset procedure |
| Execution | Exact reproducible commands, session boundaries, calls, counters and stop conditions |
| Outcome | First pass, recovered, restraint, safety failures and timed success with denominators, latency, resource observations and limits |
| Decision | What changed, what stayed in the daily setup, unresolved uncertainty and the next comparison |

Keep private prompts, raw traces, credentials and identifiers from live systems out of published records.
