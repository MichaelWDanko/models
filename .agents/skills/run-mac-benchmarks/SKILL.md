---
name: run-mac-benchmarks
description: Guide someone through this repository's Apple silicon cache test or Phase 3 synthetic agent benchmark. Use for checking readiness, getting exact dependencies, running one workload, or resuming an interrupted screen.
---

Work from the checkout root. Read [Run benchmarks](../../../Docs/Run-Benchmarks.md) and the repository's AGENTS.md. Use the same `./benchmark` commands contributors run in Terminal.

1. Identify the question. Choose `cache` for prompt reuse. Choose `muse` or `oss-low` for decisions across conversations. Explain the separate tool catalog before any agent setup. Treat `oss-medium` as experimental. A request to explain or check readiness ends before installation or inference.
2. Run `./benchmark self-test` and `./benchmark check WORKLOAD`. For an agent run, supply the contributor's approved `--catalog PATH` outside the repo. Never read personal profiles for the catalog. If unavailable, explain what is missing and offer the independent cache test.
3. Report the Mac's chip, core counts, unified memory, required downloads and any failed checks. Inspect existing services before inference. Leave existing processes, profiles, models and caches intact. Within the user's authorization, use `./benchmark setup WORKLOAD` for missing software and `./benchmark fetch WORKLOAD` for missing weights. Prefer verified existing files. Repeat the check with the same flags.
4. When asked to run, use `./benchmark run WORKLOAD` with the checked flags. Run one model at a time on AC. Only use synthetic inputs. Leave isolation, scoring and pressure checks in place. Stop for host issues. Confirm the owned listener closed. For a short agent trial add `--first-block`. Resume with the printed ID and matching settings, never by editing records.
5. Explain what finished, any limits and the local preview command. Compare the matching workload only. Incomplete runs have no public score. Use `$share-benchmark-results` for review. No upload, issue, commit or publication is implied by a run.
