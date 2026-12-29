# Running one 80B model across two Intel Arc Pro B70 eGPUs over USB4 and USB4 v2

**Two 32 GB B70 cards completed a 16K lookup in 11.92 seconds. One B70 on the faster port with CPU expert offload took 70.68 seconds.** Both ran the same Qwen3-Next-80B-A3B Instruct Q4_K_M file. At 16K, generation roughly doubled from 38.39 to 76.21 tokens/s. Most of the time saved came from processing the input.

![16K lookup time including generation, 88.18 seconds on the rear card with CPU, 70.68 seconds on the front card with CPU, 11.92 seconds on both cards](elapsed.svg)

[Per-request data](requests.csv) · [Two-run means](summary.csv) · [Launch commands](launch.sh) · [Replay](replay.py) · [Checksums](models.sha256) · [Chart source](plot.py)

## How we used the 64 GB

One llama-server process split the model by layer across the rear 40 Gbit/s and front 80 Gbit/s eGPUs. The two devices kept separate memory limits. llama.cpp reported 32,656 MiB per device. With the rear card first and a 1:1 target ratio, the log showed all 49/49 layers on GPU and 23,979.33 + 22,273.99 MiB of GPU model buffers. That includes the output layer. The same file on one card needed 16,872 MiB of CPU model buffers with our chosen offload.

For this setup, **start with a 1:1 layer split**. At 16K the four two-card arrangements spanned just 75.77–76.40 tokens/s during generation. The 3:2 split left less space for context on the busier card. The ratio is a request to the layer allocator. Actual allocations depend on whole layers and tensor placement.

## Qwen3-Next 80B results

Rates are tokens per second. The short journals had 4,100 and 4,127 input tokens, the long ones 16,411 and 16,412. Each lookup generated 151 tokens at 16K. The follow-up asks for one six-digit code. Power counters cover the participating GPUs only. For the single-card rows, the CPU ran routed experts from 18 blocks.

| Placement | 4K decode | 16K decode | Prose decode | 16K prefill | 16K total (s) | Follow-up (s) | 16K GPU Wh |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Front 80 + CPU | 39.75 | 38.39 | 35.58 | 245.82 | 70.68 | 0.60 | 1.86 |
| Rear 40 + CPU | 39.72 | 38.38 | 35.54 | 194.76 | 88.18 | 0.62 | 2.28 |
| Rear first, 1:1 | 83.18 | 76.21 | 86.43 | 1650.00 | 11.92 | 0.31 | 0.99 |
| Front first, 1:1 | 84.23 | 76.40 | 87.15 | 1612.39 | 12.15 | 0.30 | 1.00 |
| Rear first, 3:2 | 83.86 | 76.31 | 87.34 | 1643.63 | 11.96 | 0.30 | 0.99 |
| Rear first, 2:3 | 82.97 | 75.77 | 85.43 | 1625.42 | 12.08 | 0.30 | 0.98 |

| Placement | Rear peak (MiB) | Front peak (MiB) |
| --- | ---: | ---: |
| Front 80 + CPU | — | 31,138 |
| Rear 40 + CPU | 31,138 | — |
| Rear first, 1:1 | 24,883 | 23,150 |
| Front first, 1:1 | 23,341 | 24,692 |
| Rear first, 3:2 | 29,666 | 18,366 |
| Rear first, 2:3 | 20,100 | 27,933 |

**Where the 58.76 seconds went.** Moving from the front card with CPU offload to both cards at 1:1, rear first, reduced mean prefill from 66.76 to 9.95 seconds. Generation fell from 3.91 to 1.97 seconds. The 5.93× ratio applies to the complete request with this input and output length. Single-card generation was almost identical across ports, even though the rear setup took 17.50 seconds longer for the whole request.

At 32K context, all 336 lookup fields and 12 follow-ups passed across the six 80B configurations. We also timed 256 tokens of free writing. The first writing request after the arithmetic warm-up was slower on the single-card runs, so check both raw values when comparing prose.

## Long context on the pair

[Qwen4 at 512K and one million tokens](long-qwen4/README.md) returned all 16 revisions correctly and mixed up one unchanged location at 512K.

[Coder-Next vs Qwen4 on the same journals and six programming tasks](coder-next/README.md) includes both direct and Markdown-stripped test results.

[Coder-Next beyond its native context](coder-yarn/README.md) fit one million tokens with YaRN and Q8 K/V on the same two B70 cards. It got 16/28 fields right at each length.

[Python API changes across 96 responses](api-revisions/README.md) compares all four models through 240K and separates retired calls from formatting and import errors.

[Dense vs MoE on the same 30 journals](dense-vs-moe/README.md) compares retrieval accuracy and response time for Qwen3.8-27B, Qwen4-35B and Qwen3-Next-80B.

[Follow-up at 32K, 64K and 128K](revision-test/README.md) checks when the model first returns superseded codes, with a fixed 256K window.

**The 256K window fit with FP16 K and V, but the model missed seven of eight updates.** Using the 1:1 split, rear first, we set the context to 262,144 tokens. The KV cache took 3,072 MiB per card. Sampled resident memory peaked at 27,685 MiB on the rear card and 25,950 MiB on the front one. Both prompts finished without truncation.

| Input tokens | Total (s) | Decode (tok/s) | Correct fields | Current codes among four updates | Follow-up |
| ---: | ---: | ---: | ---: | ---: | --- |
| 239,945 | 247.84 | 39.90 | 10/14 | 0/4 | Old code |
| 239,937 | 246.93 | 39.82 | 11/14 | 1/4 | Old code |

Each synthetic document contained eight unchanged codes, four locations whose codes were replaced and two absent locations. The model got all twenty unchanged or absent cases right across the two documents. Each of the seven errors reproduced the earlier code exactly. For example, the first document changed Falkenort from 976192 to 314301. The list and the follow-up both returned 976192. The follow-up included the model's first answer in its history.

[Expected, previous and returned codes](long-answers.csv) · [Journal generator](journal.py)

These two prompts demonstrate a specific failure to track revisions. They cannot tell us whether the cause was the model, quantization, backend or another factor. We did not run a single-card control at this length.

## Does a smaller model benefit too?

For Qwen4-35B-A3B, one card already held the transformer layers. The per-layer embedding table stayed CPU-mapped in every configuration. At 16K, the front card alone finished in 11.54 seconds and the rear card alone in 11.53. Splitting the model took 12.40–12.68 seconds and more measured GPU energy. For this workload we would keep the second card available for [another request](../../README.md#two-cards-behind-one-endpoint).

| Placement | 4K decode | 16K decode | Prose decode | 16K prefill | 16K total (s) | Follow-up (s) | 16K GPU Wh |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Front 80 + CPU | 74.64 | 68.98 | 73.91 | 1751.41 | 11.54 | 0.27 | 0.78 |
| Rear 40 + CPU | 74.47 | 68.96 | 77.15 | 1751.98 | 11.53 | 0.28 | 0.80 |
| Rear first, 1:1 | 73.32 | 66.64 | 75.83 | 1615.29 | 12.40 | 0.28 | 0.95 |
| Front first, 1:1 | 70.97 | 66.79 | 73.17 | 1570.68 | 12.68 | 0.29 | 0.95 |

| Placement | Rear peak (MiB) | Front peak (MiB) |
| --- | ---: | ---: |
| Front 80 + CPU | — | 24,640 |
| Rear 40 + CPU | 24,640 | — |
| Rear first, 1:1 | 12,107 | 12,646 |
| Front first, 1:1 | 12,937 | 11,812 |

The Qwen4 journals had 4,095 or 4,105 input tokens and 16,397 or 16,421 input tokens. All 224 fields and eight follow-ups passed. Here “+ CPU” refers to the mapped embedding table. The two model families use different tokenizers. Compare placements within a model.

## Hardware and software

Two ASRock Intel Arc Pro B70 cards, each in its own AG03 enclosure on one Minisforum MS-02 Ultra (Core Ultra 9 285HX, 64 GB RAM). The rear USB4 link reported 2 × 20 Gbit/s in each direction and the front USB4 v2 link 2 × 40 Gbit/s. Both enclosure bridges reported PCIe 16 GT/s ×4, the GPU endpoints 2.5 GT/s ×1. Both cards had a 32 GiB BAR and a 275 W cap. These are negotiated links and limits. We did not measure payload bandwidth. We kept each card, enclosure, cable and port together, so card and link effects cannot be separated. See the [earlier single-card comparison](../b70-usb4-40-vs-80/README.md).

The host ran Ubuntu 26.04.1 with Linux 7.0.0-48 and xe. We used the SYCL build of [llama.cpp b13537](https://github.com/ggml-org/llama.cpp/tree/3e09b6332076c062356d4fd3201247cb2d2b8d7d) with [local B70 patches](../../patches/llama.cpp/b13537/README.md), IntelLLVM 2026.1.1 and libze-intel-gpu1 26.35.39758.10-0. The server SHA-256 was `69e1e38a7a1b162e5ea2f361506973ad420e335e10e2f51e66b74e645962a828`. Other builds can give different results.

- [Unsloth Qwen3-Next-80B-A3B Instruct Q4_K_M](https://huggingface.co/unsloth/Qwen3-Next-80B-A3B-Instruct-GGUF/blob/6688872b7a4e5eb8a121ceea08009530a024ba1d/Qwen3-Next-80B-A3B-Instruct-Q4_K_M.gguf) used 48 repeating blocks. The file is 48,506,100,512 bytes (45.17 GiB). For one B70, we selected `--n-cpu-moe 18` to leave space for the cache and compute buffers. This moves the routed expert weights of the first 18 blocks to the CPU. We did not tune the single-card split for peak speed.
- [Unsloth Qwen4-35B-A3B UD-Q4_K_XL](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/tree/3260a77d6f04ad2a5b227b1915b6a1d148140fad/UD-Q4_K_XL) kept the 10,986.57 MiB per-layer embedding table mapped on the CPU in all four controls. A mapping does not establish how much host RAM was resident. Thinking was disabled for Qwen4. The first two Qwen4 modes overlapped with the 80B download. The remaining two ran after the download. Host load may differ between runs.

## Reproduce the comparison

Use Python 3 and Bash. Put the model files in one directory and run `sha256sum -c /path/to/models.sha256` there. [launch.sh](launch.sh) uses the file names in [models.sha256](models.sha256). Expose only the intended GPU for a single-card case. With both visible, confirm the device order locally. On our host SYCL0 corresponded to the rear card and SYCL1 to the front, as checked against per-device allocations and resident memory. A single visible B70 became SYCL0. `front-first` reverses the order in `--device`. The token embedding override stays on SYCL0 in both orders.

From this directory, start a fresh server for each mode listed in [requests.csv](requests.csv). Wait until the previous process has exited. For example, run the following for the equal split.

```bash
MODEL_DIR=/path/to/gguf LLAMA_SERVER=/path/to/llama-server bash launch.sh next-rear-first-1-1
```

In a second terminal, run the matching mode. The script sends requests only to the loopback server on port 18886.

```bash
python3 replay.py --mode next-rear-first-1-1
```

The following commands check input hashes and regenerate [summary.csv](summary.csv) and the [chart](elapsed.svg) offline. These scripts use the Python standard library.

```bash
python3 replay.py --verify-only
python3 summarize.py
python3 plot.py
```

### Measurement protocol

- One server, one slot and one request at a time. Batch 512, microbatch 256, FP16 K and V, Flash Attention on, no speculative decoding, temperature zero. The server reported four CPU threads. The main window was 32,768 tokens. The separate long test used 262,144 with `--mode next-rear-first-1-1-256k` for the replay and `bash launch.sh next-rear-first-1-1-256k` for the server. We excluded server startup and a short arithmetic warm-up.
- Each main mode ran twice, with seeds 41 and 42 in alternating order by mode. The prose task uses the same German prompt twice and stops at 256 generated tokens. It measures generation speed only. The two synthetic journals use different data per seed. The [generator and scorer](journal.py) check twelve current codes, four of which replaced earlier codes, and two absent locations. A separate follow-up asks for one code with the 16K or 240K journal and the previous answer cached. Follow-up rows carry the original journal hash. Other requests start with zero cached tokens.
- The CSV records actual prompt lengths including chat formatting. `target` is the nominal input length, with zero used for prose. We matched seeds, prompt hashes and actual input lengths across configurations of each model. We checked the recorded command lines against the launcher. If other work needed the cards, the benchmark yielded and repeated the interrupted mode from the start.
- Prefill and decode rates come from server timings. Total time covers the non-streaming request through the final token, excluding model load and input sizing. Each table reports the arithmetic mean of the two runs. Small differences can be noise.
- Energy comes from xe hwmon counters on the GPU or GPUs assigned to the run. The interval includes local input sizing and excludes the rest of the system, including CPU work on single-card runs. These are not wall-power figures. Per-card peaks are sampled resident VRAM for the server process from xe fdinfo, sampled about every half second. A zero in a single-card row marks the unused card. Temperature samples are about one second apart and can miss peaks.

The 84 timed requests reached a maximum sampled GPU temperature of 69 °C and memory temperature of 70 °C. The monitored PCIe error counters did not increase during these requests.
