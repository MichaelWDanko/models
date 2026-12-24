# Interactive research report

[Read the published report](https://models.michaelwdanko.com/). The report is a static snapshot. It makes no model requests and needs no service, analytics, API keys or build step. The [Pages workflow](../.github/workflows/pages.yml) publishes only the contents of `site/` from `main`. Use relative asset paths. GitHub Pages settings hold the custom domain, and the Namecheap CNAME for `models` points to `michaelwdanko.github.io`.

## Preview and verify

From the project root, start a loopback preview.

```sh
python3 -B -m http.server 18647 --bind 127.0.0.1 --directory site
```

Open [the local report](http://127.0.0.1:18647/) or run the browser checks in a second terminal. With Playwright, matching Chromium and WebKit installed, the checks cover all six pages, links from the original single-page report, rankings, deadlines, all seven phases, the conclusion, hardware projections, token counts and mobile navigation. For an isolated installation, use a temporary directory.

```sh
qa=$(mktemp -d)
npm install --prefix "$qa" --ignore-scripts playwright@1.63.0
"$qa/node_modules/.bin/playwright" install chromium webkit
NODE_PATH="$qa/node_modules" node site-tools/check.cjs
```

Pass the published URL ending in `/` as the first argument to test a deployment. Emulated widths and touch input do not replace verification on physical devices.

## Update the evidence

- Review the seven chapter summaries in `site/chapters.js` against the study’s phase reports. Keep measured results separate from hardware scenarios. Keep the overview in `site/index.html`, the methodology in `site/methodology/index.html`, the Phase 5 output comparison in `site/research/phases.js` and the conclusion in `site/conclusion/index.html` in sync. The shared navigation lives in `site/report.js`.
- Check `site/metrics.js` against the Phase 3 primary scorecard and Phase 6 hardware calculations. The 92 trials repeat 46 situations. The review comparison uses a separate denominator of 53.
- The report extends the original shared 40-core estimate with separate [Pie llama.cpp rates](https://pie-project.org/benchmarks/models/muse) for Muse-Glimmer-30B. Use 465 input and 28 output tokens per second for 64 GB, and 541 and 29.4 for 128 GB. Scale the 64 GB rates by 460/614 for 36 GB. For each request, divide fresh input and generated output by their respective rates. Sum by trial, including retries and measured time outside model calls, and round to milliseconds before computing medians and deadlines. Keep the original outcomes and cache hits. The half-rate and no-cache examples use the 64 GB baseline.
- The public `site/usage.js` contains local benchmark aggregates only. On the original study machine, `python3 -B site-tools/token_totals.py` validates them against the completed local blocks and workday control. Use `--root` to select another copy of those study directories and `--write` to regenerate the file after verification. The raw records are deliberately outside the repository.
- The overview and methodology share `site/usage-totals.js`. Add the local benchmark total to Codex usage from planning through the final research response. The Codex figures come from the December 23 usage snapshot for the main conversation and 17 subagents, excluding side conversations and website work. Count cached input on each request in both sources. The 48-hour run is part of the Codex total. Its figures come from usage recorded between goal creation and completion, including a returning subagent. The separate goal counter omits cached input and that subagent. Round only the combined total to one decimal place in millions.
- The fonts are the Latin variable faces from Fontsource DM Sans and Newsreader. Keep their SIL Open Font License files with the fonts.

## Publish an approved update

Pushing changes under `site/` to `main` publishes them automatically. Review the site changes and confirm publication is approved before pushing. Changes elsewhere alone do not trigger a deployment. Leave **Settings → Pages → Source** set to **GitHub Actions**.

```sh
git push origin main
gh run list --workflow pages.yml --branch main --commit "$(git rev-parse main)"
```

Wait for the [workflow run](https://github.com/MichaelWDanko/models/actions/workflows/pages.yml) for that commit to succeed, then verify the [live site](https://models.michaelwdanko.com/) and a direct link such as [Phase 5](https://models.michaelwdanko.com/research/#phase-5). To republish the current `main` without a file change, use **Actions → Publish research report → Run workflow** and select `main`.
