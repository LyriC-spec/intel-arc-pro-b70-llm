# Reproducing the two-port Arc Pro B70 test

[Results](README.md) · [Raw measurements](runs.csv) · [Earlier B70 measurements](../../README.md) · [Earlier two-card serving example](../../examples/llama-swap-two-cards-full.yaml)

## What was measured

Two ASRock Arc Pro B70 cards, each with 32 GB, a 275 W cap and its own Aoostar AG03, on one Minisforum MS-02 Ultra (Core Ultra 9 285HX, 64 GB, BIOS 1.04). Both enclosures remained connected. The idle peer did no inference during a measurement. Each card ran a separate server with one visible GPU, one slot and a local streaming client. No model was split across devices. The benchmark bypassed the normal llama-swap router so that automatic selection could not move a request to the other port.

| CSV arm | Physical connection | Negotiated RX and TX | PCIe inside enclosure |
|---|---|---|---|
| H | Rear Thunderbolt 4 | 2 × 20 Gbit/s in each direction | 16 GT/s ×4 |
| V | Front Thunderbolt 5 | 2 × 40 Gbit/s in each direction | 16 GT/s ×4 |

We checked the downstream devices in `/sys/bus/thunderbolt/devices/` using `rx_speed` × `rx_lanes` and `tx_speed` × `tx_lanes`. The two directions are independent. We checked the enclosure bridge as well as the GPU's 32 GiB BAR. The PCIe endpoint alone reported 2.5 GT/s ×1 on both paths. That reading does not describe the measured host-to-device throughput.

The ports use different controllers. Each card, enclosure and cable stayed on its original port. These measurements compare two complete paths on one host. To isolate the port effect more closely, swap the complete units, recheck negotiated rates and repeat. There is no internal PCIe baseline here.

## Software and settings

- Linux 7.0.0-48-generic, `xe`, Intel compute runtime 26.35.39758.10, IGC 2.41.5, Level Zero loader 1.32.0, IntelLLVM 2026.1.1.
- Local patched build v20 based on llama.cpp b13537 (`3e09b6332`), SYCL backend. We used the same binary on both sides. The [nine patches for b13537](../../patches/llama.cpp/b13537/README.md) are now public. The build also includes the separate IM2COL change linked there. The scripts document the workload and allow a fresh comparison with another compatible build. Absolute results can change between builds.
- Server SHA-256 `69e1e38a7a1b162e5ea2f361506973ad420e335e10e2f51e66b74e645962a828`.
- Qwen3.8 27B UD-Q5_K_M, 19,870,878,624 bytes, SHA-256 `e2771d4c10c6b77141552ea7a21631067271f17baf918f46a3cba78495f92e1e`.
- Ornith 1.5 35B Q5_K_M, 25,347,532,544 bytes, SHA-256 `91df97de5845100e850b4b5ec5ff35695382020b880fad6f7f51787b3a953bd0`. The [MoE worker](moe.py) uses a 32,768-token context, no MTP and the same base options. Both arms processed 9,500 input tokens. Run once with all expert weights on the card and once with `--n-cpu-moe 8` (expert weights of the first **eight layers** on the CPU). On both GPUs the SYCL model buffer went from 23,573.06 to 19,145.06 MiB, and the mapped CPU buffers totaled 4,428 MiB. The placement policy is fixed. CPU work, transfers and scheduling can all affect timing.
- [Exact flags and prompt generation](worker.py). Context 131,072, batch 4,096, microbatch 1,024, Flash Attention on, K/V f16, four CPU threads by default on this host. All layers on the GPU. The MTP profile adds `--spec-type draft-mtp --spec-draft-n-max 3`. We used temperature 0 and seed 42 for both profiles.
- Build-specific variables were `GGML_SYCL_FA_XMX_D256=1`, `GGML_SYCL_FA_XMX_D256_MIN_KV=65536`, `GGML_SYCL_FA_XMX_D256_AB_DIAG=0` and `GGML_SYCL_FA_XMX_D256_DEBUG_FINITE=0`. The image supplied `SYCL_PROGRAM_COMPILE_OPTIONS=-cl-fp32-correctly-rounded-divide-sqrt`.

## Timing and checks

Each condition has six pairs. Odd pairs start at the rear, even pairs at the front. We ran the two arms successively. Reported values are per-arm medians. A paired percentage is the median of six relative changes from H to V. For latency, a positive value means time saved. The full range helps show whether an effect repeats.

- **Copies.** [copy.cpp](copy.cpp) uses 1 GiB of pinned host memory and the same amount of device memory. One warm-up, then ten synchronous transfers per direction. The test verifies the round trip. Throughput uses decimal GB/s.
- **Startup.** GPU already awake. Read the GGUF into the host file cache, start and stop one unmeasured server per device, then start a fresh process for each timed run. Measure process launch to the first successful health check, polled at 100 ms intervals. Includes initialization and default server warm-up. Excludes container startup, enclosure wake and the preliminary file read.
- **Text.** Load the model on both GPUs and warm each profile with 1,024 input tokens and 24 output tokens. Render a German synthetic weather table with the model's chat template, tokenize it, preserve the last 128 tokens and trim the middle to the desired length. This is a fixed throughput workload with repeated structure, not an answer-quality test. Prompt construction and tokenization happen outside the request timer. We use `/completion` with token IDs, streaming, `cache_prompt=false` and `ignore_eos=true`. Each measured request generates 200 tokens, including any reasoning tokens. Matching hashes compare token streams within a pair.
- **Rates.** Prompt tokens divided by server prompt time. As in this server build, the first generated token comes from the last prompt batch. Decode rate is 199 divided by the generation time in seconds for 200 output tokens. Client time to first token starts immediately before the HTTP request and ends at the first event containing token IDs or content. Total time ends at the final response event.
- **Telemetry.** Host-side sampling reads the active GPU's `xe` hwmon package and VRAM temperatures, GT clock and `energy1_input`. Samples at the endpoints and about once a second in between. Energy is the counter difference in joules over the monitored interval. This includes client preparation and overhead and excludes the rest of the system. It cannot establish wall power or total energy for CPU offloading. AER deltas sum changes to the available PCIe error counters along the path. Blank fields mean unavailable or inapplicable.

## Repeat the workload

Use an idle machine with enough RAM and VRAM. Check the physical card mapping before every run. Make each worker see exactly one B70 and give it a separate loopback network namespace. The original run used isolated containers with networking disabled. Both workers listen on the same loopback port inside their respective containers. Do not send the test to a shared inference service.

1. Compile `icpx -fsycl -O2 copy.cpp -o copy` in the matching oneAPI environment. Mount this directory as `/bench` and the model directory as `/models`, both read-only.
2. Create two executable launchers, one for each device. Use the example below with local paths, the actual DRM nodes and your own compatible image. Pass through only the relevant card and render nodes. Check the output of the server for device placement and free VRAM.
3. Run [replay.py](replay.py) with the two launchers. It repeats the worker commands and ordering. The original host also coordinated reservations with a local service and collected sensors. Those host-specific steps are excluded from this portable replay.
4. Save fresh results in a separate directory. Keep the published CSV intact.

```sh
#!/bin/sh
# Example launcher for one card. Supply all five settings locally.
set -eu
exec docker run --rm -i --network none \
  --device "$CARD" --device "$RENDER" \
  -v "$BENCH:/bench:ro" -v "$MODELS:/models:ro" \
  -e GGML_SYCL_FA_XMX_D256=1 -e GGML_SYCL_FA_XMX_D256_MIN_KV=65536 \
  -e GGML_SYCL_FA_XMX_D256_AB_DIAG=0 -e GGML_SYCL_FA_XMX_D256_DEBUG_FINITE=0 \
  --entrypoint python3 "$IMAGE" -u /bench/worker.py
```

For Ornith, create two more launchers with `/bench/moe.py` in place of `/bench/worker.py`. Run `python3 replay.py --moe ./rear-moe ./front-moe > moe-pairs.jsonl`. Append the two JSONL streams in order before conversion if you want both studies in one CSV.

The example assumes `/src/build/bin/llama-server` inside the image. Override `SERVER` and `MODEL` inside the container if needed. Use the same binary and environment on both ports.

```sh
python3 replay.py ./rear ./front > my-pairs.jsonl
python3 to_csv.py < my-pairs.jsonl > my-runs.csv
python3 summarize.py my-runs.csv
```

Run `python3 summarize.py` without arguments for the published [runs.csv](runs.csv). The [converter](to_csv.py) and [analysis](summarize.py) use the Python standard library.

## Wake observations

The separate [wake.csv](wake.csv) covers two sequences in opposite order. We used the normal local power manager to wake one enclosure at a time after idle shutdown. We polled until the device was ready, verified the negotiated link, started a fresh isolated worker and ran `{"op":"start","mtp":true}` followed by `{"op":"text","n":1024,"count":24}`. There was no additional warm-up request. The power controller and automatic device mapping are host-specific and are outside the replay script. In this file, `until_device_s` and `first_token_s` are elapsed from the start of the wake procedure, `reserve_s` covers the initial reservation, and `server_s` covers just the fresh server startup. Other timings use the same units as the main study.

## CSV fields

`pair` counts from 1 within each test. `start_utc` marks the start of host-side monitoring. `h2d` and `d2h` are GB/s. `start_s`, `ttft_s`, `wall_s` and `monitored_s` are seconds. `prompt_ms` and `predicted_ms` use milliseconds. The corresponding `_n` fields are token counts. `cache_n` counts reused tokens. `draft_n` and `draft_n_accepted` count proposed and accepted tokens. Hashes cover compact JSON arrays of input and returned token IDs. Temperatures are degrees Celsius, `mhz` is the mean sampled clock, `energy_j` is GPU energy and `aer_delta` is the change in reported errors.
