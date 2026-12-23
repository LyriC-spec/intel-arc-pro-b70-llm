# LLM inference on the Intel Arc Pro B70 — three months of measurements

Notes, numbers and working configurations from running `llama.cpp` (SYCL backend)
on an **Intel Arc Pro B70** (32 GB GDDR6, Battlemage) since September 2026: as
an eGPU over Thunderbolt/USB4, with power saving, and since December with two
cards behind one endpoint.

There is little first-hand B70 experience online yet. This is ours, including
what went wrong.

**[USB4 at 40 and 80 Gbit/s on two B70 eGPUs](benchmarks/b70-usb4-40-vs-80/README.md)** (23 December 2026).
With the model file cached, Qwen3.8 27B started in 8.74 vs 5.71 seconds.
Once loaded, it generated 24.68 vs 24.69 tok/s after 9,500 input tokens without MTP.
With expert weights from the first eight Ornith layers on the CPU, the first token arrived in 13.42 vs 8.40 s.
[Raw measurements](benchmarks/b70-usb4-40-vs-80/runs.csv) · [Settings and reproduction](benchmarks/b70-usb4-40-vs-80/method.md)

**Deutsche Kurzfassung:** [README.de.md](README.de.md)

> **About patches.** We run our own patch set on top of llama.cpp. Everything below
> either says "upstream" (what you can reproduce with plain llama.cpp) or "patched"
> (our build), and [docs/upstream-vs-patched.md](docs/upstream-vs-patched.md) shows
> the difference per model. Short version: on a current llama.cpp **most models need
> no patches at all**. The two exceptions, **GLM-4.7 Flash** (2–3× faster decode) and
> **Inkling 2 Mini** (faster prompt processing), are published as diffs in
> [patches/llama.cpp/](patches/llama.cpp/), as is, against `b12809`. The rest of our
> patch set stays private.
>
> **Correction (2026-12-23):** this page used to say that Inkling 2 Mini does not run on
> upstream SYCL. That was imprecise, and it is outdated: older builds ran it with
> attention on the CPU, very slowly, and since #34061 (merged 2026-12-12) upstream runs
> it on the card. Numbers: [docs/upstream-vs-patched.md](docs/upstream-vs-patched.md#inkling-2-mini-on-current-upstream).

## Headline numbers (upstream llama.cpp)

llama.cpp `b12809` plus two changes that are in upstream since `b13024` (GDN
replay #32944, frexpf-free FP8 conversion #33035). Measured 2026-11-27, one card,
flash attention on, everything on the GPU. German test prompts of ~9.5K and ~86K
tokens; decode = 200 tokens at temperature 0.

| Model | Quant | Context | KV | Speculation | Prefill 9.5K / 86K | Decode short / after 9.5K / at 86K |
|---|---|---:|---|---|---:|---:|
| Ornith 1.5 35B-A3B (MoE) | Q5_K_M | 256K | f16 | – | **3,312 / 2,567** | **104 / 97 / 63** |
| Nemotron 3.5 Lightning 30B-A3B | UD-Q5_K_XL | 128K | f16 | – | 2,460 / 2,133 | 107 / 102 / 69 |
| Qwen3.8 27B (dense) | UD-Q5_K_M | 128K | f16 | MTP, n-max 3 | 1,161 / 906 | 58 / 49 / 35 |
| Qwen3.8 27B (dense) | UD-Q5_K_M | 128K | f16 | – | 1,198 / 962 | 25 / 24 / 17 |
| Gemma 4 31B (dense) | Unsloth QAT UD-Q4_K_XL | 192K | q8_0 | MTP head, n-max 3 | 854 / 633 | 65 / 58 / 51 |
| Muse Glimmer 30B (dense) | UD-Q6_K_XL | 128K | q8_0 | DFlash, n-max 3 | 1,255 / 1,119 | 48 / 38 / 41 |
| Mistral Small 3.2 24B | Q6_K | 128K | q8_0 | – | –¹ | 27 / 24 / – |
| GLM-4.7 Flash 30B-A3B (MLA) | UD-Q5_K_XL | 128K | f16 | MTP + ngram-mod | 1,356 / 467 | 44 / 33 / **10** |

¹ The short prompt took 6.4 s; its token count with Mistral's tokenizer was not
recorded. At 125K context, prefill ran at 714 tok/s (patched build).

With our patches, GLM-4.7 Flash decodes at **91 / 79 / 34** instead of
44 / 33 / 10. For everything else the patched build is within ±2 % of upstream or
slightly slower. Inkling 2 Mini is not in this table: on `b12809` its attention ran on
the CPU. Current upstream runs it on the card. See
[docs/upstream-vs-patched.md](docs/upstream-vs-patched.md); the GLM and Inkling
parts are in [patches/llama.cpp/](patches/llama.cpp/).

Speculative decoding is the biggest lever on this card:

* **MTP** heads: Qwen3.8 27B **1.9×** (40 vs 21 tok/s at temperature 0), Gemma 4 31B
  with Unsloth's separate head **2.3×** (56 vs 24), 2.5× at 88K context.
* **DFlash** drafter for Muse Glimmer 30B: **1.7×**.
* **`ngram-mod`** for copy-heavy output (rewriting a file with small edits): GLM
  190–210 vs 38–41 tok/s.

Details: [docs/kv-cache-and-speculative.md](docs/kv-cache-and-speculative.md).

## What we learned

**The card wants a full 32 GiB BAR, or it is invisible.** With a smaller BAR the
xe driver may bind, but Level Zero refuses the card and `sycl-ls` shows only the
CPU. On Thunderbolt hosts this is an address-window problem, not a BIOS
checkbox. → [docs/hardware-egpu.md](docs/hardware-egpu.md),
[scripts/b70-egpu-init.sh](scripts/b70-egpu-init.sh)

**Loading and generation behave differently.** The earlier AG02 and Core X
test produced 44.9 and 45.0 tok/s with identical output. The
[new AG03 comparison](benchmarks/b70-usb4-40-vs-80/README.md) measures both transfer directions,
server startup, prompt processing and generation. Neither experiment included
an internal PCIe baseline.

**KV `q8_0` became faster than f16 in November.** Since upstream `b12140`, quantized
KV no longer gets expanded to f16. Dense models decode 23–37 % faster at 86K context
with `q8_0`. In September it was the other way round. Re-measure old rules on
every new build.

**Power saving works**: unload after 10 minutes idle, remove the card from PCI,
switch the enclosure off with a smart plug (69 W → 0 W at the wall). A request
wakes it; first answer after 18–27 s including model load.
→ [docs/operations.md](docs/operations.md), scripts in [scripts/](scripts/)

**Never SIGKILL a llama-server that is computing.** On this card it caused two GPU
engine resets 34 ms later. Hard stops of idle servers never did (80–90 times).

**It is power-limited, not thermally limited.** Sustained load sits at the 230 W
power cap. The hottest sensor is the VRAM (92 °C, limit 105), not the die (75 °C).

**llama.cpp does not fail when a model does not fit.** It spills to host memory via
the driver, reports "model loaded", and then runs at ~1 % speed. Keep at least
1.5 GiB of the 32 GB free and check the buffer sum in the log.

## Two cards behind one endpoint

Since December, two B70 (one per enclosure) are served by **one llama-swap** with
the `matrix` router: any two models at once, each on its own card. Every model
exists as two "twins" behind a `spillover` selector, so the same model can run on
both cards. A third concurrent request gets HTTP 429 immediately.

* Two different models in parallel cost nothing (40.7 alone vs 40.0–40.6 in
  parallel); the same model on both cards ran at 45.0 / 44.9 tok/s.
* Stock llama-swap may evict a model that is still computing when an idle one
  could go. Our fix (busy-aware eviction plus shared spillover counters, with tests)
  is in [patches/llama-swap/](patches/llama-swap/).
* A client that sends a small title request next to the first message would start
  the same model on the second card as well. A second patch keeps requests without
  tools on the twin that is already running, so selecting one model wakes one card.

Config: [examples/llama-swap-two-cards.yaml](examples/llama-swap-two-cards.yaml) (short,
two models) and [examples/llama-swap-two-cards-full.yaml](examples/llama-swap-two-cards-full.yaml)
(all 13 models we run, with sizes and notes).

## What is in this repository

| Path | Content |
|---|---|
| [docs/](docs/) | hardware and eGPU notes, KV cache and speculative decoding, operations, upstream vs patched |
| [examples/](examples/) | llama-swap configs for two cards (short and full) |
| [scripts/](scripts/) | eGPU init with full BAR, power-saving sleeper, wake-and-pick wrapper, systemd units |
| [patches/llama.cpp/](patches/llama.cpp/) | SYCL patches for GLM-4.7 Flash and Inkling 2 Mini (against `b12809`) |
| [patches/llama-swap/](patches/llama-swap/) | busy-aware eviction and side requests on the running twin (against v279) |

## Setup

| | |
|---|---|
| Card | Intel Arc Pro B70, 32 GB GDDR6 (32,656 MiB reported), PCI ID `8086:e223` |
| Host | Minisforum MS-02 Ultra (Core Ultra 9 285HX, 64 GB DDR5), Ubuntu Server 26.04, kernel 7.0, in-tree `xe` |
| Enclosures in the earlier tests | Minisforum AG02 (ASMedia USB4, PCIe Gen4 x4 inside); Razer Core X (Thunderbolt 3) |
| 40/80 Gbit/s test | Two ASRock B70s, each in an Aoostar AG03. [Separate setup and build](benchmarks/b70-usb4-40-vs-80/method.md) |
| Runtime | Intel compute runtime 26.35.39758, IGC 2.41.5, Level Zero loader 1.32, oneAPI 2026.1.3 |
| Serving | llama-swap in Docker, one `llama-server` per model |

Earlier (September–November) the card ran on other hosts: a UGREEN NAS with
Thunderbolt and a Ryzen mini PC (AMD USB4). Several lessons below come from there.

## Limitations

* **Small samples.** Most speed numbers are 2 starts per configuration, long-context
  numbers single runs. Our reporting threshold for "same" is ±2 %, which is not a
  proof of equivalence.
* **German test prompts.** Token counts differ between tokenizers (9,060–9,806
  tokens for the same short prompt).
* **Speculative decoding numbers depend on the text.** Compare builds only without
  speculation.
* **Quality** was checked with needle tests and a small internal tool-use test
  (19–76 decisions per run); none of it is a general ranking.
* **One card model, our own builds.** Runtime and IGC versions changed results by up
  to 20 % (see [docs/hardware-egpu.md](docs/hardware-egpu.md)).

**How this was produced.** Measured on our own hardware, scripted and analysed with
the help of AI assistants.

Corrections and data points from other B70 owners are welcome.

## Related

* Tesla T4 (16 GB) measurements: [tesla-t4-llm-benchmarks](https://github.com/LyriC-spec/tesla-t4-llm-benchmarks)

## License

MIT — see [LICENSE](LICENSE).
