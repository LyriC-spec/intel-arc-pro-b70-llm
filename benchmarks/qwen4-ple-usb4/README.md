# Qwen4 on two Arc Pro B70 eGPUs at 40 and 80 Gbit/s

**Use the faster port for frequent model changes. If Qwen4 is already loaded, use whichever card is free.** On this MS-02 Ultra the front port saved 3.71 seconds per server start. Even with 86,000 input tokens, it saved just 0.30 seconds to the first token. Both figures are medians of six paired differences.

[48 measurements](runs.csv) · [Settings and model hashes](#hardware-build-and-model) · [Run the analysis](summarize.py) · [Repeat the test](#reproduce-the-comparison)

We tested Qwen4-35B-A3B on 23 December 2026 with the per-layer embedding table in host RAM and all experts on the GPU. Each card ran its own copy of the model.

## Results

| Time in seconds | Rear 40 Gbit/s | Front 80 Gbit/s | Paired time saved, median (range) |
|---|---:|---:|---:|
| Server launch to ready | 10.155 | 6.450 | 3.711 (3.636 to 3.738) |
| First token after 1,024 input tokens | 0.400 | 0.401 | 0.001 (−0.004 to 0.012) |
| First token after 9,500 | 3.525 | 3.514 | 0.006 (−0.001 to 0.018) |
| First token after 86,000 | 53.723 | 53.468 | 0.299 (0.182 to 0.510) |

Startup was 36.5% shorter on the front port. The corresponding advantage for the longest prompt was 0.56%. The front port won all six long pairs. At the two shorter lengths the winner varied. The first two numeric columns are independent medians, so their difference can differ from the median of the paired savings.

| Input tokens | Prefill, rear / front (tok/s) | Decode, rear / front (tok/s) | Total for 200 output tokens, rear / front (s) |
|---|---:|---:|---:|
| 1,024 | 2,570 / 2,563 | 75.60 / 75.58 | 3.031 / 3.034 |
| 9,500 | 2,696 / 2,705 | 71.46 / 71.77 | 6.304 / 6.288 |
| 86,000 | 1,601 / 1,609 | 52.32 / 52.63 | 57.525 / 57.243 |

Median decode rates were within 1% at every length. With a fixed seed the 1,024-token runs produced identical output token IDs. At 9,500 and 86,000 the outputs differed within every pair and also varied on the same GPU. Small decode differences can reflect the generated sequence. The **input** token IDs matched across all runs at each length, with zero prompt tokens reused.

## Checks and interruptions

The highest observed temperatures on each card were 70 °C for the GPU and 72 °C for VRAM. No monitored PCIe error counter increased in the 48 included runs. Median GPU energy during startup was 921 J at the rear and 591 J at the front.

We paused twice for regular use of the machine. Only pairs completed and logged before the reservation was released were retained. We repeated startup pair 2 and long-prompt pair 5, excluding two startup readings and one long request. After each pause we warmed up the relevant servers again. The last two long pairs therefore ran in a separate session. An earlier warm-up stopped because the worker lacked a stop command. We fixed it before collecting timed runs.

## Hardware, build and model

We used the [same two ASRock B70s, enclosures, host and runtime](../b70-usb4-40-vs-80/method.md) as in the earlier two-port test. Both GPUs had a 32 GiB BAR and a 275 W cap. We checked RX and TX independently. H is the rear Thunderbolt 4 connection (2 × 20 Gbit/s each way), V the front Thunderbolt 5 connection (2 × 40 Gbit/s each way, USB4 v2). These are negotiated link rates. For measured copy speeds see the [transfer tests](../b70-usb4-40-vs-80/README.md).

Each card stayed with its own AG03, cable, port and controller on the MS-02 Ultra. This compares those two complete paths. Isolating the link alone would require more controls, including swapping the units between ports.

llama.cpp b13537 (`3e09b6332`), local SYCL build v20 with the [nine patches](../../patches/llama.cpp/b13537/README.md) and the IM2COL change described there. Server SHA-256 `69e1e38a7a1b162e5ea2f361506973ad420e335e10e2f51e66b74e645962a828`.

Unsloth Qwen4-35B-A3B UD-Q4_K_XL. Both files are required.

| Shard | Bytes | SHA-256 |
|---|---:|---|
| 00001-of-00002 | 24,719,106,144 | `c70ce391c1a6bb464837e52c5c5648292cb48b7ab38fb01b2238ed0676b97cb8` |
| 00002-of-00002 | 11,520,258,240 | `419b93856e79a6f2338160d98d3b6b75042c57786af92c3010405b7b808dc4b4` |

### Where the model ran

The **per-layer embedding table** (PLE) stays in system RAM. All expert weights stay on the GPU. The server reported 10,986.57 MiB of CPU-mapped model data and 22,997.14 MiB of SYCL model data per instance. These figures exclude KV and compute buffers. The earlier Ornith experiment deliberately moved expert weights to the CPU, which is a different workload.

The [worker](worker.py) contains the full server flags and request body. The key options are:

```sh
--device SYCL0 --gpu-layers all --split-mode none --main-gpu 0 -fit off \
--override-tensor per_layer_token_embd.weight=CPU,token_embd.weight=SYCL0 \
--no-host --ctx-size 262144 --cache-type-k q8_0 --cache-type-v q8_0 \
--batch-size 4096 --ubatch-size 1024 --flash-attn on --parallel 1 \
--cache-ram 0 --no-context-shift
```

No MTP. Temperature 1.0, top-p 0.95, top-k 20, min-p 0.0, seed 42. Each isolated server saw one GPU. We bypassed the router and sent only one request at a time.

The [single-card test from 7 December](../../docs/qwen4-expert-offloading.md) shows what happened when we moved the experts of 10, 20 or all 41 Qwen4 layers to the CPU.

## Timing

- **Startup** uses fresh server processes on awake GPUs. We read both shards once before the startup series and warmed each device with an unmeasured start. File cache residency was uncontrolled. The timer runs from process launch until a successful health check, polled at 100 ms intervals. It excludes enclosure wake, file priming and container creation.
- **Requests** use already running servers after a 1,024-token prompt with 24 output tokens as warm-up on each. We rendered a synthetic German weather table through the model template, kept the last 128 tokens and trimmed the middle. Prompt preparation runs outside the client timer. Each streamed request forces 200 output tokens including any reasoning tokens. This tests speed, with no quality scoring.
- **First token** is the interval from sending the request to receiving the first event with token IDs or content. **Total** ends at the final response event. Server prefill is prompt tokens divided by prompt seconds. This build produces the first token in the prompt batch, so decode is 199 divided by generation seconds.
- **Pairing** alternates H then V for odd pairs and V then H for even pairs. Tables show the median for each port. Paired savings use H minus V within each pair, then the median. [Analysis](summarize.py) also reports ranges and the median of the six percentage changes, positive when V is faster.
- **Sensors** use the [host-side sampling method](../b70-usb4-40-vs-80/method.md#timing-and-checks) from the earlier test. GPU energy includes client preparation and omits the host and enclosure. Temperatures are in °C, clock in MHz and energy in joules. The replay scripts omit host monitoring and leave these columns empty.

## Reproduce the comparison

Run `python3 summarize.py` here to check the published [CSV](runs.csv). Python 3 and the standard library suffice for the analysis.

For new measurements, use two idle GPUs and the [launcher example](../b70-usb4-40-vs-80/method.md#repeat-the-workload). Set `BENCH` to **this** directory in both executable launchers, set the correct card and render device in each, and supply the model directory and a compatible SYCL image. The [worker](worker.py) defaults to `/src/build/bin/llama-server` and `/models/Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf`. The [replay script](replay.py) assumes exclusive access. It does not manage power or reserve cards.

```sh
python3 replay.py ./rear ./front > my-pairs.jsonl
python3 to_csv.py < my-pairs.jsonl > my-runs.csv
python3 summarize.py my-runs.csv
```

[Other B70 benchmarks](../../docs/benchmarks.md) · [Earlier USB4 comparison](../b70-usb4-40-vs-80/README.md)
