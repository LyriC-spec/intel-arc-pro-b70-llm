# LLM inference on the Intel Arc Pro B70 — three months of measurements

Notes, numbers and working configurations from running `llama.cpp` (SYCL backend)
on an **Intel Arc Pro B70** (32 GB GDDR6, Battlemage) since September 2026: as
an eGPU over Thunderbolt/USB4, with power saving, and since December with two
cards behind one endpoint.

There is little first-hand B70 experience online yet. This is ours, including
what went wrong.

**[Tuning Ornith, Muse, Qwen3.8 and Inkling on the B70](benchmarks/b70-tuning-2027-01/README.md)** (1–2 January 2027). Ornith 1.5 generated 210 instead of 146 tok/s on short prompts. At 86K input tokens, slower prefill offset most of the gain. Variable-length DFlash-2 drafts improved Muse decode by 7.3%. Two SYCL changes cut short-prompt prefill time by 25–26% with Qwen3.8 27B. Inkling kept its smaller microbatch and two DSpark draft tokens. Includes 126 request timings and the Inkling screening results.

**[JF3Env's SYCL kernels merged with our build](benchmarks/merged-sycl-build/README.md)** (30 December 2026). Compared with our previous patched build, Qwen4 decodes at 246 instead of 113 tok/s after 9K input tokens and reads 86K at 2,189 instead of 1,308 tok/s. The new Qwen4 kernels are [JF3Env's](https://github.com/ggml-org/llama.cpp/issues/35954). Six models, including what got slower.

**[Do four Qwen models still call a retired Python API at 240K?](benchmarks/dual-b70-usb4-80b/api-revisions/README.md)** (29 December 2026). Next Instruct used a retired function twice in four long tasks. Coder-Next used the current API in all 24 implementations. The report separates stale calls, missing imports and Markdown fences.

**[Qwen3-Coder-Next at 512K and one million tokens](benchmarks/dual-b70-usb4-80b/coder-yarn/README.md)** (28 December 2026). YaRN and Q8 K/V fit on two B70 cards at a 47,53 split. At one million tokens it decoded at 16.44 tok/s but got 16 of 28 fields right. Qwen4 got all 28.

**[Qwen3-Coder-Next vs Qwen4-35B on two B70 cards](benchmarks/dual-b70-usb4-80b/coder-next/README.md)** (28 December 2026). Both solved two of six programming tasks directly and four after removing Markdown fences. On the two longest identical logs Coder-Next returned seven old codes and Qwen4 returned none.

**[Qwen4-35B at 512K and one million tokens on two B70 cards](benchmarks/dual-b70-usb4-80b/long-qwen4/README.md)** (28 December 2026). All 16 revisions were correct. One unchanged location was wrong at 512K. At a million tokens both lists were perfect and took about 70 minutes each with FP16 K/V.

**[Dense vs MoE on two B70 cards](benchmarks/dual-b70-usb4-80b/dense-vs-moe/README.md)** (27 December 2026). Qwen3.8-27B and Qwen4-35B both found all 120 revisions in 30 identical journals. On the two longest texts Qwen4 finished in 298 seconds on average and the 27B in 472. Qwen3-Next-80B took 247 seconds and missed seven of eight revisions on those texts.

**[When does Qwen3-Next 80B return an earlier code?](benchmarks/dual-b70-usb4-80b/revision-test/README.md)** (26–27 December 2026). At 32K, 64K, 96K, 112K and 120K the model picked up every revision. At 128K it returned all four previous codes in one journal and got the other three journals right.

**[One 80B model across two B70 eGPUs over USB4 and USB4 v2](benchmarks/dual-b70-usb4-80b/README.md)** (26 December 2026). A 16K Qwen3-Next-80B-A3B lookup took **11.92 s** with a 1:1 layer split versus **70.68 s** on the front card with CPU expert offload. With Qwen4, one B70 finished sooner. Includes the 256K context check, request data and replay scripts.

**[Qwen4-35B-A3B with a 256K context](benchmarks/qwen4-mtp-dflash-256k/README.md)** (26 December 2026). After 240K input tokens, the B70 generated the list at **84.89 tok/s** with DFlash-2 Q8 and three proposals. Two T4s reached **71.11 tok/s** with seven MTP proposals. Input processing dominated the time to a complete answer on a fresh document.

**[Qwen4-35B-A3B on one B70 and two T4s with MTP and DFlash-2](benchmarks/qwen4-mtp-dflash/README.md)** (26 December 2026). With seven MTP proposals, one B70 over USB4 v2 generated the list at 171.08 tok/s after 4K input tokens versus 95.09 on two T4s. At 120K the T4s led decode at 82.56 versus 65.70 tok/s. The B70 processed the input faster and finished the entire request 37 seconds sooner.

**[Qwen3.8-27B with MTP and DFlash-2 on one B70 and two Tesla T4s](benchmarks/qwen38-mtp-dflash/README.md)** (26 December 2026).
After 120K input tokens, MTP with seven proposals decoded at 45.67 tok/s on the B70
over USB4 v2 and 32.78 on the pair. For the whole lookup including input processing,
the B70 took 208 s with DFlash Q4 and three proposals. The T4s did best at 457 s
with speculation off. [Eight modes compared](benchmarks/qwen38-mtp-dflash/paired.csv).

[3 vs 15 draft tokens at 256K and 512K](https://github.com/LyriC-spec/tesla-t4-llm-benchmarks/blob/main/benchmarks/muse-glimmer-1m/dflash15.md). With 15 proposals,
the T4 pair decoded 49% and 20% faster, while the B70 decoded 23% and 43% slower.

**[Muse Glimmer 1.5 with DFlash-2 at one million input tokens](https://github.com/LyriC-spec/tesla-t4-llm-benchmarks/tree/main/benchmarks/muse-glimmer-1m)** (24 December 2026).
Two 16 GB T4s decoded at 9.64 tok/s and one Arc Pro B70 at 22.86 tok/s
with a Q8 KV cache. Both scored 14/14 twice on the synthetic lookup task.
The first request took about 119 minutes on the pair and 48 minutes on the B70.

**[USB4 at 40 and 80 Gbit/s on two B70 eGPUs](benchmarks/b70-usb4-40-vs-80/README.md)** (23 December 2026).
With the model file cached, Qwen3.8 27B started in 8.74 vs 5.71 seconds.
Once loaded, it generated 24.68 vs 24.69 tok/s after 9,500 input tokens without MTP.
With expert weights from the first eight Ornith layers on the CPU, the first token arrived in 13.42 vs 8.40 s.
[Raw measurements](benchmarks/b70-usb4-40-vs-80/runs.csv) · [Settings and reproduction](benchmarks/b70-usb4-40-vs-80/method.md)

**[Qwen4 with its per-layer embedding table in host RAM](benchmarks/qwen4-ple-usb4/README.md)** on the same two B70 cards.
The 80 Gbit/s port saved 3.71 seconds per server start and 0.30 seconds to the first
token with 86,000 input tokens on a loaded model (median paired savings).
[Raw measurements](benchmarks/qwen4-ple-usb4/runs.csv) · [Settings](benchmarks/qwen4-ple-usb4/README.md#hardware-build-and-model)

[How many Qwen4 expert layers fit on one B70?](docs/qwen4-expert-offloading.md)
All 41 fit with the embedding table in host RAM. Moving the experts to the CPU
reduced generation from 73.9 to 38.8 tok/s in our 7 December test.

[Muse Glimmer 1.5 at up to 971K input tokens](benchmarks/muse-glimmer-1m/README.md)
ran on one B70. The 1M window worked only with a Q8 KV cache in this setup.
It scored 13/14 and 12/14. The largest Q8 window to pass both runs was 512K.

**[Which local model for coding?](docs/local-coding-models.md)** Five models on small projects with hidden tests
(24 December 2026). Muse Glimmer 1.5 solved 18 of 18 in 820 s, Qwen4 17 of 17 in 1,458 s.

**[AG02 at PCIe x2 on an AMD USB4 host](docs/hardware-egpu.md#ag02-on-an-amd-usb4-host-pcie-x2-instead-of-x4)**:
a cross-test with two cards, two enclosures and two hosts (24 December 2026).

**Deutsche Kurzfassung:** [README.de.md](README.de.md)

> **About patches.** Everything below either says "upstream" (what you can reproduce with
> plain llama.cpp) or "patched" (our build). Short version: on a current llama.cpp **no
> model here needs a patch to run**, and most gain nothing from one. The clear exceptions
> are **GLM-4.7 Flash** (1.8 to 3.2× faster decode) and **Inkling 2 Mini** (36 to 88 % faster
> prompt processing). All our llama.cpp patches are in
> [patches/llama.cpp/b13537/](patches/llama.cpp/b13537/): four bug fixes that should matter
> for any Intel GPU, and five for speed, tested on this card only.
>
> **Correction (2026-12-23):** this page used to say that Inkling 2 Mini does not run on
> upstream SYCL. That was imprecise, and it is outdated: older builds ran it with
> attention on the CPU, very slowly, and since #34061 (merged 2026-12-12) upstream runs
> it on the card.

## Headline numbers (upstream llama.cpp)

Plain llama.cpp `b13537`, no patches. Measured 2026-12-20 through `llama-server`, one card,
flash attention on, everything on the GPU. German prompts of about 9K and 80K tokens (the
count depends on the tokenizer), answers of up to 700 tokens, mean of two starts, tok/s.

| Model | Quant | Context, KV | Speculation | Prefill 9K / 80K | Decode short / 9K / 80K |
|---|---|---|---|---:|---:|
| Ornith 1.5 35B-A3B | Q5_K_M | 256K, f16 | – | 3,321 / 2,542 | 111.0 / 103.1 / 65.6 |
| Nemotron 3.5 Lightning 30B-A3B | UD-Q5_K_XL | 128K, f16 | MTP | 3,560 / 2,549 | 117.6 / 122.0 / 67.0 |
| Inkling 2 Mini | UD-Q4_K_XL | 256K, f16 | DSpark, n-max 2 | 952 / 502 | 58.0 / 56.6 / 44.6 |
| GLM-4.7 Flash 30B-A3B | UD-Q5_K_XL | 128K, f16 | MTP + ngram-mod | 1,386 / 478 | 54.5 / 39.3 / 10.0 |
| Qwen4 35B-A3B¹ | UD-Q4_K_XL | 256K, q8_0 | – | 531 / 872 | 64.1 / 65.5 / 52.2 |
| Muse Glimmer 1.5 30B | UD-Q4_K_XL | 128K, q8_0 | DFlash 2, n-max 3 | 1,258 / 1,119 | 58.3 / 60.8 / 52.6 |
| Qwen3.8 27B | UD-Q5_K_M | 128K, f16 | MTP, n-max 3 | 1,183 / 907 | 51.8 / 53.9 / 32.3 |
| Gemma 4 31B | QAT UD-Q4_K_XL | 192K, q8_0 | MTP, n-max 3 | 849 / 630 | 60.1 / 61.8 / 47.9 |
| Mistral Small 3.2 24B | Q6_K | 128K, q8_0 | – | 1,460 / 864 | 27.2 / 24.0 / 13.6 |

¹ Qwen4 keeps its per-layer embedding table (11 GB) in system RAM. That slows prompt
processing down, and it depends on the host.

With our patches: GLM-4.7 Flash decodes at **98 / 82 / 32**, Inkling 2 Mini reads at
**1,295 / 945**. Both builds side by side, and `llama-bench` numbers that you can compare
with your own card: [docs/benchmarks.md](docs/benchmarks.md).

Speculative decoding is the biggest lever on this card:

* **MTP** heads: Qwen3.8 27B **1.9×** (40 vs 21 tok/s at temperature 0), Gemma 4 31B
  with Unsloth's separate head **2.3×** (56 vs 24), 2.5× at 88K context.
* **DFlash** drafter for Muse Glimmer 30B (version 1.0): **1.7×**.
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

**Power saving works**: unload after 5 minutes idle, a minute later remove the card from PCI,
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
(9 entries, with sizes and notes).

## What is in this repository

| Path | Content |
|---|---|
| [docs/](docs/) | benchmarks, coding models, hardware and eGPU notes, KV cache and speculative decoding, operations, upstream vs patched |
| [examples/](examples/) | llama-swap configs for two cards (short and full) |
| [scripts/](scripts/) | eGPU init with full BAR, power-saving sleeper, wake-and-pick wrapper, systemd units |
| [patches/llama.cpp/b13537/](patches/llama.cpp/b13537/) | SYCL bug fixes and speed patches (against `b13537`) |
| [patches/llama.cpp/b12809/](patches/llama.cpp/b12809/) | the older GLM-4.7 Flash and Inkling 2 patches |
| [patches/llama-swap/](patches/llama-swap/) | busy-aware eviction and side requests on the running twin (against v279) |

## Setup

| | |
|---|---|
| Card | Intel Arc Pro B70, 32 GB GDDR6 (32,656 MiB reported), PCI ID `8086:e223` |
| Host | Minisforum MS-02 Ultra (Core Ultra 9 285HX, 64 GB DDR5), Ubuntu Server 26.04, kernel 7.0, in-tree `xe` |
| Enclosures in the earlier tests | Aoostar AG02 (ASMedia USB4, PCIe Gen4 x4 inside); Razer Core X (Thunderbolt 3) |
| 40/80 Gbit/s test | Two ASRock B70s, each in an Aoostar AG03. [Separate setup and build](benchmarks/b70-usb4-40-vs-80/method.md) |
| Runtime | Intel compute runtime 26.35.39758, IGC 2.41.5, Level Zero loader 1.32, oneAPI 2026.1.3 |
| Serving | llama-swap in Docker, one `llama-server` per model |

The December tests on a third B70 used a Ryzen mini PC (7940HS, 32 GB,
USB4, link at x2). The 40/80 Gbit/s comparison and the paired Qwen3.8 tests above used the MS-02 Ultra.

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
  (19–76 decisions per run), and small coding projects ([results](docs/local-coding-models.md)); none of it is a general ranking.
* **One card model, our own builds.** Runtime and IGC versions changed results by up
  to 20 % (see [docs/hardware-egpu.md](docs/hardware-egpu.md)).

**How this was produced.** Measured on our own hardware, scripted and analysed with
the help of AI assistants.

Corrections and data points from other B70 owners are welcome.

## Related

* Tesla T4 (16 GB) measurements: [tesla-t4-llm-benchmarks](https://github.com/LyriC-spec/tesla-t4-llm-benchmarks)

## License

MIT — see [LICENSE](LICENSE).
