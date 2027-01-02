# Tuning four models on the Arc Pro B70

**1–2 January 2027 · llama.cpp SYCL · one 32 GB card per model instance**

* [Ornith 1.5](#ornith-15) took 30.5% less decode time on short inputs with MTP and a new kernel. At 86K input tokens, prefill absorbed most of the gain.
* [Muse Glimmer 1.5](#muse-glimmer-15) generated 7.3% more tokens per second with variable-length DFlash-2 drafts. A second change improved prompt processing by about 9–10%.
* [Qwen3.8 27B](#qwen38-27b) spent about a quarter less time processing short prompts after two SYCL changes. Generation speed changed by less than 0.2%.
* [Inkling 2 Mini](#inkling-2-mini) was faster with two DSpark draft tokens than with one. The larger microbatch we used for Muse slowed Inkling down.

These measurements follow our [six-model comparison](../merged-sycl-build/README.md). Credit for the underlying SYCL work goes to [JF3Env](https://github.com/JF3Env), who [documented the changes in llama.cpp](https://github.com/ggml-org/llama.cpp/issues/35954). Our v22 build combines [JF3Env’s fork at 2b77a3f81](https://github.com/JF3Env/llama.cpp/tree/2b77a3f81) with our local patches on b13735. We used v22 for Muse and Inkling, v22 and v23 for Qwen3.8, and v23 and v24 for Ornith. The measurements below apply to these builds.

## Ornith 1.5

On 2 January we compared two builds on the same B70 in the MS-02 Ultra. On short prompts Ornith generated **210.4 instead of 146.2 tokens/s**. With 85,960 input tokens the faster generation saved just enough time to offset the slower prefill for a 500-token reply.

| Input | Decode v23 → v24 (tok/s) | Prefill v23 → v24 (s) | Time for 500 output tokens v23 → v24 (s) | Time saved |
|---|---:|---:|---:|---:|
| Five short prompts | 146.2 → 210.4 | excluded | 3.42 → 2.38 | 30.5% |
| 9,499 tokens | 131.7 → 199.3 | 2.12 → 2.32 | 5.91 → 4.82 | 18.4% |
| 85,960 tokens | 88.1 → 144.4 | 25.75 → 27.81 | 31.43 → 31.27 | 0.5% |

**Builds.** The baseline was v23 without speculation. Our v24 build adds a floating-point kernel for Q5_K and Q6_K with two to four columns. We enabled it for Ornith with `GGML_SYCL_DMMV_NCOLS=4` and enabled MTP with `--spec-type draft-mtp --spec-draft-n-max 3`. This is a combined comparison. The environment variable belongs to our patched build. The configuration also included `--spec-draft-p-path 0.25`, which this build ignores for MTP.

**Method.** Both runs used Ornith 1.5 35B-A3B Q5_K_M, 262,144 context, f16 K/V, batch 4,096, microbatch 1,024, one slot, temperature 0.6, top-p 0.95 and top-k 20. Each of seven prompts ran twice per build, up to 500 output tokens. Seed 42 disabled prompt caching. Seed 43 enabled it. Only the first prefill was recorded. The longest prompt carried the test label “76K” but Ornith processed 85,960 tokens.

We pooled output tokens and decode time across both seeds in each group. The time column is a **500-token estimate** using that rate. For the two longer inputs it includes one uncached prefill. For short prompts it counts decode alone. The mean of the three v24/v23 time ratios was 0.835, meeting both preset limits (mean ≤ 0.97, each group ≤ 1.02). The 0.5% difference on the longest input comes from a single prompt.

**Checks.** In a separate DXP test with four columns, switching from the previous kernel to the new one reduced mean KL divergence from 0.035252 to 0.009003 against the same quantized weights converted to FP32 on the CPU. The model retrieved 12/12 codes at each of four lengths up to 227,310 input tokens. On the MS-02, two independent instances ran simultaneously on separate B70s. Both passed text, tool-call and list-copy tests and recovered 12/12 codes at 73,594 and 73,487 input tokens respectively. Each used 30.35 GiB of VRAM. This two-card check was separate from the single-card speed test.

## Muse Glimmer 1.5

We ran the 30B UD-Q4_K_XL model with the Q4_K_M DFlash-2 drafter on the MS-02 Ultra. We changed two groups of settings in succession, each with a fresh before/after comparison. The following settings are for the patched build, with the drafter already loaded.

```sh
--ctx-size 262144 --batch-size 4096 --parallel 1 \
--spec-type draft-dflash --spec-draft-n-max 5 --spec-draft-p-path 0.25 \
--ubatch-size 2048 --cache-type-k f16 --cache-type-v f16 \
--temp 1.0 --top-p 0.95 --top-k 64
```

### Draft length

We kept the microbatch at 1,024 and both caches at q8_0. The baseline allowed three draft tokens. The new setting allows up to five and stops early when the cumulative probability drops below 0.25.

| Metric | Up to 3 | Up to 5, p-path 0.25 |
|---|---:|---:|
| Decode, tokens/s | 61.61 | 66.09 |
| Accepted draft tokens | 4,823 / 10,544 | 4,924 / 10,183 |
| Acceptance | 45.7% | 48.4% |

Five of six prompts got faster. The ZFS task fell from 56.0 to 51.3 tokens/s. The run covered six German prompts, seeds 42 and 43, up to 700 output tokens each, with prompt caching enabled. We required at least 3% less decode time per token across the 12 replies per side.

### Microbatch and KV cache

Both sides now used the new draft settings. We disabled prompt caching and added a longer input. Use the two columns within this test for comparison. The percentages from the two tests cannot be added.

| Metric | 1,024 and q8_0 | 2,048 and f16 | Change |
|---|---:|---:|---:|
| Prefill, 8,475 tokens | 1,461 tok/s | 1,593 tok/s | +9.1% |
| Prefill, 76,592 tokens | 1,260 tok/s | 1,383 tok/s | +9.8% |
| Decode across 13 replies | 68.0 tok/s | 69.4 tok/s | +2.0% |

We repeated the six prompts with both seeds and used seed 42 once per side for the 76,592-token input. Both long inputs passed the 3% prefill-time reduction threshold. The small decode difference is inconclusive given the variation across prompts. We changed two settings together here. A separate DXP6800 Pro sweep found most of the prefill gain with the larger microbatch alone.

**Memory and accuracy.** On the DXP, the highest recorded VRAM use went from 20.89 to 23.27 GiB without the vision projector. Both settings recovered 12/12 codes at 59,497, 128,466 and 226,964 input tokens. A separate two-card functional check on the MS-02 with vision loaded used about 25.2 GiB per card.

A later numerical check on v23 with f16 KV missed our tolerance. Mean KL divergence from a CPU FP32 conversion of the same quantized weights was 0.000503 ± 0.000047 for one column and 0.000668 ± 0.000050 for four. The increase exceeded the sum of the two reported uncertainties. Two and six columns also missed this threshold. The retrieval results alone cannot establish numerical equivalence.

## Qwen3.8 27B

The [December report](../merged-sycl-build/README.md#speed) recorded slower prefill on four short prompts. We found two contributors in our build. Server checkpoints were copied in roughly 3 MiB pieces, below the 8 MiB threshold for parallel transfers. We lowered that threshold to 2 MiB and adjusted the Q5_K/Q6_K kernel. On the DXP, restoring the 8 MiB threshold in the transfer-only fix reproduced the slowdown. The results here include **both** changes.

We used UD-Q5_K_M, 131,072 context, f16 K/V and MTP with a maximum of three draft tokens on both builds. The two MS-02 cards each held an independent model instance. We checked their assignment in the device logs. Each received a warm-up request, then three runs per prompt at temperature 0, seed 42, prompt caching off and up to 200 output tokens.

| Prompt | Card A v22 → v23 | Card B v22 → v23 |
|---|---:|---:|
| Bash, 144 tokens | 608.1 → 453.1 ms | 585.0 → 430.0 ms |
| Python, 160 tokens | 609.0 → 458.2 ms | 589.0 → 437.7 ms |
| ZFS, 109 tokens | 493.1 → 365.4 ms | 467.7 → 343.0 ms |
| Long, 9,541 tokens | 7,718.8 → 7,551.1 ms | 7,713.2 → 7,527.0 ms |
| Overall decode | 58.05 → 57.99 tok/s | 57.76 → 57.77 tok/s |

The sum of the three short-prompt median prefill times fell by **25.4% on A and 26.3% on B**. These are server prefill times. They exclude model loading and network latency. The long prompt took 2.2% and 2.4% less time. All three repeats produced identical output across versions for each card and prompt.

Both cards passed the preset requirements of at least 5% less short-prompt time, at most 3% more time for long prefill or decode per token, and matching replies. This comparison keeps MTP fixed throughout.

## Inkling 2 Mini

We kept the UD-Q4_K_XL model at a 1,024-token microbatch, f16 K/V and a maximum of two DSpark draft tokens. We screened alternatives on the DXP6800 Pro at temperature 1.0 with two seeds and up to 500 output tokens per response. The medium and long groups targeted roughly 9K and 76K tokens. The numbers below are **decode tokens/s**.

| Round | Microbatch | DSpark maximum | Short | Medium | Long |
|---|---:|---:|---:|---:|---:|
| 1 | 1,024 | 2 | 58.9 | 58.2 | 48.4 |
| 1 | 2,048 | 3 | 51.5 | 34.3 | 24.1 |
| 1 | 2,048 | 4 | 47.3 | 31.3 | 24.9 |
| 2 | 1,024 | 2 | 58.8 | 58.2 | 48.3 |
| 2 | 1,024 | 1 | 57.9 | 54.2 | 36.0 |

Round 1 changed both microbatch and draft length in the candidate configurations shown. With the larger microbatch we also observed long prefill fall from 1,068 to 723 tok/s. We cannot isolate the effect of three or four drafts at 1,024 from those runs. Round 2 held the microbatch fixed. Reducing the maximum to one cost 25.5% of long-input decode throughput. No alternative advanced to the final validation round.

## Checking the numbers

Run `python3 summarize.py` from this folder. The [script](summarize.py) checks for missing or duplicate rows, pools tokens over elapsed time for rates, and takes the median of each Qwen prompt's three prefill times.

* [ornith.csv](ornith.csv) contains 28 request timings. Blank prefill fields mark the cached repeats where the logger omitted prefill measurements.
* [muse.csv](muse.csv) contains 50 request timings. Blank fields were not collected in that test.
* [qwen38.csv](qwen38.csv) contains 48 request timings. We compared the generated text locally and excluded it from the export.
* [inkling.csv](inkling.csv) contains the five rounded group summaries from the two screening rounds. Per-request timings are unavailable in this export.

The DXP memory, retrieval and numerical checks are from the measurement notes. The CSVs support recalculating the speed comparisons. They do not include model weights, server logs or prompt text.
