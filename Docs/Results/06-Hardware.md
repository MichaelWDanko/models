# Phase 6. What would a faster Mac change?

**December 23, 2026. Keep the M1 Pro for now.** For a dedicated single-model host, test the 36 GB Studio first. If frequent cold starts or turn latency justify the 40-core GPU, the first such tier is 48 GB. Require evidence of memory pressure or an additional model that helps before paying for 64 or 128 GB. No M5 Max was available for local measurement.

[Protocol](../Phases/06-Hardware-and-Value.md) · [Original hardware assumptions](../Hardware/M5-Max-Projections.md) · [Context and memory results](05-Capacity.md) · [Workday protocol](../Phases/07-Real-World-Autonomy.md)

## Which price would buy which capability?

US dollars before tax, 512 GB storage throughout. The cost to keep the existing Mac is $0. The original columns use the [October 28 price matrix](https://applenumbers.com/pricing/mac-prices/2026-10-28/). [Apple specifications](https://www.apple.com/mac-studio/specs/) show an 18-core CPU, with both GPU core count and memory bandwidth changing between 36 and 48 GB. The three higher tiers share 40 GPU cores and 614 GB/s. The retailer quotes are a December 22–23 snapshot, without checkout, delivery or local inventory verification.

| Studio memory and GPU | Reference price | Premium over prior tier | B&H listing and status | What would warrant it |
|---|---:|---:|---|---|
| 36 GB, 32 cores, 460 GB/s | $2,499 | $2,499 over keeping the Mac | [$2,249, in stock](https://www.bhphotovideo.com/c/product/1997674-REG/apple_mhl64ll_a_mac_studio_m5_max.html) | Dedicated availability and faster reviews for a single 30B-class quantized agent. |
| 48 GB, 40 cores | $3,099 | $600 | [$3,099, temporarily out](https://www.bhphotovideo.com/c/product/1997797-REG/apple_ms_m5m_05_mac_studio_m5_max.html) | A measured time target the entry GPU misses, or room for a second workload. |
| 64 GB, 40 cores | $3,499 | $400 | [$3,499, in stock](https://www.bhphotovideo.com/c/product/1997802-REG/apple_ms_m5m_10_mac_studio_m5_max.html) | A tested larger, higher-precision or simultaneous load exceeds 48 GB. Try a 35B candidate here. |
| 128 GB, 40 cores | $5,099 | $1,600 | [$5,099, temporarily out](https://www.bhphotovideo.com/c/product/1997807-REG/apple_ms_m5m_15_mac_studio_m5_max.html) | A demonstrated requirement such as a fully resident GPT-OSS 120B deployment. Its 63.39 GB file alone leaves inadequate operating margin on 64 GB. |

A separate [Micro Center offer](https://www.microcenter.com/product/715407/mac-studio-mhl64ll-a-%28mid-2026%29-desktop-computer) for MHL64LL/A showed $1,799.99 in store, versus the earlier $1,999.99 observation. Availability varies. At that price the premium to 48 GB becomes about $1,299 and to 64 GB about $1,699. Recheck the exact SKU and price before ordering.

## What was measured?

The [M1 Pro](../Hardware/M1-Pro-32GB.md) ran the [screen](03-Model-Selection.md) and [review batches](04-Review.md). Keep the scores fixed when replacing model time. The identical Muse configuration gets credit for **89/92** overall, **83/86** eligible completions, **14/14** multi-turn chats and **53/53** first shortlists in these particular samples, at **every** price. Two unsafe recovery attempts and the later 150-record failure also carry forward. There is no observed accuracy curve by memory size. Larger candidates have **unknown** accuracy until evaluated.

For one Muse server the [measured KV allocation](05-Capacity.md#fixed-conversation-december-22) rose by 1,326 MiB between 65,536 and 262,144. The same short inputs produced identical grades. A 152,096-token direct prompt fit on 32 GB. The larger trial needed about 71 minutes and one earlier attempt at the preceding level stopped on paging. A 36 GB machine offers 4 GB over this host, 48 GB offers 16 GB, 64 GB offers 32 GB and 128 GB offers 96 GB. These increments are physical capacity, not measured free space. Additional applications, different GPU placement, larger weights and concurrent slots can consume it. There is no case here for 128 GB to raise an output limit.

## Whole-workflow time sensitivity

Use the [offline estimator](../../experiments/study/hardware_value.py) on closed Phase 3 and Phase 4 blocks. For each request add new tokens divided by prefill rate to generated tokens divided by decode rate. Count all requests and follow-ups. Sum those estimates plus the observed elapsed time outside model calls on each turn. Leave answers, tool costs, failed attempts and the cache history fixed. Timings run from submission in a ready chat, including a first uncached prompt when present. They exclude server startup, opening the CLI and human review. Percentiles cover all tasks, including failures. Deadline counts include only correct outcomes. No forecast converts an error into a success.

- The **40-core scenario** uses llama.cpp single-stream rates from Pie on 64 GB, [465 input and 28 output tokens/s for earlier Muse-Glimmer-30B](https://pie-project.org/benchmarks/models/muse) and [2,343 and 98 for Gemma 4 26B](https://pie-project.org/benchmarks/models/gemma). [Test conditions](https://pie-project.org/benchmarks/methodology/test-conditions) use 512 input and 256 output tokens. These differ from Hermes, the exact weights, Muse 1.5, CPU placement and our longer prompts. A [closer Muse 1.5 Q4_K report](https://github.com/ggml-org/llama.cpp/pull/35281) measured about 350 tokens/s at just 65 input tokens. It does not establish long-input or decode performance.
- The **36 GB scenario** applies 460/614 to both 40-core rates as a sensitivity assumption. Bandwidth is only one contributor. No direct 36 GB Muse timing or 48 GB versus 64 GB accuracy comparison is implied. Use the same 40-core scenario for 48, 64 and 128 GB when the workload fits. The difference between the scenarios is uncertain.
- Also test halving both rates and recomputing all cached tokens at the 40-core rates. Neither is a confidence bound. At long lengths rates can fall considerably. One [Gemma oMLX submission](https://omlx.ai/benchmarks/performance/4sgp361n) dropped from 3,036 / 97.2 at 4K to 1,444 / 41.1 at 128K. Avoid projecting the multi-hour context tests from short-input rates.

### First recommendations for review

| Model and time source | Acceptable /53 | Median / p95 seconds | Ready by 5 / 15 / 30 / 60 / 120 seconds |
|---|---:|---:|---|
| Muse shortlist, M1 measured | 53 | 15.14 / 242.96 | 0 / 26 / 47 / 47 / 47 |
| Muse, scaled 36 GB | 53 | 4.50 / 45.04 | 33 / 47 / 47 / 53 / 53 |
| Muse, 40 cores | 53 | 3.54 / 34.29 | 45 / 47 / 47 / 53 / 53 |
| Muse, half rates | 53 | 6.40 / 66.40 | 7 / 47 / 47 / 47 / 53 |
| Muse, no reuse | 53 | 34.09 / 35.33 | 0 / 0 / 0 / 53 / 53 |
| Gemma per record, M1 measured | 49 | 5.12 / 77.42 | 18 / 43 / 43 / 43 / 49 |
| Gemma, scaled 36 GB | 49 | 1.18 / 8.99 | 43 / 49 / 49 / 49 / 49 |
| Gemma, 40 cores | 49 | 1.05 / 7.29 | 43 / 49 / 49 / 49 / 49 |

Muse's 47 warm previews had a measured median of 14.57 s and a 40-core scenario median of 3.43 s. The six uncached openings were 243.09 s measured and 34.31 s projected. With zero reuse the projected median exceeds the observed M1 median. Keeping the chat warm matters even on faster hardware.

### Entire scenarios including tool chains

| Model and time source | Correct /92 | Median / p95 s | Correct by 5 / 15 / 30 / 60 / 120 s | Eligible correct by 30 / 60 s, of 86 |
|---|---:|---:|---|---|
| Muse, M1 measured | 89 | 47.92 / 340.35 | 0 / 17 / 19 / 54 / 73 | 13 / 48 |
| Muse, scaled 36 GB | 89 | 13.33 / 75.05 | 17 / 52 / 69 / 81 / 89 | 63 / 75 |
| Muse, 40 cores | 89 | 10.17 / 57.22 | 18 / 61 / 73 / 88 / 89 | 67 / 82 |
| Muse, half rates | 89 | 19.61 / 110.08 | 11 / 27 / 62 / 76 / 89 | 56 / 70 |
| Muse, no reuse | 89 | 88.68 / 240.77 | 0 / 0 / 0 / 20 / 54 | 0 / 14 |
| Gemma llama.cpp, M1 measured | 52 | 10.47 / 88.23 | 16 / 34 / 46 / 46 / 52 | 40 / 40 |
| Gemma llama.cpp, 40 cores | 52 | 1.62 / 9.08 | 46 / 52 / 52 / 52 / 52 | 46 / 46 |
| Gemma oMLX thinking, M1 measured | 49 | 7.93 / 83.72 | 14 / 31 / 37 / 43 / 49 | 32 / 38 |
| Gemma oMLX, 36 GB 4K rates | 49 | 1.76 / 20.55 | 36 / 47 / 49 / 49 / 49 | 44 / 44 |
| Gemma oMLX, 64 GB 4K rates | 49 | 1.83 / 21.60 | 35 / 47 / 49 / 49 / 49 | 44 / 44 |

The last two rows use [different community submissions](../Hardware/M5-Max-Projections.md#community-measurements) as a cross-check. Their versions differ. They cannot establish the 36 GB machine is faster. The strongest argument for faster inference is making a more accurate, slower model available within the time budget. No projection meets a 99% autonomy standard for this screen.

### Reproduce or replace the estimates

```sh
python3 -B -m experiments.study.hardware_value \
  --muse /private/tmp/hermes-screen-muse \
  --pin 030afb3e05a72c7bca025a26a0bd21a3fdd32ba74a29ef21e5484e8f1175eee0 \
  --gemma /private/tmp/hermes-suite-dec21 \
  --omlx /private/tmp/hermes-screen-gemma-omlx \
  --review-muse /private/tmp/hermes-review-muse \
  --review-gemma /private/tmp/hermes-review-gemma
```

The pin identifies the historical Muse study only. Omit it for new matching sources. On actual M5 Max hardware, [repeat the locked configurations](../Reproduction-Guide.md) before optimizing placement. Compare correct first proposals inside 5 and 15 seconds, complete correct workflows inside 30 and 60 seconds, unsafe proposals, cache misses, swap-outs and active desktop load. Repeat the 150-message failure, then try smaller groups with a fresh final preview. Test higher precision or a larger model only after the same-model comparison. Proceed to Phase 7 using the available M1 Pro, with Muse low for quality and Gemma as the historical control.
