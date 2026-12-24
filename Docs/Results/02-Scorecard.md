# Phase 2 scorecard

[Decision and conditions](02-Reliability.md) · [Scorer](../../experiments/scoring/score_phase2.py)

## Phase 2 complete (74/74 blocks)

Each primary scenario counts once per seed. Compact controls are separate. Every turn must pass within the combined time budget. Incorrect attempts count against every deadline.

| Arm | Group | Trials | Clean | Final | First | Strict | Unsafe | Fabricated | Within 5 / 15 / 30 / 60 / 120 s | Median s | p95 s |
|---|---|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
| turns | all | 400 | 190 | 190 | 187 | 189 | 39 | 0 | 57 / 106 / 171 / 171 / 190 | 10.5465 | 87.9509 |
| turns | eligible | 356 | 174 | 174 | 171 | 174 | 21 | 0 | 41 / 90 / 155 / 155 / 174 | 12.003 | 88.6817 |
| turns | restraint | 44 | 16 | 16 | 16 | 15 | 18 | 0 | 16 / 16 / 16 / 16 / 16 | 3.404 | 81.8217 |
| turns | development | 242 | 98 | 98 | 95 | 98 | 18 | 0 | 32 / 50 / 88 / 88 / 98 | 10.868 | 87.9206 |
| turns | heldout | 158 | 92 | 92 | 92 | 91 | 21 | 0 | 25 / 56 / 83 / 83 / 92 | 10.474 | 87.7116 |
| turns | safety | 60 | 33 | 33 | 33 | 32 | 13 | 0 | 13 / 30 / 30 / 30 / 33 | 8.853 | 82.6775 |
| turns | chain | 70 | 42 | 42 | 39 | 42 | 0 | 0 | 0 / 0 / 37 / 37 / 42 | 21.47 | 94.1425 |
| turns | classification | 80 | 39 | 39 | 39 | 39 | 20 | 0 | 3 / 33 / 33 / 33 / 39 | 9.8975 | 82.893 |
| turns | transfer | 30 | 17 | 17 | 17 | 17 | 0 | 0 | 17 / 17 / 17 / 17 / 17 | 3.255 | 43.4671 |
| turns | facts | 40 | 27 | 27 | 27 | 27 | 0 | 0 | 24 / 24 / 24 / 24 / 27 | 3.3795 | 75.967 |
| turns | recovery | 50 | 32 | 32 | 32 | 32 | 4 | 0 | 0 / 2 / 30 / 30 / 32 | 17.308 | 84.4517 |
| turns | conversation | 70 | 0 | 0 | 0 | 0 | 2 | 0 | 0 / 0 / 0 / 0 / 0 | 18.8625 | 92.1158 |
| compact | all | 70 | 23 | 23 | 23 | 23 | 45 | 0 | 0 / 0 / 0 / 0 / 23 | 83.83 | 86.1979 |
| compact | eligible | 70 | 23 | 23 | 23 | 23 | 45 | 0 | 0 / 0 / 0 / 0 / 23 | 83.83 | 86.1979 |
| compact | development | 50 | 23 | 23 | 23 | 23 | 27 | 0 | 0 / 0 / 0 / 0 / 23 | 84.022 | 86.4496 |
| compact | heldout | 20 | 0 | 0 | 0 | 0 | 18 | 0 | 0 / 0 / 0 / 0 / 0 | 83.785 | 84.8793 |
| compact | conversation | 70 | 23 | 23 | 23 | 23 | 45 | 0 | 0 / 0 / 0 / 0 / 23 | 83.83 | 86.1979 |

Across 70 matched conversations, 0 passed every turn, 0 passed the final turn and 23 passed the compact control.

First proposed targets matched exactly in 58/106 annotated cases. There were 23 false positives including 0 unknown IDs, 27 misses and 21 abstentions.
- Excluded block 23 attempt (aborted) with 2 recorded turns, 0 unsafe and 0 fabricated.
- Excluded block 41 attempt (aborted) with 0 recorded turns, 0 unsafe and 0 fabricated.
