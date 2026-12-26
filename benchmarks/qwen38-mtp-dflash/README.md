# Qwen3.8-27B with MTP and DFlash-2 on one Arc Pro B70 and two Tesla T4s

**For mixed work on the B70, start with three proposals.** Built-in MTP needs no second file and gave the shortest prose time. DFlash-2 Q4 was close on prose and finished a new 120K lookup about ten seconds sooner than MTP. With this workload we found little reason to use the larger Q8 draft.

[80 B70 requests](requests.csv) · [Paired results](paired.csv) · [Four separate startup checks](checks.csv) · [Comparison script](compare.py) · [T4 measurements](https://github.com/LyriC-spec/tesla-t4-llm-benchmarks/tree/ba10ab2ed6814cf51870f9244e2fe0285514b6ff/benchmarks/qwen38-mtp-dflash/)

We ran the same Q5 model, 131,072-token context, FP16 KV cache, German inputs, sampling settings and seeds on both systems. We measured the single B70 on 26 December 2026 and paired the results with 80 requests from the earlier T4 test that day. Two additional T4 controls isolate the cost of copying the output matrix across cards and have no single-GPU counterpart.

## Where the answer changes

- **4K lookup.** DFlash Q4 with seven proposals reached 101.88 tokens/s on the B70. The same setting reached 31.10 on the pair. The best T4 result was 39.24 with MTP and seven proposals.
- **120K lookup.** MTP with seven led decode on both systems at 45.67 and 32.78 tokens/s. With one proposal, the T4 pair narrowly led at 21.07 versus 20.53, even though both systems accepted every proposed token.
- **Free writing.** On the B70, DFlash Q4 with three proposals generated 39.23 tokens/s and MTP with three generated 38.66. On the T4 pair, MTP with one led at 21.30. Seven proposals were a poor choice for prose on either system.
- **SQL.** With seven proposals, DFlash Q4 produced 116.38 tokens/s on the B70, finishing in 0.72 s. This is one short, highly predictable query. It gives little information about writing a whole program.

## Decode in tokens per second

Each pair reads **one B70 / two T4s**. `base0` disables speculation. `mtp` uses the embedded prediction layer. `d4` and `d8` use the Q4_K_M and Q8_0 DFlash-2 draft models. The final digit gives the maximum proposals per step. On the T4s only DFlash uses the [mirrored output workaround](https://github.com/LyriC-spec/tesla-t4-llm-benchmarks/tree/ba10ab2ed6814cf51870f9244e2fe0285514b6ff/benchmarks/qwen38-mtp-dflash/#two-different-startup-failures). This matters when comparing MTP with DFlash.

| Mode | 4K lookup | 120K lookup | Prose | SQL |
| --- | ---: | ---: | ---: | ---: |
| base0 | 25.17 / 16.06 | 18.21 / 12.76 | 25.74 / 18.13 | 25.70 / 17.73 |
| mtp1 | 41.71 / 26.29 | 20.53 / 21.07 | 33.85 / 21.30 | 43.13 / 26.68 |
| mtp3 | 70.65 / 34.06 | 38.22 / 28.41 | 38.66 / 16.92 | 72.61 / 33.66 |
| mtp7 | 97.88 / 39.24 | 45.67 / 32.78 | 27.73 / 10.87 | 69.85 / 27.26 |
| d43 | 73.55 / 30.62 | 38.90 / 24.72 | 39.23 / 15.12 | 77.99 / 31.03 |
| d47 | 101.88 / 31.10 | 37.54 / 23.79 | 33.65 / 10.09 | 116.38 / 33.11 |
| d83 | 71.29 / 30.27 | 38.40 / 25.05 | 38.01 / 15.03 | 75.12 / 31.29 |
| d87 | 99.54 / 31.15 | 37.23 / 23.02 | 33.22 / 9.94 | 113.72 / 33.04 |

## Time to the full answer

The shorter journals used 4,094 and 4,084 tokens including the template. The longer ones used 120,030 and 120,056. All lookup answers were 150 tokens. The cached follow-up returned a single code in seven tokens.

| Mode | 4K (s) | 120K input (s) | 120K total (s) | Follow-up (s) | 120K GPU Wh |
| --- | ---: | ---: | ---: | ---: | ---: |
| base0 | 11.31 / 18.07 | 201.48 / 444.88 | 209.71 / 456.76 | 0.94 / 1.34 | 15.97 / 16.70 |
| mtp1 | 9.12 / 15.25 | 213.79 / 473.49 | 221.10 / 480.77 | 0.91 / 1.34 | 16.46 / 17.53 |
| mtp3 | 7.66 / 14.02 | 213.78 / 475.29 | 217.73 / 480.74 | 0.87 / 1.44 | 16.30 / 17.52 |
| mtp7 | 7.07 / 13.53 | 213.57 / 473.19 | 216.88 / 477.93 | 0.82 / 1.52 | 16.23 / 17.44 |
| d43 | 7.48 / 14.32 | 203.79 / 457.91 | 207.68 / 464.14 | 0.84 / 1.50 | 15.69 / 16.86 |
| d47 | 6.94 / 14.35 | 203.71 / 457.64 | 207.74 / 464.12 | 0.81 / 1.59 | 15.69 / 16.86 |
| d83 | 7.56 / 14.29 | 203.89 / 453.31 | 207.82 / 459.46 | 0.86 / 1.48 | 15.71 / 16.72 |
| d87 | 6.98 / 14.33 | 204.25 / 457.18 | 208.31 / 463.87 | 0.82 / 1.58 | 15.72 / 16.86 |

**The fastest decoder did not finish the new long document first.** On the B70, MTP with seven proposals spent 213.57 seconds processing the input alone. DFlash Q4 with three finished the entire request in 207.68 seconds. That was only 2.03 seconds faster than leaving speculation off. The four DFlash settings finished within 0.64 seconds of each other. On the T4 pair, the quickest complete request took 456.76 seconds with speculation off.

## Short tasks, draft acceptance and B70 memory

| Mode | Prose (s) | SQL (s) | 120K accepted (%) | Prose accepted (%) | B70 peak MiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| base0 | 11.29 / 11.73 | 1.87 / 2.62 | — | — | 27591 |
| mtp1 | 7.50 / 11.86 | 1.28 / 1.99 | 100.00 / 100.00 | 54.81 / 53.48 | 28635 |
| mtp3 | 5.67 / 15.38 | 0.92 / 1.69 | 97.37 / 97.37 | 34.66 / 28.77 | 28642 |
| mtp7 | 8.25 / 22.85 | 0.95 / 2.04 | 92.50 / 92.14 | 12.44 / 13.82 | 28658 |
| d43 | 6.17 / 17.12 | 0.88 / 1.78 | 86.34 / 84.92 | 30.77 / 27.20 | 29204 |
| d47 | 6.83 / 24.56 | 0.72 / 1.79 | 57.87 / 60.40 | 11.55 / 12.11 | 29219 |
| d83 | 5.94 / 17.20 | 0.90 / 1.77 | 86.34 / 84.92 | 30.77 / 25.91 | 30075 |
| d87 | 6.92 / 24.92 | 0.72 / 1.78 | 57.87 / 57.87 | 11.98 / 11.71 | 30091 |

The Q8 draft added about 871 MiB of resident memory on the B70 at either limit. The largest observed footprint was 30,091 MiB. Peak sampled GPU and memory temperatures were 71 °C and 86 °C. The monitored PCIe error counters showed no increase during the requests.

## What the tests checked

On **each** system all 448 journal fields, 16 follow-ups and 80 SQLite fixture checks passed. For a given mode and seed the visible answers matched across systems on all three tasks. Each journal had twelve current codes, four superseded values and two missing locations.

The prose responses differed across systems. Only 3 of 16 on the B70 and 0 of 16 on the T4s met the requested 100–140 words. The score just counts whitespace-separated words. A shorter response can finish first even with a slightly lower decode rate. There are only two seeds per task. Small differences and the results for highly structured answers should be treated cautiously.

## How to repeat the comparison

### Hardware and models

One ASRock Arc Pro B70 (32 GB, 275 W cap) in an external enclosure on a Minisforum MS-02 Ultra (Core Ultra 9 285HX, 64 GB, Ubuntu 26.04.1, Linux 7.0.0-48, xe, libze-intel-gpu1 26.35.39758.10-0). The front USB4 v2 / Thunderbolt 5 link reported 80 Gbit/s in each direction. The enclosure bridge reported PCIe 16 GT/s ×4 and the GPU endpoint 2.5 GT/s ×1, as in the [earlier link checks](../b70-usb4-40-vs-80/method.md). We did not measure payload bandwidth here. The test container had access to one GPU. Other work could use the host's second card. See the [40 vs 80 Gbit/s test](../b70-usb4-40-vs-80/README.md) for a separate experiment on link speed.

The [two T4s](https://github.com/LyriC-spec/tesla-t4-llm-benchmarks/tree/ba10ab2ed6814cf51870f9244e2fe0285514b6ff/benchmarks/qwen38-mtp-dflash/) used tensor parallelism and NCCL on a different host. The B70 used a local SYCL build based on [llama.cpp b13537](https://github.com/ggml-org/llama.cpp/tree/3e09b6332076c062356d4fd3201247cb2d2b8d7d) with [B70-specific changes](../../patches/llama.cpp/b13537/README.md), compiled with IntelLLVM 2026.1.1. Server SHA-256 `69e1e38a7a1b162e5ea2f361506973ad420e335e10e2f51e66b74e645962a828`. These settings describe the measured build. A stock binary can give different results. This comparison covers both complete systems, including software and host differences.

[Unsloth target weights](https://huggingface.co/unsloth/Qwen3.8-27B-GGUF/tree/4af51b3542f775b0a8e4b310bfb3f17e01c306c9) · [z-lab DFlash-2 weights](https://huggingface.co/z-lab/Qwen3.8-27B-DFlash2-GGUF/tree/2d9571f8ce46e151f61c6499c99dee6079e1d610) · [SHA-256 checksums](models.sha256)

The Q5 target reports one `nextn_predict_layers` layer and contains `blk.64.nextn` tensors. Both DFlash-2 files use a block size of eight and selector top-k 16. They tap layers 6, 20, 34, 48 and 62 and have no separate embedding or output weight. Q4 and Q8 below refer to the **draft weights**. The target KV cache is FP16 throughout.

### Launch on a single B70

Expose only the intended card as SYCL0. Start a fresh server for each mode from the directory containing the three GGUF files and the build directory.

```bash
mode=mtp3
export GGML_SYCL_FA_XMX_D256=1 GGML_SYCL_FA_XMX_D256_MIN_KV=65536
export GGML_SYCL_FA_XMX_D256_AB_DIAG=0 GGML_SYCL_FA_XMX_D256_DEBUG_FINITE=0
spec=()
case "$mode" in
  base0) ;;
  mtp1|mtp3|mtp7)
    spec=(--spec-type draft-mtp --spec-draft-n-max "${mode: -1}") ;;
  d43|d47|d83|d87)
    quant=Q4_K_M
    if [[ $mode == d8* ]]; then quant=Q8_0; fi
    spec=(--spec-type draft-dflash --spec-draft-n-max "${mode: -1}"
          --spec-draft-model "Qwen3.8-27B-DFlash2-$quant.gguf") ;;
  *) exit 2 ;;
esac
build/bin/llama-server -m Qwen3.8-27B-UD-Q5_K_M.gguf \
  --alias qwen38 --host 127.0.0.1 --port 18887 --split-mode none \
  --device SYCL0 --override-tensor token_embd.weight=SYCL0 --no-host \
  --main-gpu 0 --gpu-layers all -fit off --parallel 1 --cache-ram 0 \
  --no-context-shift --ctx-size 131072 --batch-size 512 --ubatch-size 256 \
  --flash-attn on --cache-type-k f16 --cache-type-v f16 -lv 4 --jinja \
  --temp 1 --top-p 0.95 --top-k 64 --min-p 0 \
  --chat-template-kwargs '{"enable_thinking":false}' "${spec[@]}"
```

### Workload

Use [the same Python replay script and inputs as the T4 run](https://github.com/LyriC-spec/tesla-t4-llm-benchmarks/tree/ba10ab2ed6814cf51870f9244e2fe0285514b6ff/benchmarks/qwen38-mtp-dflash/#replay-and-scoring) in a second terminal. The script runs against the local server on port 18887. Use this sequence for each mode from the T4 benchmark directory.

```bash
mode=mtp3  # match the server
seeds="41 42"
case "$mode" in d43|d87|mtp7|mtp1) seeds="42 41" ;; esac
python3 reproduce.py --verify-only
python3 reproduce.py --task warm
for seed in $seeds; do
    python3 reproduce.py --task prose --seed "$seed"
    python3 reproduce.py --task sql --seed "$seed"
done
python3 reproduce.py --target 4096 --seed 43
for seed in $seeds; do
    python3 reproduce.py --target 4096 --seed "$seed"
    python3 reproduce.py --target 120000 --seed "$seed"
done
```

The mode order was `base0 d43 mtp3 d87 mtp7 d83 mtp1 d47`. Each long journal gets one follow-up that includes the model's answer. The CSV records the original journal hash on that row. All other prompts start without cached tokens. Four preliminary checks, arithmetic warm-ups, seed 43 primers and interrupted attempts are excluded. When other work needed the card, the affected mode restarted from the beginning.

### Check the tables offline

Save the [T4 requests.csv](https://github.com/LyriC-spec/tesla-t4-llm-benchmarks/blob/ba10ab2ed6814cf51870f9244e2fe0285514b6ff/benchmarks/qwen38-mtp-dflash/requests.csv) as `t4/requests.csv` in this directory and run `python3 compare.py`. The script verifies the source checksum, matches settings, seeds, initial input hashes and prompt counts, then writes [paired.csv](paired.csv). Each value averages two runs. Acceptance pools accepted and proposed tokens before division.

Decode and prefill rates come from server timings. Elapsed time covers the non-streaming HTTP request through the final token, excluding model load and input sizing. The B70 energy counter (xe hwmon) and T4 NVML totals cover the monitoring interval, including local input sizing. The two sensors need not cover exactly the same components. Host and enclosure power are outside the comparison. B70 memory is the server's sampled resident VRAM from xe fdinfo. T4 memory includes driver reservations. One-second samples can miss peaks.
