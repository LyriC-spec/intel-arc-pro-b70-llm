# Which Qwen4 weights should stay in RAM on a 32 GB Arc Pro B70?

**Keeping the per-layer embedding table in host RAM let us fit all expert weights on one B70.** Moving all 41 layers' expert weights to the CPU reduced generation from 73.9 to 38.8 tokens/s. The bigger cost was prompt processing, down from 2,471 to 428 tokens/s for 4,096 tokens.

Historical tests from 7 December 2026 on a single B70 in an AG03 enclosure at the front Thunderbolt 5 port of an MS-02 Ultra. Unsloth Qwen4-35B-A3B UD-Q4_K_XL (two GGUF shards), upstream llama.cpp b13045 (`330e9e8`), SYCL. These tests predate the [two-AG03 comparison](../benchmarks/qwen4-ple-usb4/README.md) with the patched b13537 build.

## Expert placement

In every row, the per-layer embedding table (PLE, about 11.5 GB) stayed in host RAM. The first column counts **layers** whose experts also went to the CPU. Zero keeps all experts on the GPU.

| CPU expert layers | Host memory | Threads | pp512 | pp4096 | tg128 |
|---:|---|---:|---:|---:|---:|
| 0 | Pinned | 8 | 1113 | 2471 | 73.9 |
| 10 | Pinned | 8 | 558 | 975 | 61.3 |
| 20 | Pinned | 8 | 390 | 698 | 52.3 |
| 41 | Pinned | 8 | 235 | 428 | 38.8 |
| 20 | Pageable (`--no-host 1`) | 8 | 400 | 554 | 48.6 |
| 41 | Pageable (`--no-host 1`) | 8 | 237 | 348 | 36.0 |
| 41 | Pinned | 16 | 243 | 426 | 38.3 |

Each value is the mean of two runs in tokens/s. The pp columns measure prompt processing at 512 and 4,096 tokens. The tg128 column measures generation over 128 tokens. Only the aggregates are reported here. The main settings were `llama-bench -ngl 99 -sm none -fa 1 -ot per_layer_token_embd=CPU -b 4096 -ub 1024 -p 512,4096 -n 128 -r 2`. Vary `-ncmoe` and `-t` as shown. The pageable rows used `--no-host 1`.

With 20 layers on the CPU, pinned host memory improved pp4096 by about 26% over pageable memory. With all 41 layers on the CPU the gain was 23%. We did not test that switch at zero CPU expert layers in this sweep.

## KV cache and speculative decoding

A separate server test compared key and value (KV) cache formats and multi-token prediction (MTP). It used a 262,144-token context, PLE in system RAM and all experts on the GPU. Each cell gives prompt processing / generation in tokens/s. The third value in the last column is the percentage of accepted drafts.

| Approximate input | f16 | q8_0 | q8_0 with MTP, max 3 |
|---|---:|---:|---:|
| 86K | 1497 / 47.0 | 1482 / 52.5 | 1331 / 53.2 / 48 % |
| 183K | 998 / 33.7 | 992 / 41.6 | 892 / 40.8 / 47 % |
| 243K | 818 / 28.6 | 814 / 36.9 | 732 / 38.1 / 51 % |

At 243K, generation increased from 28.6 to 36.9 tokens/s with q8_0. Peak GPU memory was 30.2 GiB with f16, 28.1 with q8_0 and 30.7 with q8_0 plus MTP. Drafting slowed prompt processing at all three lengths and changed generation speed in both directions. We chose q8_0 without MTP for this workload.

One run per cell, prompt caching off, temperature 1.0, top-p 0.95, top-k 20, min-p 0, high reasoning effort. These observations describe timing only. Source prompts were private, so independent reproduction of this historical server workload is limited.
