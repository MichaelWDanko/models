# M5 Max Mac Studio scenarios

[December 23 price review and whole-workflow projections](../Results/06-Hardware.md)

**Planning assumptions recorded December 21, 2026.** No project workloads have been measured on an M5 Max. These scenarios explain what to test before spending more. The baseline is [keeping the existing M1 Pro](M1-Pro-32GB.md).

## Purchase comparisons

US pricing for 512 GB storage, before tax. The [Apple specifications](https://www.apple.com/mac-studio/specs/) and [October 28 pricing table](https://applenumbers.com/pricing/mac-prices/2026-10-28/) describe the configurations. The [36 GB retailer listing](https://www.microcenter.com/product/715407/mac-studio-mhl64ll-a-%28mid-2026%29-desktop-computer) was a separate in-store offer. Recheck comparable prices and availability at purchase time.

| Memory | GPU cores | Reference price | Evidence needed |
|---|---:|---:|---|
| 36 GB | 32 | $2,499 list, $1,999.99 observed offer | The existing model meets quality goals and benefits from lower latency or a dedicated host. |
| 48 GB | 40 | $3,099 | The faster configuration or additional working memory meets a need the 36 GB option cannot. |
| 64 GB | 40 | $3,499 | A stronger model, higher precision or concurrent work benefits from the additional $400 over 48 GB. |
| 128 GB | 40 | $5,099 | A larger model such as GPT-OSS 120B, or measured sustained demand, justifies the premium. |

Start with the 36 GB and 64 GB options. They differ in GPU configuration as well as capacity. The three 40-core options are the more useful comparison for isolating memory capacity. No accuracy percentage can be assigned to a memory tier from the evidence below.

## Community measurements

The [audit](../Runtime-Audit/BENCHMARKS.md#memory-limits-after-restart) collected three oMLX submissions for `gemma-4-26b-a4b-it-4bit` with a 4,096-token input. Each link identifies one submission. The final column divides 500 by the reported generation rate.

| Hardware | oMLX | Input tokens/s | Generated tokens/s | First token | Estimated 500 extra tokens |
|---|---|---:|---:|---:|---:|
| [M1 Pro 32 GB](https://omlx.ai/benchmarks/performance/9c98sc7y) | 0.6.3rc1 | 221.3 | 33.3 | 18.509 s | 15.0 s |
| [M5 Max 36 GB](https://omlx.ai/benchmarks/performance/6qq3jruc) | 0.8.6rc1 | 3,678 | 103.5 | 1.114 s | 4.8 s |
| [M5 Max 64 GB](https://omlx.ai/benchmarks/performance/1m86n7uz) | 0.6.4 | 3,036 | 97.2 | 1.349 s | 5.1 s |

Versions differ. Exact model files, cache settings and host enclosures are unverified. These observations suggest a benefit for processing fresh prompts and generating additional tokens. They cannot rank the two M5 Max systems for Hermes.

If four requests each generate 500 additional tokens, generation alone would add about 60 seconds at 33.3 tokens/s or 19–21 seconds at the two reported M5 Max rates. That is an illustration. The [generation trial](../Results/05-Capacity.md) reports actual usage and changed decisions. [Phase 6](../Results/06-Hardware.md) applies rate scenarios to measured workflows.
