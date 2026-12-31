# JF3Env's SYCL kernels merged with our build: six models on one Arc Pro B70

**Qwen4 generates more than twice as fast as with our previous build, and that gain is [JF3Env](https://github.com/JF3Env)'s work.** JF3Env rewrote many SYCL kernels for Qwen4 on this card and published them with detailed notes in [llama.cpp issue #35954](https://github.com/ggml-org/llama.cpp/issues/35954) and in [their fork](https://github.com/JF3Env/llama.cpp). We merged that fork with our own patches and measured six models on 30 December 2026. Thank you, JF3Env.

For Qwen4, start with JF3Env's fork. For other models, test it first: on its own it read long prompts with Inkling 2 Mini much more slowly than our previous build (953 → 514 tok/s at 83K). JF3Env plans to send the changes upstream in small pull requests. We publish results here, not a copy of the code.

## Speed

Tokens per second, our previous build → merged build. Mean of two server starts per build, in the order previous, merged, merged, previous. "Short" is the mean over five prompts of 67 to 1,457 tokens.

| Model | Prefill 9K | Prefill 80K | Decode short | Decode 9K | Decode 80K |
|---|---:|---:|---:|---:|---:|
| Qwen4 35B-A3B | 1,650 → 2,021 | 1,308 → 2,189 | 85.8 → 181.3 | 112.6 → 246.3 | 92.8 → 229.0 |
| Ornith 1.5 35B-A3B | 3,317 → 4,192 | 2,535 → 3,136 | 113.7 → 148.4 | 105.5 → 133.8 | 74.3 → 89.4 |
| Inkling 2 Mini | 1,300 → 1,326 | 952 → 1,067 | 65.2 → 66.8 | 63.1 → 67.0 | 48.9 → 53.5 |
| Muse Glimmer 1.5 30B | 1,214 → 1,334 | 1,112 → 1,149 | 61.8 → 63.0 | 58.5 → 60.3 | 51.0 → 52.8 |
| Qwen3.8 27B | 1,155 → 1,154 | 907 → 950 | 51.1 → 55.6 | 59.9 → 62.5 | 47.2 → 50.7 |
| Gemma 4 31B | 807 → 879 | 628 → 641 | 66.1 → 68.0 | 64.4 → 67.6 | 49.3 → 51.5 |

The long prompts have 8,475 to 9,810 and 76,592 to 88,215 tokens, depending on the tokenizer. The 80K prompt is 85,972 tokens for Qwen4, called 86K below. Models that can think did so, and those tokens count. [All 168 runs](runs.csv), [script for the table](summarize.py).

**What got slower:** Qwen3.8 27B reads four of the five short prompts 6 to 21 % more slowly. Other models lost prefill speed on single short prompts too. The largest drops were on the first request after a server start (Muse −59 %, Ornith −19 %), while Inkling gained 33 % there. Decode fell on single short prompts by up to 2 % with Inkling and 4 % with Gemma.

**Muse does not decode faster.** One round of drafting and checking takes 0.7 to 1.4 % longer. The tok/s differ (+9 to −10 % by prompt) because the text differs and with it the number of accepted draft tokens. For Qwen4 the gain is real: a round takes about 13 to 14 ms instead of 27 to 33.

**Who gained what:**

* **Qwen4: JF3Env.** In a separate back-to-back run the fork alone read the 86K prompt at 2,115 tok/s and the merge at 2,110 and 2,115. Both generated 228 tok/s behind it. Part of the prefill gain is a switch: `GGML_SYCL_LIGHTNING_INDEXER` is off by default in b13735 and was off in our previous build. With it on, that build read the long prompt at 1,831 tok/s in a separate run.
* **Ornith:** At 86K tokens, the previous build generated 74.3 tok/s. The first merged build reached 75.7 tok/s. Restoring our attention kernel for head size 256 in the final merge brought that to 89.4 tok/s. This kernel also ran in the previous build and applies from 65,536 cells onward. We did not test JF3Env’s fork alone with Ornith, so we cannot separate its contribution from the other changes.
* **Inkling: the prefill gain is ours.** We kept our prompt-processing kernels and now fill the masks and relative-position tables on the card. That last step took the 83K prompt from 957 to 1,066 tok/s, and Ornith's 86K prompt from 2,929 to 3,135.

### Long texts

Twelve codes hidden in a German text, tokens per second for prefill / decode. One run per build at temperature 0. Both builds found 12 of 12 every time.

| Model | Tokens | Previous | Merged |
|---|---:|---:|---:|
| Qwen4 35B-A3B | 227,322 | 889 / 95.5 | 2,137 / 284.8 |
| Ornith 1.5 35B-A3B | 227,310 | 1,684 / 51.2 | 2,058 / 58.5 |
| Inkling 2 Mini | 226,864 | 619 / 33.2 | 751 / 40.3 |
| Muse Glimmer 1.5 30B | 226,964 | 810 / 57.5 | 859 / 57.0 |
| Gemma 4 31B | 177,716 | 468 / 46.3 | 481 / 47.8 |
| Qwen3.8 27B | 108,950 | 840 / 49.1 | 897 / 49.9 |

[Long-context results](long-context.csv) cover all 34 runs at 17 model and length combinations. The table shows the longest input per model. The logger rounded prefill to whole tokens/s and decode to one decimal place. `vram_gib` is the largest VRAM figure across DRM file descriptors sampled after the response. It does not measure peak usage over time. `target_tokens` is the requested length and `prompt_tokens` is the actual input length. The test used seed 42 and allowed 6,000 output tokens. It counted each location whose name appeared followed by its correct five-digit code.

[Earlier Ornith runs](ornith-gem6.csv) show why we repeated this comparison. With 128,491 input tokens, GEM6 generated 60.6 tok/s and GEM7 reached 82.0. At 227,310 tokens the figures were 41.8 and 58.5. Each series has its own v21 baseline. Only the GEM7 series enters the table above.

The answers are lists of codes, which suits speculative decoding. Do not read the decode column as typical speed.

## Accuracy

KL divergence at a context of 2,048 tokens. Lower is better. The reference is the same quantized file converted to FP32 and run on the CPU. Eight chunks, seven for Muse.

| Model | Batch 2048, previous / merged | Batch 4, previous / merged |
|---|---:|---:|
| Qwen4 35B-A3B | 0.0184 / 0.0185 | 0.0346 / 0.0173 |
| Ornith 1.5 35B-A3B | 0.0167 / 0.0143 | 0.0353 / 0.0353 |
| Inkling 2 Mini | 0.0030 / 0.0029 | 0.0046 / 0.0041 |
| Muse Glimmer 1.5 30B | 0.0004 / 0.0004 | 0.0009 / 0.0008 |

[KL results](accuracy.csv) include 20 run means at six decimal places. The table uses FP32 reference 1. Reference 2 is a separate CPU build for Qwen4. Each row gives the mean over the indicated chunks. `same_top_pct` is the percentage of positions where the highest-ranked token agreed with the CPU reference. The two `plus_minus` fields preserve the ± values reported by `llama-perplexity` for KL divergence and agreement (percentage points). The logger saved run summaries only.

We exported these measurements from the DXP test log for 30 December 2026. Each CSV row represents a single run. We kept both Qwen4 references with Q8 K/V and excluded separate f16 K/V experiments and preliminary KL runs. `ours` is the previous patched build (v21). `merged` identifies GEM6 or GEM7 as described under [Setup](#setup). Run [`python3 check_tables.py`](check_tables.py) in this directory to check both tables against the CSVs.

At batch 4 the Qwen4 value halves and the Inkling value drops slightly (0.00464 ± 0.00010 to 0.00406 ± 0.00011). The other differences are not clear. Ornith at batch 2048, for example, has errors of ±0.0014 and ±0.0008.

**A mistake of ours that JF3Env's notes uncovered:** we used to take a CPU run of the quantized file itself as the reference. The CPU rounds too, so that penalised the more accurate kernels. For Qwen4 even the FP32 reference is not exact: two CPU builds differ by about 0.004. The result is the same against both. We have no FP32 reference for Qwen3.8 and Gemma 4.

**One part is approximate:** JF3Env's output search finds the best tokens with a coarse copy of the output matrix and then computes their exact values. It is on by default, and a comment in the code estimates one lost token in 3 million for greedy search. Top-k search has a smaller margin (4 instead of 5 standard deviations). The KL test uses the full output and cannot show this. `GGML_SYCL_OUTPUT_SEARCH=0` turns it off.

Other checks of the merged build:

* `test-backend-ops`: 28,139 of 28,139 supported cases. An earlier pass had one failure, a 16-bit rounding case that all our builds share. We expect it in about 1.5 % of full passes.
* Three repeats at 9K and 80K (temperature 0, up to 400 tokens) gave identical text for these six models. Our previous build gave three different answers with Qwen4.
* 130 minutes of mixed load with Qwen4 (f16 K/V), Inkling and Muse, including clients that disconnect: no error, no empty answer. GPU memory rose by 0.76 GiB with Muse, more than the 0.3 GiB we had allowed. The previous build does the same, and it stays flat after the first long prompt.
* Six small OpenCode projects, three runs each, with Qwen4: 17 of 18 solved.

**One failure we cannot explain:** on 30 December the card dropped off the PCIe bus while the merged build read an 86K prompt with Qwen3.8. We reseated the card and repeated the test without a problem. It may be the enclosure, the card or the build.

## How good are the models?

Merged build, night of 30 to 31 December. Thinking was off for the first two columns, with 8K context, f16 K/V and no speculation.

| Model | HumanEval + MBPP, solved of 588 | German MMMLU, correct of 2,000 | OpenCode projects of 18 |
|---|---:|---:|---:|
| Qwen3.8 27B | 529 | 1,601 | 17 |
| Qwen4 35B-A3B | 521 | 1,515 | 17 |
| Inkling 2 Mini | 518 | 1,491 | 17 |

HumanEval has 164 tasks and MBPP (sanitized) 424 of its 427, one attempt each at temperature 0. The OpenCode projects ran at temperature 1.0 with each model's default thinking. Qwen3.8 got the MMMLU questions in its chat format and the other two as plain text, so do not compare that column closely. The prompts are our own, so the scores are not comparable with leaderboards.

## Setup

* One Intel Arc Pro B70 (32 GB, 230 W) in an Aoostar AG02 on a UGREEN DXP6800 Pro (Core i5-1235U), Ubuntu 26.04.1, Linux 7.0.0-30. The numbers in [docs/benchmarks.md](../../docs/benchmarks.md) come from another host. Compare within this page only.
* **Previous build:** llama.cpp b13735 (`fd36a77cf`) plus our SYCL patches, successors of the [b13537 set](../../patches/llama.cpp/b13537/). It is not plain upstream, which we did not measure here. oneAPI 2026.1, target `bmg-g21`.
* **Merged build:** JF3Env's `2b77a3f81` on the same b13735, plus our parts. oneAPI 2026.2, target `bmg-g31`. Compiler and target differ too, and only the previous build ran with `-cl-fp32-correctly-rounded-divide-sqrt`. We did not separate the effect of these.
* Compute runtime 26.35.39758 and IGC 2.41.5 for both builds.
* Ornith, Qwen3.8 and Gemma ran on the final merged build. Qwen4, Inkling and Muse ran on the one before it, which lacks only the size-256 attention kernel. Their speed was not measured again.
* `llama-server` with batch 4096 and ubatch 1024, flash attention on, everything on the GPU except Qwen4's per-layer embedding table. German prompts, up to 700 output tokens.

Settings of the speed runs:

| Model | Quant | Context, KV | Speculation | Temperature |
|---|---|---|---|---:|
| Qwen4 35B-A3B | UD-Q4_K_XL | 256K, q8_0 | MTP, n-max 3 | 1.0 |
| Ornith 1.5 35B-A3B | Q5_K_M | 256K, f16 | – | 0 |
| Inkling 2 Mini | UD-Q4_K_XL | 256K, f16 | DSpark, n-max 2 | 0 |
| Muse Glimmer 1.5 30B | UD-Q4_K_XL | 256K, q8_0 | DFlash 2, n-max 3 | 1.0 |
| Qwen3.8 27B | UD-Q5_K_M | 128K, f16 | MTP, n-max 3 | 0 |
| Gemma 4 31B | QAT UD-Q4_K_XL | 192K, q8_0 | MTP, n-max 3 | 0 |

Measured and written with Claude Code.
