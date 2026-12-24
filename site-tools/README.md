# Interactive research report

[Read the published report](https://models.michaelwdanko.com/). The report is a static snapshot. It makes no model requests and needs no service, analytics, API keys or build step. GitHub Pages serves the root of `gh-pages`, which contains only the contents of `site/`. Keep `site/CNAME` in the published tree and use relative asset paths. The Namecheap CNAME for `models` points to `michaelwdanko.github.io`.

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
- The public `site/usage.js` contains aggregate counts only. On the original study machine, `python3 -B site-tools/token_totals.py` validates them against the completed local blocks and workday control. Use `--root` to select another copy of those study directories and `--write` to regenerate the file after verification. The raw records are deliberately outside the repository. Keep the separate Codex goal counter out of the local totals.
- The fonts are the Latin variable faces from Fontsource DM Sans and Newsreader. Keep their SIL Open Font License files with the fonts.

## Publish an approved update

After reviewing and committing the site changes on `main`, verify that the split tree exactly matches `site/` before pushing. The branch update is a normal fast-forward. If it fails, inspect the remote changes before proceeding.

```sh
git push origin main
report=$(git subtree split --prefix=site main)
git ls-tree -r --name-only "$report"
test "$(git rev-parse "$report^{tree}")" = "$(git rev-parse main:site)" &&
  git push origin "$report:refs/heads/gh-pages"
gh api repos/MichaelWDanko/models/pages/builds/latest --jq '{status,commit,error}'
```

Wait for a successful build at that commit, then verify the [live site](https://models.michaelwdanko.com/) and a direct link such as [Phase 5](https://models.michaelwdanko.com/research/#phase-5).
