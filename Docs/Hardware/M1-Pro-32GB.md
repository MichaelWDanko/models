# M1 Pro baseline

This record identifies the December 2026 audit configuration. Use it to distinguish a hardware comparison from a change in software or model.

## Machine and workload

| Component | Recorded condition |
|---|---|
| Host | 2021 14-inch MacBook Pro, MacBookPro18,3, M1 Pro, 10 CPU and 14 GPU cores |
| Memory and storage | 32 GB unified memory, 200 GB/s memory bandwidth, approximately 1 TB SSD |
| System | macOS 26.6. AC power for the two-hour and full-catalog studies. Earlier power and desktop conditions varied. |
| Workload | One resident inference server, isolated CLI and temporary synthetic state. Record other desktop activity for each repeat. |
| Context | 65,536 configured. The installed Hermes custom llama.cpp route enforced a 64,000-token floor. The maximum actual prompt depends on the workload. |

## Gemma 4 26B-A4B Instruct configurations

| Setting | Adopted llama.cpp configuration | oMLX comparison in the full-catalog trial |
|---|---|---|
| Model | [ggml-org GGUF revision](https://huggingface.co/ggml-org/gemma-4-26B-A4B-it-GGUF/tree/4006d4d95819e0a4975eae220762f1552dc2f699), `gemma-4-26B-A4B-it-Q4_K_M.gguf` | [mlx-community 4-bit revision](https://huggingface.co/mlx-community/gemma-4-26b-a4b-it-4bit/tree/8bcfa0de037c2b1bfa323a1e8d1f0132243b9e87) from the local download metadata |
| Runtime | llama.cpp 1.2.0 b13368, [source revision](https://github.com/ggml-org/llama.cpp/tree/7b923e60af99239b876f33c192b736623ab573cf) | oMLX 0.8.7, Balanced, text-only (`model_type_override=llm`) |
| Placement | GPU layers set to all, expert weights on CPU for the first 12 layers, no repack, Flash Attention auto | MLX 4-bit on unified memory |
| Cache | Q8_0 keys and values, four checkpoints, 1,024 MiB RAM prompt cache, standard sliding window | 512 MB hot cache and 9 GB SSD write-through |
| Processing | One slot, batch 1,024, microbatch 256, prompt caching and continuous batching, Jinja | One request at a time, separate temporary prompt storage |
| Contact point | Daily [launcher](../../gguf/gemma4/gemma-4-26B-A4B-it-Q4_K_M/start.sh) serves `http://127.0.0.1:8082/v1`. The isolated driver uses 19856. | Isolated loopback service. The regular [26B MLX launcher](../../mlx/gemma4/gemma-4-26b-a4b-it-4bit/start.sh) uses MLX-LM, a different server. |

The GGUF revision comes from the [historical comparison](../Runtime-Audit/BENCHMARKS.md#2026-12-19--phase-two). The MLX revision identifies the downloaded snapshot. Verify the actual files for a new run. Do not infer identical model outputs across templates, packaging and runtimes.

## Hermes settings for the full catalog

The [December 21 trial](../Runtime-Audit/BENCHMARKS.md#full-cove-mail-catalog-through-hermes) used Hermes source checkout `364f6582025`, custom Chat Completions, 12 agent iterations, reasoning off, title generation and memory off. Temporary homes used a stable path with fresh session state. The test isolated the Cove toolset from private instructions, skills and unrelated plugins.

Discovery presented `tool_search`, `tool_describe` and `tool_call`. The direct condition set `tools.tool_search.enabled` to the string `"off"`. This disabled deferred discovery and presented all available definitions. The simulator used 37 cached Cove definitions and four utilities. Live permissions may yield a different set.

The [earlier read-only experiments](../Runtime-Audit/BENCHMARKS.md#2026-12-20--hermes-and-synthetic-mail) identified Hermes 1.0.6, Python 3.14.9 and configuration revision 59. Keep the iteration limit and catalog specific to the workload being reproduced.

[Runtime results](../Results/Runtime-Optimization.md) · [Reproduction guide](../Reproduction-Guide.md)
