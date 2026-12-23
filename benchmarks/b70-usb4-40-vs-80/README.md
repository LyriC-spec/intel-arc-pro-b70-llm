# Intel Arc Pro B70 eGPU over USB4 at 40 and 80 Gbit/s

**When does the faster port help with local LLMs?** On this MS-02 Ultra the front port saved about **3 seconds per Qwen3.8 27B startup** and **5 seconds to the first token** when some Ornith expert weights were in system RAM. Once generation started, the difference between ports was less than 1% in every profile by median decode rate.

[96 measurements as CSV](runs.csv) · [Settings, model hashes and test procedure](method.md) · [Run the analysis](summarize.py) · [Other B70 benchmarks](../../README.md)

See also [Qwen4 with its per-layer embedding table in system RAM](../qwen4-ple-usb4/README.md) on the same two units.

Measured on 23 December 2026 with two ASRock Arc Pro B70 32 GB cards in separate Aoostar AG03 enclosures. The rear port negotiated 40 Gbit/s (Thunderbolt 4), the front port 80 Gbit/s (Thunderbolt 5). We used llama.cpp b13537 with our v20 patches and SYCL. One GPU ran at a time. Both cards stayed in place, so differences can also reflect the two controllers, individual GPUs, cables or enclosures. We did not test a card in an internal slot.

## Copying data and starting Qwen3.8

| Test | Rear 40 | Front 80 | Median change within pairs |
|---|---:|---:|---:|
| Host → GPU, pinned memory | 3.069 GB/s | 5.911 GB/s | 92.6% faster |
| GPU → host, pinned memory | 4.000 GB/s | 6.227 GB/s | 55.7% faster |
| Fresh server to ready, 19.87 GB GGUF | 8.74 s | 5.71 s | 34.7% less time |

The GPU was awake and the file was in the host cache. We timed a new server process for each startup. The faster connection nearly doubled host-to-GPU throughput. Server startup includes other work, so it did not halve the wait.

## Qwen3.8 27B with the model in VRAM

Each cell gives **rear / front** medians, six runs per port. Each request generated 200 tokens. Time to first token (TTFT) and total time start with the request to an already loaded model. MTP lets the model propose up to three more tokens at a time.

| Input tokens | MTP | Prompt tok/s | TTFT (s) | Decode tok/s | Total (s) |
|---:|:---:|---:|---:|---:|---:|
| 9,500 | Off | 1,279 / 1,283 | 7.43 / 7.41 | 24.68 / 24.69 | 15.50 / 15.47 |
| 9,500 | On | 1,278 / 1,286 | 7.44 / 7.39 | 51.05 / 51.23 | 11.33 / 11.27 |
| 86,000 | Off | 1,015 / 1,025 | 84.78 / 83.90 | 19.00 / 19.03 | 95.26 / 94.36 |
| 86,000 | On | 967 / 990 | 88.96 / 86.90 | 30.78 / 30.93 | 95.43 / 93.35 |

For the shorter input, enabling MTP saved about four seconds on either port. For 86,000 input tokens, processing the prompt dominated the wait. The faster decode with MTP barely changed the total on the rear port. The prompt was a synthetic table, and draft acceptance depends on the text.

## Ornith 1.5 35B with and without expert weights in RAM

Both configurations used the same Q5_K_M file, 9,500 input tokens and 200 output tokens. The model fits on one B70. We deliberately moved 4,428 MiB of expert weights to the CPU in the second test to compare the same workload with different placement.

| Expert placement | Prompt tok/s, rear / front | TTFT (s), rear / front | Decode tok/s, rear / front | Total (s), rear / front |
|---|---:|---:|---:|---:|
| All on GPU | 3,599 / 3,618 | 2.64 / 2.63 | 100.35 / 100.91 | 4.63 / 4.60 |
| First 8 layers on CPU | 708 / 1,132 | 13.42 / 8.40 | 71.92 / 72.37 | 16.18 / 11.15 |

The difference appeared while processing the prompt. With eight layers of experts on the CPU, the first token arrived in **13.41–13.45 s** on the rear port and **8.39–8.43 s** on the front port. The front path saved 37.4% of the wait by paired median. Keeping the experts on the GPU saved more time than changing ports. This is one offload layout on one machine. CPU speed and software scheduling can also affect the result.

## Starting from a powered-off enclosure

We also collected [four wake-up observations](wake.csv) with Qwen3.8, MTP and 1,024 input tokens. We let the normal power manager switch off each idle enclosure and requested a wake before starting a fresh container and server. This is separate from the six-pair startup test above.

| Order | Port | Device ready (s) | Server startup (s) | Wake request to first token (s) |
|---|---|---:|---:|---:|
| 1 | Rear | 16.89 | 23.84 | 42.68 |
| 2 | Front | 16.41 | 9.69 | 27.83 |
| 3 | Front | 18.54 | 5.76 | 26.03 |
| 4 | Rear | 15.05 | 8.86 | 25.54 |

The first rear startup took much longer. Reversing the order did not reproduce that gap. The total includes device polling, container creation, prompt preparation and the first token. The file was read once before each two-run sequence, but actual cache residency and initialization costs were not controlled. Four observations are too few to recommend a port on wake latency alone.

## Energy and checks

The GPU energy counter showed **813 / 533 J** during server startup and **4,248 / 4,247 J** for the shorter Qwen request without MTP. With MTP the latter fell to **2,971 / 2,948 J**. These are medians over the monitored interval. The readings exclude host CPU and enclosure power. In particular, they cannot quantify total system energy when experts run on the CPU.

We alternated which port ran first. All 36 text pairs processed the full prompt with zero cached tokens and returned identical token IDs across ports within each pair. Changing MTP or expert placement changed the generated sequence. The comparisons across profiles therefore describe our specific prompts. No monitored PCIe error counter increased during the 96 runs.

For a machine that keeps one model in VRAM, these results give little reason to upgrade a working 40 Gbit/s setup for decode alone. For frequent model switches or prompts processed with part of the model on the CPU, the faster port is the one we would use.
