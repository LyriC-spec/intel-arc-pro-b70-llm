# SYCL patches for llama.cpp b13537

Nine patches in two groups. The fixes stand alone. The speed patches go on top of them, in
order.

```bash
git clone https://github.com/ggml-org/llama.cpp && cd llama.cpp
git checkout b13537
git am /path/to/b13537/fixes/*.patch     # bug fixes only, or
git am /path/to/b13537/speed/*.patch     # ... and then these as well
```

Build the SYCL backend as usual (`-DGGML_SYCL=ON -DGGML_SYCL_TARGET=INTEL`). We also use
`-DGGML_SYCL_F16=ON -DGGML_SYCL_DNN=ON -DGGML_SYCL_DEVICE_ARCH=bmg-g21`.

AI-assisted code: written and reviewed with AI assistants, measured on our own card.
Provided as is, without support. License MIT, as llama.cpp.

## Bug fixes

These are not about the B70. They concern operations that the SYCL backend claims to
support but computes wrongly or aborts on. We only have Arc Pro B70 cards; for patch 0003
[a user reported the same failure and the same fix on an Arc B580](https://github.com/ggml-org/llama.cpp/issues/35541).

| Patch | Problem in b13537 | Upstream issue |
|---|---|---|
| `0001` ARGMAX, CROSS_ENTROPY_LOSS | abort on inputs with gaps between rows; ARGMAX gives −1 for rows that are all −inf; data race in the row sum | [#35537](https://github.com/ggml-org/llama.cpp/issues/35537), submitted as draft [PR #35770](https://github.com/ggml-org/llama.cpp/pull/35770) |
| `0002` LEAKY_RELU, XIELU, SQR, SQRT, SIN, COS, LOG | **wrong values without an error** on inputs with gaps between rows | [#35537](https://github.com/ggml-org/llama.cpp/issues/35537), same draft [PR #35770](https://github.com/ggml-org/llama.cpp/pull/35770) |
| `0003` SOFT_MAX | **wrong values without an error** for some row widths, for example 496 and 1000 | [#35541](https://github.com/ggml-org/llama.cpp/issues/35541), submitted as [PR #35708](https://github.com/ggml-org/llama.cpp/pull/35708) (open) |
| `0004` `supports_op` and shapes | several operations abort on inputs they claim to support; they now run on the CPU. Also TIMESTEP_EMBEDDING with an odd dim, SSM_CONV with padded sequences, PAD_REFLECT_1D above 2^31 work items | ARGSORT in #35537 and PR #35770, the rest is not reported |

None of the language models we run hits these cases. We found them with
`test-backend-ops`, which aborts on `b13537` with SYCL.

**Not included:** IM2COL with a bf16 destination also aborts the test run. That fix is
someone else's work, see upstream [PR #35496](https://github.com/ggml-org/llama.cpp/pull/35496).
With it and all nine patches our build passes 26,051 of 26,051 operation tests.

## Speed patches

Tested on the Arc Pro B70 (`bmg-g21`) only. Numbers: [docs/benchmarks.md](../../../docs/benchmarks.md).

| Patch | What it does | Where it helps |
|---|---|---|
| `0005` determinism and limits | puts oneDNN into deterministic mode; binary operations accept only the type combinations the kernel computes; `get_rows` starts at most 2^28 work items at once | same output on every run. No gain in speed |
| `0006` MLA decode | zero-copy oneMKL attention for 1 to 4 tokens, q8_0 slice products in one ESIMD kernel, fused top-k with a selection bias | GLM-4.7 Flash decode +78 to +222 % |
| `0007` flash attention for head size 256 | XMX kernel for one query token from 64K cells on, f16 KV only | decode at 80K: Ornith 1.5 +11 %, Qwen3.8 +6 % |
| `0008` Inkling 2 | attention with an indexed bias in the MKL kernel for prompts | Inkling 2 prefill +36 % (9K), +88 % (80K) |
| `0009` shared compute buffers | a buffer shared by several contexts no longer throws away the graphs of the others; one mask for several sequences | speculative decoding with a draft model |

Nemotron 3.5 decodes 5 to 10 % faster with all patches together. We have not isolated which
one does it. The percentages above are from the whole set too, assigned to the patch that
touches the path.

### Switches

Set as environment variables.

| Switch | Default | Patch |
|---|---|---|
| `GGML_SYCL_DNNL_DETERMINISTIC` | 1 | 0005 |
| `GGML_SYCL_BINBCAST_GUARD` | 1 | 0005 |
| `GGML_SYCL_GETROWS_CHUNK` | 1 | 0005 |
| `GGML_SYCL_MLA_DECODE_MIN_KV` | 256 (0 = off) | 0006 |
| `GGML_SYCL_MM3D_MAX_COLS` | 8 (0 = off) | 0006 |
| `GGML_SYCL_TOPK_BIAS` | 1 | 0006 |
| `GGML_SYCL_FA_XMX_D256` | **0**, we set 1 | 0007 |
| `GGML_SYCL_FA_XMX_D256_MIN_KV` | 65536 | 0007 |
| `GGML_SYCL_FA_INDEXED_MKL` | 1 | 0008 |
| `GGML_SYCL_MM_SMALL_F32` | **0**, we set 1 for Inkling 2 | 0008 |
| `GGML_SYCL_INKLING_CHAINS` | **0**, we set 1 for Inkling 2 | 0008 |
| `GGML_SYCL_SHARED_REUSE` | 1 | 0009 |

## What was tested

* The build we measured and use every day is all nine patches plus PR #35496.
* The published files are that code, split by topic, with the comments translated to
  English. The split adds up to the same source, line by line, apart from comments and
  log texts.
* Both sets were built from these files on a clean `b13537` (icpx 2026.1, IGC 2.41.5) and run
  on the card on 2026-12-23 with `test-backend-ops -b SYCL0`:
  * fixes only: the 24 affected operations, three times each, all tests passed (3,190 per round)
  * all nine: every operation except IM2COL and IM2COL_3D, 23,877 of 23,877 tests passed.
    IM2COL to bf16 needs PR #35496, see above
* Speed of the build with all nine patches, checked with Inkling 2 Mini and Muse Glimmer 1.5
  in `llama-bench`: within 1 % of the table in [docs/benchmarks.md](../../../docs/benchmarks.md).
* The upstream tests do not cover every case we fixed. We checked the rest (rows with gaps, the
  affected SOFT_MAX widths) with our own test cases, which are not part of these files.
* Not tested: other Intel GPUs, other compilers, single patches out of order.
