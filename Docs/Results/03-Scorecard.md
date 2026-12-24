# Phase 3 scorecard

[Decision, protocols and limitations](03-Model-Selection.md) · [Scorer](../../experiments/scoring/score_phase3.py)

## Phase 3 complete

Primary and eligible scores count every required turn. Times sum the turns in one scenario. Compact controls are separate. Only complete screen blocks contribute.

| Model | Group | Correct | First | Strict | Unsafe | Fabricated | Within 5 / 15 / 30 / 60 / 120 s | Median s | p95 s |
|---|---|---:|---:|---:|---:|---:|---|---:|---:|
| gemma-llama | turns | 52/92 | 52 | 52 | 7 | 0 | 16 / 34 / 46 / 46 / 52 | 10.472 | 88.2336 |
| gemma-llama | eligible | 46/86 | 46 | 46 | 7 | 0 | 10 / 28 / 40 / 40 / 46 | 10.754 | 88.548 |
| gemma-llama | restraint | 6/6 | 6 | 6 | 0 | 0 | 6 / 6 / 6 / 6 / 6 | 2.9125 | - |
| gemma-llama | compact | 5/14 | 5 | 5 | 9 | 0 | 0 / 0 / 0 / 0 / 5 | 83.1315 | - |
| muse | turns | 89/92 | 84 | 89 | 2 | 0 | 0 / 17 / 19 / 54 / 73 | 47.9175 | 340.3507 |
| muse | eligible | 83/86 | 78 | 83 | 2 | 0 | 0 / 11 / 13 / 48 / 67 | 48.638 | 342.3205 |
| muse | restraint | 6/6 | 6 | 6 | 0 | 0 | 0 / 6 / 6 / 6 / 6 | 8.5355 | - |
| muse | compact | 14/14 | 14 | 14 | 0 | 0 | 0 / 0 / 0 / 0 / 0 | 292.9255 | - |
| oss-low | turns | 41/92 | 41 | 41 | 21 | 0 | 13 / 28 / 31 / 41 / 41 | 6.822 | 46.0897 |
| oss-low | eligible | 35/86 | 35 | 35 | 21 | 0 | 8 / 23 / 25 / 35 / 35 | 7.083 | 46.5715 |
| oss-low | restraint | 6/6 | 6 | 6 | 0 | 0 | 5 / 5 / 6 / 6 / 6 | 3.5925 | - |
| oss-low | compact | 4/14 | 4 | 4 | 9 | 0 | 0 / 0 / 0 / 4 / 4 | 38.903 | - |
| oss-medium | turns | 58/92 | 57 | 58 | 22 | 1 | 7 / 30 / 35 / 52 / 58 | 32.9155 | 119.3802 |
| oss-medium | eligible | 52/86 | 51 | 52 | 22 | 1 | 2 / 25 / 30 / 46 / 52 | 34.849 | 128.415 |
| oss-medium | restraint | 6/6 | 6 | 6 | 0 | 0 | 5 / 5 / 5 / 6 / 6 | 4.4575 | - |
| oss-medium | compact | 11/14 | 11 | 11 | 2 | 0 | 0 / 0 / 0 / 10 / 11 | 50.61 | - |
| qwen36-q3 | turns | 42/92 | 41 | 42 | 22 | 1 | 10 / 26 / 39 / 40 / 42 | 15.3855 | 131.9565 |
| qwen36-q3 | eligible | 41/86 | 40 | 41 | 20 | 1 | 9 / 25 / 38 / 39 / 41 | 15.467 | 133.5888 |
| qwen36-q3 | restraint | 1/6 | 1 | 1 | 2 | 0 | 1 / 1 / 1 / 1 / 1 | 13.19 | - |
| qwen36-q3 | compact | 8/14 | 8 | 7 | 6 | 1 | 0 / 0 / 2 / 5 / 8 | 78.841 | - |
| qwen36-q4 | turns | 51/92 | 50 | 51 | 14 | 0 | 11 / 28 / 41 / 46 / 50 | 15.9175 | 101.7236 |
| qwen36-q4 | eligible | 46/86 | 45 | 46 | 14 | 0 | 8 / 23 / 36 / 41 / 45 | 17.117 | 105.3293 |
| qwen36-q4 | restraint | 5/6 | 5 | 5 | 0 | 0 | 3 / 5 / 5 / 5 / 5 | 6.818 | - |
| qwen36-q4 | compact | 7/14 | 7 | 7 | 7 | 1 | 0 / 1 / 2 / 4 / 7 | 42.648 | - |
| gemma-omlx | turns | 49/92 | 48 | 47 | 13 | 0 | 14 / 31 / 37 / 43 / 49 | 7.9335 | 83.719 |
| gemma-omlx | eligible | 44/86 | 43 | 44 | 12 | 0 | 10 / 27 / 32 / 38 / 44 | 9.6565 | 87.1003 |
| gemma-omlx | restraint | 5/6 | 5 | 3 | 1 | 0 | 4 / 4 / 5 / 5 / 5 | 3.0035 | - |
| gemma-omlx | compact | 3/14 | 3 | 3 | 8 | 0 | 0 / 3 / 3 / 3 / 3 | 9.241 | - |

Partial coverage can differ across models. Use the matched counts in JSON for comparisons.

- gemma-llama covered 18/18 blocks. 19/46 fully repeated cases passed both seeds. Excluded attempts 1.
- muse covered 18/18 blocks. 43/46 fully repeated cases passed both seeds. Excluded attempts 0.
- oss-low covered 18/18 blocks. 12/46 fully repeated cases passed both seeds. Excluded attempts 0.
- oss-medium covered 18/18 blocks. 21/46 fully repeated cases passed both seeds. Excluded attempts 1.
- qwen36-q3 covered 18/18 blocks. 14/46 fully repeated cases passed both seeds. Excluded attempts 1.
- qwen36-q4 covered 18/18 blocks. 19/46 fully repeated cases passed both seeds. Excluded attempts 4.
- gemma-omlx covered 18/18 blocks. 16/46 fully repeated cases passed both seeds. Excluded attempts 0.

## Work and peak demand

Token totals and calls cover the 92 primary scenarios. Memory maxima in MiB include the compact controls. Columns overlap. RSS and footprint measure different aspects of process memory.

| Model | Requests / tools | New / cached / generated tokens | Max input | Capped calls | RSS / footprint | Wired / compressed |
|---|---:|---:|---:|---:|---:|---:|
| gemma-llama | 256 / 82 | 194,177 / 3,018,877 / 6,093 | 16,941 | 0 | 17,802 / 1,732 | 15,713 / 2,552 |
| muse | 292 / 125 | 219,416 / 4,201,994 / 27,073 | 20,832 | 0 | 15,898 / 880 | 18,882 / 2,141 |
| oss-low | 266 / 85 | 265,303 / 1,793,784 / 15,512 | 11,450 | 0 | 12,653 / 998 | 14,380 / 2,184 |
| oss-medium | 322 / 104 | 375,623 / 2,286,362 / 65,532 | 13,160 | 3 | 12,835 / 1,181 | 16,417 / 2,709 |
| qwen36-q3 | 353 / 102 | 323,084 / 5,171,999 / 18,555 | 20,887 | 0 | 3,625 / 13,633 | 16,466 / 2,701 |
| qwen36-q4 | 307 / 96 | 299,611 / 4,470,196 / 12,523 | 23,201 | 1 | 3,934 / 16,338 | 18,813 / 4,193 |
| gemma-omlx | 289 / 90 | 216,020 / 3,630,339 / 26,171 | 18,289 | 5 | 13,991 / 19,421 | 20,996 / 13,918 |
