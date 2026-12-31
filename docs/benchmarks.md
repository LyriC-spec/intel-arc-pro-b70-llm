# Benchmarks (December 2026)

Two sets of numbers. `llama-bench` with near-default settings is the one to compare with
other cards. The server numbers show what we see in use, with speculative decoding and
long German texts.

* **upstream**: llama.cpp `b13537` (3e09b6332), no patches.
* **patched**: the same `b13537` with [our patches](../patches/llama.cpp/b13537/) plus
  upstream PR #35496 (open at the time), which only touches IM2COL.

Card: one Arc Pro B70 as an eGPU on a Ryzen mini PC (USB4). The link inside the enclosure ran
at x2 there instead of x4. That slows loading down, and it may cost Qwen4 some prompt speed,
because part of that model stays in system RAM. Same runtime for both builds: compute runtime
26.35, IGC 2.41.5, oneAPI 2026.1.

What the link speed does is measured separately, on two other B70 cards:
[USB4 at 40 and 80 Gbit/s](../benchmarks/b70-usb4-40-vs-80/README.md) and
[Qwen4 with its embedding table in host RAM](../benchmarks/qwen4-ple-usb4/README.md).

## llama-bench

2026-12-23, `-ngl 99 -fa 1 -b 2048 -ub 512 -r 3 -p 512,4096 -n 128 -d 0,32768`, f16 KV, no
speculation, tok/s. "@32K" = with 32,768 tokens already in the cache.

| Model | Build | pp512 | pp4096 | tg128 | pp512 @32K | pp4096 @32K | tg128 @32K |
|---|---|---:|---:|---:|---:|---:|---:|
| Ornith 1.5 35B Q5_K_M | upstream | 2815.0 | 3013.3 | 114.4 | 2353.7 | 2314.9 | 90.0 |
| | patched | 3182.5 | 3112.1 | 120.7 | 2424.0 | 2383.2 | 93.2 |
| Nemotron 3.5 Lightning UD-Q5_K_XL | upstream | 3113.7 | 3522.9 | 109.4 | 2745.4 | 2699.5 | 90.2 |
| | patched | 3156.5 | 3585.9 | 117.8 | 2796.8 | 2749.2 | 95.8 |
| Qwen4 35B-A3B UD-Q4_K_XL ¹ | upstream | 289.1 | 337.2 | 64.1 | 342.0 | 441.5 | 56.2 |
| | patched | 290.0 | 337.4 | 67.0 | 349.1 | 442.8 | 57.6 |
| GLM-4.7 Flash UD-Q5_K_XL | upstream | 1464.1 | 1533.0 | 44.5 | 553.1 | 543.3 | 24.5 |
| | patched | 1467.9 | 1535.1 | 81.3 | 552.2 | 542.4 | 45.9 |
| Inkling 2 Mini UD-Q4_K_XL | upstream | 1296.8 | 1137.9 | 51.8 | 580.7 | 596.0 | 23.1 |
| | patched | 1385.6 | 1349.4 | 54.9 | 931.3 | 1000.5 | 23.8 |
| Muse Glimmer 1.5 30B UD-Q4_K_XL | upstream | 1235.5 | 1199.0 | 34.4 | 1009.3 | 989.3 | 29.2 |
| | patched | 1227.1 | 1188.7 | 34.4 | 1003.1 | 984.2 | 29.2 |
| Qwen3.8 27B UD-Q5_K_M | upstream | 1046.8 | 1033.5 | 25.4 | 886.8 | 865.8 | 21.7 |
| | patched | 1039.6 | 1025.0 | 25.3 | 883.3 | 863.4 | 21.7 |
| Gemma 4 31B QAT UD-Q4_K_XL | upstream | 738.9 | 725.2 | 27.4 | 610.2 | 603.2 | 18.3 |
| | patched | 738.8 | 723.1 | 27.3 | 609.3 | 602.7 | 18.3 |
| Mistral Small 3.2 Q6_K | upstream | 1331.8 | 1286.0 | 28.4 | 912.8 | 830.4 | 11.6 |
| | patched | 1319.5 | 1270.8 | 28.4 | 908.9 | 826.9 | 11.6 |

¹ Per-layer embedding table in system RAM (`-ot per_layer_token_embd.weight=CPU`).

* pp512 without depth is noisy for the two fast MoE models: about 10 % standard deviation for
  Ornith (upstream) and Nemotron (both). Do not read a gain into those cells.
* The upstream run always came first, we did not swap the order.
* The patched runs had `GGML_SYCL_MM_SMALL_F32=1 GGML_SYCL_INKLING_CHAINS=1` set.
  `GGML_SYCL_FA_XMX_D256=1` was set too, but it starts at 64K cells and does nothing here.

## llama-server, as we use it

Quantization, context, KV type and speculation as in the [README table](../README.md). Seven
prompts per start: five short ones, one of about 9K and one of about 80K tokens. Up to 700
output tokens, two starts per build, means, tok/s.

| Model | Build | Prefill 9K | Prefill 80K | Decode short | Decode 9K | Decode 80K |
|---|---|---:|---:|---:|---:|---:|
| Ornith 1.5 35B-A3B | upstream | 3,321 | 2,542 | 111.0 | 103.1 | 65.6 |
| | patched | 3,329 | 2,545 | 110.3 | 102.7 | 73.0 |
| Nemotron 3.5 Lightning 30B-A3B | upstream | 3,560 | 2,549 | 117.6 | 122.0 | 67.0 |
| | patched | 3,581 | 2,555 | 125.4 | 124.3 | 73.5 |
| Inkling 2 Mini | upstream | 952 | 502 | 58.0 | 56.6 | 44.6 |
| | patched | 1,295 | 945 | 66.5 | 65.5 | 49.0 |
| GLM-4.7 Flash 30B-A3B | upstream | 1,386 | 478 | 54.5 | 39.3 | 10.0 |
| | patched | 1,382 | 476 | 98.2 | 82.4 | 32.2 |
| Qwen4 35B-A3B¹ | upstream | 531 | 872 | 64.1 | 65.5 | 52.2 |
| | patched | 503 | 825 | 63.4 | 65.4 | 52.5 |
| Muse Glimmer 1.5 30B | upstream | 1,258 | 1,119 | 58.3 | 60.8 | 52.6 |
| | patched | 1,258 | 1,118 | 62.5 | 62.0 | 54.6 |
| Qwen3.8 27B | upstream | 1,183 | 907 | 51.8 | 53.9 | 32.3 |
| | patched | 1,180 | 907 | 52.9 | 55.0 | 34.1 |
| Gemma 4 31B | upstream | 849 | 630 | 60.1 | 61.8 | 47.9 |
| | patched | 850 | 629 | 60.0 | 60.9 | 47.9 |
| Mistral Small 3.2 24B | upstream | 1,460 | 864 | 27.2 | 24.0 | 13.6 |
| | patched | 1,452 | 860 | 27.1 | 24.0 | 13.6 |

¹ See above.

**Read this before comparing the rows.** The two builds were measured in different nights
(2026-12-20 and 2026-12-22). In both nights we also ran the same third build. It agreed within
1.5 % for all models except two:

* **Qwen4**: prompt processing was 6 to 7 % slower in the second night for that build too. The
  difference in the table is the host, not the patches.
* **Muse 1.5**: samples at temperature 1.0, so the texts and the acceptance of the drafter
  differ. Decode varies by 5 to 10 % between runs.

Corrected with that third build, the patches change this (everything else is within ±2 %):

| Model | Prefill 9K / 80K | Decode short / 9K / 80K |
|---|---:|---:|
| GLM-4.7 Flash | – | +78 / +107 / +222 % |
| Inkling 2 Mini | +36 / +88 % | +15 / +16 / +10 % |
| Ornith 1.5 35B | – | – / – / +11 % |
| Nemotron 3.5 Lightning | – | +5 / – / +10 % |
| Qwen3.8 27B | – | – / – / +6 % |
| Muse Glimmer 1.5, Gemma 4, Mistral, Qwen4 | – | – |

A [separate long-context test with Muse Glimmer 1.5](../benchmarks/muse-glimmer-1m/README.md)
used v19 and up to 971K input tokens. The 1M window ran only with q8_0 KV in that setup.

## Quality checks of the patched build

* Same answers byte for byte in two starts at temperature 0, for all six models that run
  at temperature 0.
* KL divergence against CPU logits for nine models, at batch size 2048 and 4: within the
  statistical error of our previous build.
  **Note (2026-12-31):** the reference was a CPU run of the quantized file, which rounds too.
  An FP32 reference is better, see [the merged build](../benchmarks/merged-sycl-build/README.md#accuracy).
* 240K-token needle test with Muse Glimmer 1.5 and Qwen4: 14 of 14 in all three texts.
* Our tool-use test: Muse Glimmer 1.5 76 of 76 decisions, Qwen4 72 of 76.

These are small tests of our own, not a general ranking.
