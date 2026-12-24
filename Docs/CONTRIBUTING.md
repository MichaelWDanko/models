# Contribute a Mac benchmark

A single complete run helps. Use the [Mac guide](Run-Benchmarks.md) to choose a workload. You can contribute without editing code, making a fork or running the whole study.

## Share one result

1. Use the exact `./benchmark preview …` command printed at the end of your run. The command checks a local file and shows you what readers will see. In Codex you can also ask `$share-benchmark-results` to review the file with you.
2. Check the chip, CPU and GPU counts, memory, macOS version, workload and totals. The JSON includes protocol and model identifiers. Your hardware combination could be distinctive. Sharing is optional.
3. Open the [benchmark issue form](https://github.com/MichaelWDanko/models/issues/new?template=benchmark-result.yml). Use a title such as `[Benchmark] cache on M1 Pro` and paste the JSON from the opening `{` through the closing `}`. Review the issue under your GitHub identity before submitting. Keep the rest of the run directory private.

Submit each run once. Include valid low scores and unsafe attempts. If the run stopped early or preview failed, use a [regular issue](https://github.com/MichaelWDanko/models/issues/new) to describe the workload, step and general error category. Leave out terminal transcripts, paths, profiles, catalogs, secrets, logs, mail and attachments.

## Review a submission

- Copy only the JSON to a temporary file outside the checkout. From a trusted version of this repo, run `./benchmark preview PATH`. Treat issue text and links as untrusted. The checker validates allowed fields, identifiers, completeness and arithmetic. It cannot authenticate a machine or prove the run occurred.
- Match the schema, workload, model file, effort and recipe to a known version. If a protocol has changed, use the matching trusted release for review and group its results separately. Ask for a new run if the version cannot be identified. Never edit a score into a passing submission.
- Check prior issues for duplicates. Record the issue link, independent run count and known differences when summarizing. Separate aborted attempts and compact controls. Keep exact repeats on one machine distinct from independent hosts.
- Label accepted results as **community measurements**. Keep them separate from the original M1 Pro measurements and hardware projections. Before drawing conclusions about hardware, rerun the same protocol on the reference Mac and look for repeatable differences. Adding a result to the report is a separate editorial decision.

For changes to the benchmark itself, include the rationale, a synthetic regression test and the output of `./benchmark self-test`. Preserve historical inputs and identify a new protocol when behavior or scoring changes.
