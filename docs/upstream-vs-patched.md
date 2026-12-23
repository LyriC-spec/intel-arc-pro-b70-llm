# Upstream llama.cpp vs our patched build

We have carried our own patches on top of llama.cpp's SYCL backend since
September 2026. This page shows what they are worth, so you can judge what plain
llama.cpp gives you. Since December all of them are published in
[../patches/llama.cpp/](../patches/llama.cpp/).

**Current numbers (`b13537`, December) are in [benchmarks.md](benchmarks.md).** What is below is
the November measurement, kept as history. Compared with it, three things changed:

* Upstream runs Inkling 2 on the card and is as fast as our November build in decode.
* Upstream reads prompts for Nemotron much faster than our older builds did (about 3,560
  instead of 2,650 tok/s at 9K). We dropped the part of our patches that stood in the way.
* We removed more of our own code: the ESIMD and small-batch MoE kernels, the XMX MoE GEMM
  and most Inkling fusions. Upstream has equal or better versions.

## The measurement (2026-11-27)

Three builds on the same base, `b12809`:

* **U** ("upstream"): `b12809` + GDN replay (#32944) + a frexpf-free FP8 conversion.
  Both additions are in upstream since `b13024`, so U is what a current llama.cpp
  does.
* **P** ("patched"): U + our patch set.
* **Q**: P with all patch switches off (checks that the switches really isolate).

8 models, 64 server starts, all valid, no GPU resets. 2 starts per arm, long-context
values single runs. Decode = 200 tokens at temperature 0 after a ~105-token prompt
(short), after ~9.5K (mid), at ~86K (long). Prefill in tok/s for ~9.5K / ~86K tokens.

| Model | Upstream decode s / m / l | Patched decode s / m / l | Upstream prefill | Patched prefill | Patched vs upstream |
|---|---:|---:|---:|---:|---|
| GLM-4.7 Flash (MTP + ngram) | 43.6 / 33.0 / 9.6 | **90.8 / 78.6 / 34.1** | 1,356 / 467 | 1,350 / 466 | decode +108 / +138 / +255 % |
| Ornith 1.5 35B | 103.7 / 96.9 / 62.9 | 102.4 / 95.4 / 70.3 | 3,312 / 2,567 | 3,289 / 2,549 | long decode +12 %, rest ±2 % |
| Qwen3.8 27B, no speculation | 24.6 / 23.6 / 17.3 | 24.1 / 23.2 / 17.9 | 1,198 / 962 | 1,173 / 947 | long decode +3.5 %, prefill −2 % |
| Qwen3.8 27B, MTP | 58.3 / 49.0 / 34.6 | 57.3 / 48.5 / 35.4 | 1,161 / 906 | 1,137 / 893 | long decode +2.3 %, prefill −2 % |
| Gemma 4 31B, MTP | 65.2 / 57.5 / 51.0 | 64.5 / 56.4 / 50.3 | 854 / 633 | 844 / 627 | ±2 % |
| Muse Glimmer 30B, DFlash | 48.3 / 37.8 / 40.5 | 46.0 / 38.1 / 41.2 | 1,255 / 1,119 | 1,231 / 1,097 | short decode −4.8 % |
| Mistral Small 3.2 24B | 27.3 / 24.0 / – | 27.0 / 23.8 / – | – | – | ±2 % |
| Nemotron 3.5 30B-A3B, no spec² | 107.1 / 101.5 / 69.4 | 110.0 / 104.3 / 70.5 | 2,460 / 2,133 | 2,470 / 2,138 | short/mid +2.8 % |
| Inkling 2 Mini | attention on the CPU, not measured here³ | runs on the card | – | – | needed on `b12809`, see below for current upstream |

² Separate run the same day, against our next build.

³ This row used to say "does not run", which was imprecise. It ran, but with attention
on the CPU and therefore very slowly. Corrected 2026-12-23.

**Reading:**

* **On a current llama.cpp most models need no patches.** For Gemma, Muse, Mistral
  and Qwen with MTP the patched build is no faster, and the part of the patch set
  that cannot be switched off costs 1–2 % prefill.
* **GLM-4.7 Flash** (MLA attention, 576/512 head size) is the exception. Upstream
  decodes it at 10 tok/s at 86K; patched at 34.
* **Long context without speculation** gains a little (Ornith +12 %, Qwen +3.5 %) from
  our flash-attention kernel for head size 256.
* **Inkling 2 Mini** needs flash attention with an indexed per-head bias. Upstream SYCL
  reported it as unsupported up to and including `b13024`, so attention fell back to the
  CPU. Our November build without the patch decoded the large UD-Q8_K_XL file at 12–14 tok/s
  short and 4.2 tok/s after a 9K prompt; with the finished patch it was 35 after 9K. (This
  page used to say "4.2 before, 43 after"; the 43 was the smaller Q4 file, so the two did not
  compare.) **Upstream now supports this itself**, see the next section.

## Inkling 2 Mini on current upstream

Upstream SYCL supports the indexed bias since #34061 (merged 2026-12-12) and has its own
Inkling 2 graph fusions since #34401 (merged 2026-12-16). Thanks to the authors.

Measured 2026-12-20 on one card, plain `b13537` against our build of that time (`b13085` +
patches). UD-Q4_K_XL, 256K context, f16 KV, DSpark n-max 2, temperature 1.0, 2 starts per
build, tok/s:

| | Upstream `b13537` | Patched `b13085` | Upstream vs patched |
|---|---:|---:|---:|
| Prefill ~9.5K | 952 | 1,268 | −25 % |
| Prefill ~86K | 502 | 931 | −46 % |
| Decode short | 58.0 | 56.1 | +3 % |
| Decode after ~9.5K | 56.6 | 52.8 | +7 % |
| Decode at ~86K | 44.6 | 46.6 | −4 % |

So **you do not need our patch to run Inkling 2 on this card any more.** Decode is
close (−4 to +7 %); our build reads prompts faster. The published `b12809/inkling2-sycl.patch`
is for `b12809` only. For `b13537` use
[patch 0008](../patches/llama.cpp/b13537/), which gives 1,295 / 945 tok/s prefill.

## What the patches do (one sentence each)

| Area | What it does | Measured gain | Published |
|---|---|---|---|
| MLA decode | Routes decode attention of MLA models through a copy-free oneMKL path instead of the generic tile kernel. | GLM decode mid +47 %, long +211 % | `b12809/glm47-sycl.patch` |
| Batched 3D mat-mul | One kernel launch for many small slices instead of a loop per slice. | GLM +32 to +64 % | `b12809/glm47-sycl.patch` |
| Small-batch MoE | Fused MoE mat-vec for 2–32 tokens: the verification steps of speculative decoding. | GLM +25 to +47 %; GLM with MTP 91 vs 62 tok/s with upstream's scheduler | `b12809/glm47-sycl.patch` |
| Expert selection with bias | Fused top-k with routing bias (GLM). | +2 to +5 % | `b12809/glm47-sycl.patch` |
| ESIMD MoE decode | ESIMD kernel for single-token MoE decode. | +2 to +4 % | `b12809/glm47-sycl.patch` |
| XMX flash attention, head 256 | Matrix-engine flash-attention kernel for one query token at ≥ 64K KV, f16 KV only. | Ornith long decode +13 %, Qwen without MTP +5 % | patch 0007 |
| Deterministic oneDNN | Puts oneDNN into deterministic mode. | No cost. Without it, two identical runs at 83K produced different texts | patch 0005 |
| Inkling support | Flash attention with indexed per-head bias, NVFP4 experts in the XMX GEMM, fused graph chains. | on `b12809`: attention on the card instead of the CPU; chains +4–8 % prefill, +11–15 % decode | `b12809/inkling2-sycl.patch` (on top of the GLM patch) |

The published patches were cut out of the measured build and compile on `b12809`; the
split patches themselves were not re-measured on the card. Details and switches:
[../patches/llama.cpp/b12809/README.md](../patches/llama.cpp/b12809/README.md).

**Dropped over time**, because upstream caught up or the gain was not there:

* Our MoE prefill GEMM on XMX doubled MoE prefill in September. Upstream's grouped
  XMX MoE GEMM (#30156, #31428) overtook it by November (3,153 vs 2,337 tok/s on
  Ornith).
* A Q8_0 mat-vec ESIMD path brought nothing on `b12809`.
* A revert of an upstream fused RMS-norm cost 1–3 % with no proven accuracy benefit.
* GDN replay and the frexpf fix are now upstream (`b13024`).

**Our rule since November:** a patch stays only if it brings speed, stability or
accuracy, or makes a model run at all. That is weighed against the cost of carrying it
through every upstream update.

## Earlier comparisons

The gap used to be much larger:

| Date / upstream build | Unpatched vs patched |
|---|---|
| 2026-10-18, `b11716` | Qwen3.8 decode at 32K −15 %, Ornith prefill −17 to −25 % without patches |
| 2026-11-06, `b12140` | Qwen3.8 27B Q6 decode at 32K 16.1 vs 19.0 (−15 %); Ornith Q6_K prefill −23 to −27 % |
| 2026-11-21, `b12608` | GLM decode 41 / 34 / 14 at short / 9K / 83K vs 71 / 61 / 25 patched (without drafter). Qwen3.8 with MTP: **upstream 8–12 % faster** than our then-current build |
| 2026-11-27, `b12809` | table above |

Upstream SYCL improved fast in autumn 2026. Check it again before you go for local
patches.

## Notes for your own upstream builds

* `GGML_SYCL_ENABLE_GRAPH=1` gave upstream `b12608` +2 to +8 %. In September, on an
  older build, it slowed a dense Gemma by 25 % and crashed. Measure it on your build.
* After upstream #31871 a `frexpf` call ended up in device code, and ahead-of-time
  builds did not start on the card ("No device image found for external symbol
  frexpf"). Fixed in upstream since #33035. Before testing a new build on a card in use,
  check `libggml-sycl.so` for imported device symbols.
* Running the full `test-backend-ops` of an unpatched upstream build on our card
  caused GPU engine resets twice (once when upstream advertised `f8_e4m3` support and
  a kernel read the data as f16). Run targeted op groups instead.
