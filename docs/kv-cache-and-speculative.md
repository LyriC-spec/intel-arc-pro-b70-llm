# KV cache type and speculative decoding

## KV cache: f16 or q8_0?

Measured 2026-11-13 on a `b12140`-based build, same prompts as elsewhere (~9.5K and
~86K tokens):

| Model | Decode short / 9.5K | Decode at 86–88K | Prefill | Memory |
|---|---|---|---|---|
| Qwen3.8 27B dense (MTP) | same | **q8_0 +23 to +34 %** (30.8–31.6 vs 23.0–26.8) | same | 128K: KV 4.3 vs 8.2 GB; net −3.4 GiB |
| Gemma 4 31B dense | same | **q8_0 +37 %** (18.1 vs 13.2) | same | 128K: −4.6 GiB |
| Ornith 1.5 35B MoE | q8_0 −2 % | −1.8 % | same | only 20 KiB/token in f16; saves 1 GiB |

At long context, dense models are bound by reading the KV cache. Since upstream added
a DPAS flash-attention kernel for quantized KV (#31125, in `b12140`), `q8_0` is no
longer expanded to f16 and half the bytes means more speed.

**This flipped.** In September, on an older build, f16 was 38 % *faster* than q8_0
at 128K, because q8_0 was expanded on every step. Any "f16 is faster" advice for
Intel older than November 2026 is outdated.

**Quality caveat:** after switching Qwen3.8 to q8_0 **and** 256K context, our tool-use
test dropped from 37/38 to 34/38. Back on f16 + 128K it was 37/38 and 36/38 again.
Both changed at once, so q8_0 is not proven guilty, but Qwen3.8 stayed on f16 at
128K. Gemma, Muse and Mistral run on q8_0; we did not compare their quality.

## Speculative decoding

| Method / model | Result |
|---|---|
| MTP, Qwen3.8 27B (head inside the GGUF) | n-max 3: **1.9×** at temperature 0 (40.2 vs 21.2 tok/s), 1.7× with normal sampling; n-max 2: 1.77×. Prefill −10 %. Drafts accepted: code 82–87 %, prose 47–66 % |
| MTP, Gemma 4 31B (separate Unsloth head) | **2.3×** (55.9 vs 24.2), at 88K 2.5× (46.0 vs 18.3). n-max 3 beats 4 (63 vs 54 % accepted) |
| MTP, Nemotron 3.5 Lightning (head in file) | short +33 %, mid +11 %, long +2 % |
| MTP, Ornith 1.5 35B (head in file) | n-max 1: +13 % short, nothing at 86K, prefill −9 to −12 %, +1.7 GiB at 256K. **Not used.** A retrained third-party head was not better |
| MTP, GLM-4.7 Flash (head converted by us) | +17 to +34 % on our patched build. Upstream `b12608` with MTP + ngram: 43.8 vs 40.8 short |
| DFlash 2 drafter (1.9B) for Qwen3.8 | n-max 3 on par with MTP (33.7 vs 34.1), n-max 5 slower, n-max 7 ran out of memory at 128K. **MTP kept** |
| DFlash drafter for Muse Glimmer 30B | **1.7×** (44.8 vs 25.7), 39.6 at 76K. n-max 6 loses |
| DSpark draft head for Inkling 2 Mini | n-max 2: +6.5 to +24 % (Q4: 57.5 vs 46.9 short, 37.9 vs 29.3 at 126K, tool-call edits 73 vs 45). n-max 3 slower. Costs ~2.7 GB |
| `ngram-mod` (n-match 16, n-min 16, n-max 64) | copy-heavy output: GLM 187–209 vs 38–41, Inkling 109–130 vs 43–45. Normal text: Inkling −2.4 %. With DSpark it lost at 126K. Kept on GLM only |

Observations:

* **Speculative decoding only became worth it after a fast small-batch path.** In
  September, before our small-batch MoE kernel, MTP gave Qwen3.8 +39–47 % and the MoE
  models only +4–11 %. Upstream has improved its own batching since.
* **MoE models with ~3B active parameters gain little** (Ornith, Nemotron at long
  context): the verification batch costs nearly as much as it saves.
* **GLM's MTP head** as produced by `convert_hf_to_gguf.py --mtp` is 3.83 GB (f16). Two
  of its tensors duplicate the main model's embedding and output; without them and in
  q8_0 it is 1.37 GB. llama.cpp loaded the slim head fine.
* **Measure speculation with the same text.** Throughput depends on how predictable
  the output is. Compare builds without speculation, or by time per verification
  step on texts with identical acceptance.

## Production entries

As of 25 December 2026. Muse Glimmer 30B 1.0 (UD-Q6_K_XL, 128K) was replaced by version 1.5. Nemotron 3.5
was removed on 24 December ([why](local-coding-models.md)); its row stays as a reference.

| Entry | Model / quant | Context | KV | Speculation | VRAM (buffer sum) |
|---|---|---:|---|---|---:|
| qwen38 | Qwen3.8 27B, Unsloth UD-Q5_K_M (19.9 GB) | 128K | f16 | MTP n-max 3 | ~29.0 GB |
| ornith15 | Ornith 1.5 35B (256 experts, 8 active), Q5_K_M (25.4 GB) | 256K | f16 | – | 29.3 GB |
| gemma4-31b | Gemma 4 31B, Unsloth QAT UD-Q4_K_XL (17.3 GB) + MTP head | 192K | q8_0 | MTP n-max 3 | 30.1 GB |
| muse1.5 | Muse Glimmer 1.5 30B, Unsloth UD-Q4_K_XL + DFlash 2 drafter, since 24 December also an image projector (1.7 GB file, not in the sum) | 256K | q8_0 | DFlash n-max 3 | [21.4 GiB](../benchmarks/muse-glimmer-1m/README.md) |
| qwen4 | Qwen4 35B-A3B, Unsloth UD-Q4_K_XL, PLE table in system memory | 256K | q8_0 | – | 28.1 GiB (peak) |
| mistral32 | Mistral Small 3.2 24B 2506, Q6_K (19.4 GB) | 128K | q8_0 | – | 30.2 GB |
| glm47 | GLM-4.7 Flash, Unsloth UD-Q5_K_XL (21.7 GB) + slim MTP head, `-ub 2048` | 128K | f16 | ngram-mod + MTP n-max 1 | 30.2 GB |
| inkling2-q4-256k | Inkling 2 Mini, Unsloth UD-Q4_K_XL (17.6 GB) + DSpark | 256K | f16 | DSpark n-max 2 | 30.6 GB |
| nemotron35 (removed) | Nemotron 3.5 Lightning 30B-A3B, UD-Q5_K_XL (30.4 GB) | 128K | f16 | MTP n-max 3 | 30.9 GB |

Long-context needle tests (a code word hidden in ~200K tokens of text), all
found: Nemotron at 212K (prefill 1,644 tok/s), Inkling 2 Mini Q4 at 197K (656 tok/s),
Mistral at 125K (714 tok/s). Counting and position questions over 190–240K tokens
were weak for Qwen and Gemma and better for Ornith.
