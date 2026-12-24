# Muse Glimmer 1.5 at up to 971K input tokens on one 32 GB Intel Arc Pro B70

[DFlash-2 at 256K and 512K](https://github.com/LyriC-spec/tesla-t4-llm-benchmarks/blob/main/benchmarks/muse-glimmer-1m/dflash15.md) compares 3 and 15 proposals. Three delivered faster long-context decode on this B70.

[Follow-up on a B70 and two Tesla T4s](https://github.com/LyriC-spec/tesla-t4-llm-benchmarks/tree/main/benchmarks/muse-glimmer-1m) (24 December 2026).
With two new synthetic inputs above one million tokens, both systems scored 14/14 twice.
The scripts, documents, host and build differ from the earlier test below.

**The 1M context configuration ran only with a Q8 (`q8_0`) KV cache in this setup.** The model weights were UD-Q4_K_XL throughout. We have no 1M f16 measurement. The longest f16 test used a 768K context.

The two 1M runs took **46–47 minutes** each. One scored 13/14 and the other 12/14. Our cutoff was at least 13 correct answers in **every** run. **512K was the largest Q8 configuration that passed.** We chose 256K for routine work and 512K for longer documents.

[Download the results table](results.csv) · [Other B70 measurements](../../docs/benchmarks.md)

## Reading a long document and asking a follow-up

The configured window and the number of input tokens are different. The largest prompts contained roughly 961,000–971,000 tokens. The elapsed time covers the initial request including generation. It is not a measurement of time to first token.

| Window | KV cache | Input tokens | Scores out of 14 | Prefill (tok/s) | Decode (tok/s) | Initial request (s) | Follow-up (s) |
|---|---|---:|---|---:|---:|---:|---:|
| 256K | f16 | 234K–239K | 14, 14, 14 | 807–814 | 21–24 | 312–318 | 7.8 |
| 256K | q8_0 | 236K–239K | 14, 14, 14 | 801–805 | 45–53 | 309 | 5.0 |
| 512K | f16 | 479K–487K | 14, 14 | 565¹ | 11.9¹ | 898¹ | 11.6 |
| 512K | q8_0 | 479K–487K | 13, 14 | 555–562 | 37.6–37.8 | 874–894 | 5.8 |
| 768K | f16 | 732K | 13, 14 | 408 | 9.2–9.4 | 1,848 | 17.9 |
| **1M** | **q8_0 only** | **961K–971K** | **13, 12** | **348–350** | **23–26** | **2,771–2,820** | **10.7** |

¹ At 512K f16, rates and initial duration are available for the second run only. The CSV preserves the reported ranges. Where the source gives one number, both bounds show that number. The follow-up column shows one observation per configuration.

At 1M, a follow-up took 10.7 seconds because the server retained the long prompt and processed just 159 new input tokens. All follow-ups were answered correctly. A fresh request that has to process the entire document again has a very different cost.

## What went wrong at 1M

We placed 12 lookup codes throughout a long document. Four entries also had an older code earlier in the text. Two extra questions asked for names absent from the document. Each correct answer earned one point. We fixed the threshold before testing.

Every error was a superseded code. The model found the relevant name but sometimes chose an obsolete value. It never invented an entry for either absent name. This matters when searching a long change log for the current setting. With only two runs at each larger size we cannot estimate a general error rate or attribute the errors to KV precision alone.

## Setup and memory

Measured 21–22 December 2026 on a Ryzen 9 7940HS mini PC with one Arc Pro B70 in a Minisforum AG02 over USB4, PCIe 4.0 ×2 inside the enclosure. We used the patched SYCL v19 build based on llama.cpp b13085, Muse Glimmer 1.5 30B UD-Q4_K_XL, DFlash-2 with up to three draft tokens, medium reasoning, temperature 1.0, top-p 0.95 and top-k 64.

We screened configurations using a 30.0 GiB ceiling on the sum of logged GPU buffers for the model, KV cache, compute and drafter. These are conservative estimates. The log counted a drafter compute buffer twice, overstating the sum by about 0.9 GiB at microbatch 1,024.

| Window | q8_0 (GiB) | f16 (GiB) |
|---|---:|---:|
| 128K | 20.24 | 21.05 |
| 256K | 21.42 | 22.93 |
| 512K | 23.90 | 26.68 |
| 768K | — | 30.43 at microbatch 1,024, 28.57 at 512 |
| 1M | 28.85 at microbatch 1,024, 26.84 at 512 | — |

The 768K f16 retrieval run used microbatch 512 to stay below the ceiling. Dashes mean no result. No new xe driver messages appeared during the test. The document was private, so we share the method and recorded aggregates only.
