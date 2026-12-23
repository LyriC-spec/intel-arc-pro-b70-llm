# Older patches for b12809: GLM-4.7 Flash and Inkling 2

**Outdated.** For a current llama.cpp use [../b13537/](../b13537/). This page stays for the
measurements per switch.

Two parts of the patch set we ran on the Intel Arc Pro B70 in November 2026 (see
[../../../docs/upstream-vs-patched.md](../../../docs/upstream-vs-patched.md)).

| File | What it does | Applies to |
|---|---|---|
| [glm47-sycl.patch](glm47-sycl.patch) | fast decode for GLM-4.7 Flash (MLA attention, MoE) | b12809; also b13024 |
| [inkling2-sycl.patch](inkling2-sycl.patch) | on b12809: Inkling 2 attention on the card instead of the CPU, plus graph fusions | b12809 **after** glm47-sycl.patch; **not needed to run Inkling 2 on current upstream** |

```bash
git clone https://github.com/ggml-org/llama.cpp && cd llama.cpp
git checkout b12809
git apply /path/to/glm47-sycl.patch
git apply /path/to/inkling2-sycl.patch   # optional, needs the first one
git cherry-pick -n bf062c601             # upstream #33035, see below (fetch b13024 or later first)
```

Then build the SYCL backend as usual (`-DGGML_SYCL=ON -DGGML_SYCL_TARGET=INTEL`, we
also use `-DGGML_SYCL_F16=ON -DGGML_SYCL_DNN=ON -DGGML_SYCL_DEVICE_ARCH=bmg-g21`).

AI-assisted code, provided as is, without support. License MIT, as llama.cpp.

## Why the Inkling patch needs the GLM patch

Both change the MKL flash-attention kernel and its dispatcher. The Inkling code was
written on top of the MLA decode route and is interleaved with it, so separating them
would mean rewriting code that was tested in this form. Apply them in order.

## glm47-sycl.patch

GLM-4.7 Flash uses multi-head latent attention (K 576, V 512, 20 query heads per KV
head) and a MoE router with a selection bias. On upstream SYCL three things are slow:

* **Decode attention.** No fast kernel accepts the 576/512 shape for 1 to 4 query
  tokens, so it falls to the generic TILE kernel, whose time grows with the KV length
  (about 9 tokens/s at 83K context). The patch adds a zero-copy single-chunk mode to
  the MKL kernel: both GEMMs read the KV cache in place.
* **Sliced q8_0 products** (`wk_b`, `wv_b`, twice per layer). Upstream launches up to
  three kernels per head; with 20 heads that is 20 to 60 launches per product and about
  45 % of the decode time. The patch computes all slices in one ESIMD kernel.
* **MoE expert mat-vec for small token batches** (speculative decoding sends 2+
  tokens). Upstream fuses only single tokens; the patch extends the fused route to
  batches and adds an ESIMD variant for reordered K-quant experts.

Plus a fused top-k expert selection with the selection bias.

| Switch | Default | Part |
|---|---|---|
| `GGML_SYCL_MLA_DECODE_MIN_KV` | 256 | MLA decode route from this KV length on |
| `GGML_SYCL_MM3D_MAX_COLS` | 8 | sliced q8_0 product up to this many tokens |
| `GGML_SYCL_MM3D_ESIMD` | auto | rows per thread (1, 2, 4, 8, 16; 0 = simple kernel) |
| `GGML_SYCL_MM3D_THREADS` | 1280 | target thread count for the automatic choice |
| `GGML_SYCL_MOE_BATCH_MAX` | 32 | fused MoE route for batches up to this size (1 = upstream) |
| `GGML_SYCL_MOE_ESIMD` | 1 | ESIMD expert mat-vec (Q4_K, Q5_K, Q6_K, reordered) |
| `GGML_SYCL_MOE_ESIMD_MAX_KB` | 1024 | ESIMD only up to this many blocks per row |
| `GGML_SYCL_MOE_ESIMD_WG` | auto | threads per row pair (1, 2, 4) |
| `GGML_SYCL_TOPK_BIAS` | 1 | fused top-k with selection bias |

0 switches a part off. We run GLM-4.7 Flash with all defaults. MoE batch, MoE ESIMD and
top-k bias are not GLM-specific and are active for other MoE models as well.

### Measurements

B70, llama.cpp b12809, GLM-4.7 Flash Unsloth UD-Q5_K_XL, 128K context, KV f16, ubatch
2048, with our separately extracted MTP head (n-max 1) and `ngram-mod`; the same model
entry in every arm. Decode speed in tokens/s: short prompt / after 9.5K tokens / at
about 86K tokens. Two starts per arm, the 86K value from one start.

| Build | short | 9.5K | 86K |
|---|---:|---:|---:|
| upstream b12809 | 43.6 | 33.0 | 9.6 |
| patched, these switches off | 42.6 | 31.8 | 9.4 |
| patched, all on | 91.0 | 78.5 | 34.2 |

Value of each switch (patched build against the same build with only this switch off):

| Switch | short | 9.5K | 86K |
|---|---:|---:|---:|
| MLA decode | +3.4 % | +47.1 % | +211.3 % |
| MM3D | +64.4 % | +49.5 % | +32.0 % |
| MoE batch | +46.9 % | +46.8 % | +25.4 % |
| top-k bias | +2.0 % | +2.1 % | +5.0 % |
| MoE ESIMD | +2.3 % | +3.2 % | +4.3 % |

MoE ESIMD on Ornith 1.5 35B: +2.2 / +2.3 / +1.9 %. No switch changes prompt processing.

These numbers come from our full build (b12809 plus the whole patch set), not from a build
with only this file. The extracted patch compiles (see below) but was not measured on its
own on the card.

## inkling2-sycl.patch

Inkling 2 adds a relative-position bias to the attention through
`ggml_flash_attn_ext_add_indexed_bias` (upstream #32740). On b12809, and still on b13024,
upstream SYCL does not accept flash attention with an indexed bias, so the attention of
every layer runs on the CPU and the KV cache is copied to the host on every step. With
this patch it runs on the card.

**Update 2026-12-23:** upstream supports this itself since #34061 (merged 2026-12-12), and
has its own Inkling 2 fusions since #34401. See
[the comparison](../../../docs/upstream-vs-patched.md#inkling-2-mini-on-current-upstream).

* indexed bias inside the MKL softmax (prompt processing), otherwise through a dense
  per-head mask built in a pool buffer
* masks with a head dimension in the TILE, VEC and MKL kernels; attention sinks in MKL
* graph chain fusions for the Inkling ops (norm clip, SiTU activation, expert sum, loop
  control, short convolution, block mix, head, expert scale, bias mask)
* small f32 x f32 products in one kernel, SCALE on views, get_rows for short rows
* NVFP4 experts in the fused grouped GEMM (for files with NVFP4 experts)
* `src/models/inkling2.cpp`: partial revert of upstream #32948 (the earlier `mix()` and
  `control()` graph form), so that two of the chain fusions match again

| Switch | Default | Part |
|---|---|---|
| `GGML_SYCL_FA_INDEXED_BIAS` | 1 | indexed bias on the card (0 = rejected as upstream) |
| `GGML_SYCL_FA_INDEXED_MKL_MIN_Q` | 4 | MKL route from this many query tokens on |
| `GGML_SYCL_FA_HEAD_MASK` | 2 | 0 = no kernel, 1 = TILE only, 2 = TILE and MKL |
| `GGML_SYCL_FA_HEAD_MASK_VEC` | 1 | VEC kernel for single-token decode from this KV length on |
| `GGML_SYCL_FA_HEAD_MASK_MKL_MIN_KV` / `_MIN_Q` | 1024 / 32 | bounds of the MKL route |
| `GGML_SYCL_FA_BIAS_UNIFORM` | 1 | skip mask and index reads for chunks with a uniform bias |
| `GGML_SYCL_MKL_FA_CHUNK` | 8192 | KV cells per MKL chunk |
| `GGML_SYCL_INKLING_CHAINS` | 0 | master switch for all chain fusions |
| `GGML_SYCL_FUSE_<NAME>` | master | single chain: CLIP, SITU, ESUM, CTRL, CONV, MIX, HEAD, ESCL, REL_BIAS |
| `GGML_SYCL_MM_SMALL_F32` | 0 | small f32 products in one kernel |
| `GGML_SYCL_SCALE_STRIDED` | 1 | SCALE on non-contiguous tensors |

We run Inkling with `GGML_SYCL_INKLING_CHAINS=1 GGML_SYCL_MM_SMALL_F32=1`. The chains
are off by default because in an earlier version they also matched other MoE models and
changed their rounding slightly (KL divergence against CPU logits).

Measured in our full build only; the extracted patch compiles but was not measured on
its own.

## Build check of the published files

Built (compile only, no GPU in the container) on b12809 in an Intel oneAPI 2026.1 image with
IGC 2.41.5, targets `ggml-sycl`, `llama`, `llama-server`, `test-backend-ops`, our usual
CMake options (shared libs, SYCL F16, oneDNN, XMX, `GGML_SYCL_DEVICE_ARCH=bmg-g21`):

| Tree | Result |
|---|---|
| b12809 + glm47-sycl.patch | builds; no compiler warnings in the changed code |
| b12809 + glm47 + inkling2 | builds; one warning (`ggml_sycl_is_view_or_noop` without prototype) |

Both libraries still contain `frexpf` as an imported device symbol. That comes from
b12809 itself (F8-E4M3 conversion in device code, upstream #31871) and makes an
ahead-of-time build fail at its first copy operation on the card. With upstream commit
bf062c601 (#33035) applied on top, the symbol is gone; it applies cleanly after both
patches.

`test-backend-ops` was built, not run: running the whole suite on our only production
card has triggered GPU engine resets before.

## What is not in here

* GDN replay for the gated delta net (upstream #32944, merged on 1 December 2026)
* our F8-E4M3 conversion without `frexpf` (upstream has its own fix, #33035)
* the rest of our patch set (an XMX flash-attention decode kernel for head size 256,
  deterministic oneDNN, type guards, test fixes)
