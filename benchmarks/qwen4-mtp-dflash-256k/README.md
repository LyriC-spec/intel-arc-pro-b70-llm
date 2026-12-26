# Qwen4-35B-A3B at 256K on one Arc Pro B70 and two Tesla T4s

**After reading 240K tokens, one B70 over USB4 v2 generated the list fastest with DFlash-2 Q8 and three proposals (84.89 tokens/s). Two T4s did best with seven MTP proposals (71.11 tokens/s).** For a new document with a short answer, both systems finished sooner with speculation off. The T4 pair took 317.10 seconds and the B70 took 332.62 at batch 512 and microbatch 256.

[B70 requests](requests.csv) · [Paired means](paired.csv) · [T4 requests and replay](https://github.com/LyriC-spec/tesla-t4-llm-benchmarks/tree/0546f331b3a07dc69a6daf9c7df8e6acd70b6abd/benchmarks/qwen4-mtp-dflash-256k/) · [Larger batches](large.csv) · [Offline comparison](compare.py)

## What 256K means here

The window held 262,144 tokens. Including the chat template, the two long journals used 240,020 and 240,028 input tokens. Each answer used 150 tokens. A separate follow-up reused the journal and the answer. We also checked the baseline close to the window limit. The short journals used 4,095 and 4,105 input tokens.

The [previous 128K test](../qwen4-mtp-dflash/README.md) used FP16 K and V. At 256K the B70 completed [three short FP16 checks](fp-checks.csv), each with 4,133 input tokens and 14 correct fields. Peak sampled resident memory reached 31,442 MiB with MTP 7. We did not test a long FP16 input. On the [T4 pair](https://github.com/LyriC-spec/tesla-t4-llm-benchmarks/tree/0546f331b3a07dc69a6daf9c7df8e6acd70b6abd/benchmarks/qwen4-mtp-dflash-256k/) all three corresponding starts ran out of GPU memory.

For a matched comparison we set K and V to **Q8_0** on both systems. The target's main and indexer buffers totaled 2,720 + 680 MiB, down from 5,120 + 1,280 MiB with FP16. MTP's own buffers still used FP16. The [four short Q8_0 checks](checks.csv) all passed. Changing the cache as well as the window means the difference from 128K cannot be attributed to context length alone.

## Decode rates in tokens per second

Each pair shows **one B70 / two T4s together**. `base0` uses no speculation. `mtp` uses Qwen4's built-in prediction layer. `d4` and `d8` use the IncoAI DFlash-2 draft quantized to Q4_K_M or Q8_0. The final digit gives the maximum proposals per step. On the T4s, DFlash duplicates the output matrix. The [two additional T4 controls](https://github.com/LyriC-spec/tesla-t4-llm-benchmarks/tree/0546f331b3a07dc69a6daf9c7df8e6acd70b6abd/benchmarks/qwen4-mtp-dflash-256k/) measure the cost of this layout.

| Mode | 4K lookup | 240K lookup | Prose | SQL |
| --- | ---: | ---: | ---: | ---: |
| base0 | 71.87 / 54.47 | 37.69 / 39.75 | 68.80 / 56.99 | 72.31 / 54.90 |
| mtp1 | 94.91 / 65.41 | 46.24 / 46.85 | 70.06 / 49.32 | 94.93 / 61.47 |
| mtp3 | 146.09 / 87.16 | 70.00 / 61.34 | 66.53 / 39.97 | 140.25 / 77.56 |
| mtp7 | 176.82 / 94.50 | 72.82 / 71.11 | 46.53 / 26.52 | 102.90 / 55.39 |
| d43 | 147.50 / 72.64 | 83.66 / 55.11 | 66.23 / 36.66 | 153.60 / 69.68 |
| d47 | 156.61 / 69.59 | 64.04 / 51.70 | 56.13 / 26.91 | 164.21 / 63.68 |
| d83 | 149.76 / 74.07 | 84.89 / 56.75 | 73.93 / 36.79 | 154.09 / 65.55 |
| d87 | 155.90 / 70.52 | 65.25 / 55.42 | 54.06 / 26.53 | 158.19 / 63.53 |

With short input, both systems generated the list fastest with MTP 7. At 240K the same mode gave nearly equal rates. On the B70 both three-proposal DFlash modes exceeded 83 tokens/s. The small gap between the two drafts is based on just two runs each.

## Time to the full answer

Input time covers prefill. Total time also includes generation and request overhead. Follow-up time covers a separate request for a six-digit code. GPU energy refers to the first long request.

| Mode | 4K (s) | 240K input (s) | 240K total (s) | Follow-up (s) | 240K GPU Wh |
| --- | ---: | ---: | ---: | ---: | ---: |
| base0 | 4.57 / 7.02 | 328.62 / 313.15 | 332.62 / 317.10 | 0.52 / 0.72 | 23.83 / 11.64 |
| mtp1 | 4.16 / 7.46 | 366.52 / 362.92 | 369.79 / 366.29 | 0.53 / 0.92 | 25.82 / 13.17 |
| mtp3 | 3.60 / 6.93 | 366.48 / 363.67 | 368.66 / 366.30 | 0.53 / 0.93 | 25.80 / 13.16 |
| mtp7 | 3.44 / 6.90 | 366.39 / 364.58 | 368.49 / 366.88 | 0.52 / 0.97 | 25.80 / 13.17 |
| d43 | 3.47 / 6.93 | 336.43 / 336.28 | 338.26 / 339.17 | 0.48 / 0.95 | 23.76 / 12.19 |
| d47 | 3.43 / 7.07 | 336.48 / 334.60 | 338.87 / 337.68 | 0.49 / 1.03 | 23.79 / 12.15 |
| d83 | 3.45 / 6.92 | 336.37 / 337.01 | 338.18 / 339.82 | 0.48 / 0.98 | 23.78 / 12.21 |
| d87 | 3.42 / 7.04 | 336.65 / 335.46 | 339.00 / 338.35 | 0.49 / 0.99 | 23.83 / 12.17 |

The B70 saved about 2.2 seconds generating the list with `d83` compared with `base0`, but spent 7.75 seconds longer on the input. The T4 pair used about half the measured GPU energy of the B70 in the baseline. This comparison excludes the rest of each machine.

## Writing and coding

| Mode | Prose (s) | SQL (s) | 240K accepted (%) | Prose accepted (%) | B70 peak MiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| base0 | 2.89 / 3.49 | 0.79 / 1.10 | — | — | 27697 |
| mtp1 | 2.44 / 4.20 | 0.65 / 1.14 | 100.00 / 99.33 | 46.45 / 42.58 | 28966 |
| mtp3 | 3.08 / 5.02 | 0.52 / 1.03 | 97.37 / 95.67 | 26.54 / 21.56 | 28968 |
| mtp7 | 4.30 / 6.94 | 0.63 / 1.29 | 84.72 / 84.72 | 11.74 / 11.05 | 28975 |
| d43 | 3.13 / 5.43 | 0.48 / 1.07 | 82.17 / 78.28 | 22.82 / 21.56 | 28010 |
| d47 | 3.63 / 6.86 | 0.48 / 1.18 | 42.48 / 44.03 | 9.78 / 9.67 | 28017 |
| d83 | 2.80 / 5.41 | 0.49 / 1.12 | 83.53 / 83.53 | 23.32 / 22.33 | 28192 |
| d87 | 3.75 / 6.93 | 0.49 / 1.17 | 43.24 / 48.32 | 10.10 / 9.43 | 28199 |

MTP 7 accepted about 85% of proposed tokens on the long list and only 11–12% on prose. With free writing, MTP 1 returned the shortest mean time on the B70. Both outputs were near the low end of the word range. On the T4 pair the baseline was fastest for prose. The SQL test is one short query, so differences of a few hundredths of a second carry little weight.

## Larger batches and the near-full window

With batch 4,096 and microbatch 512, baseline time fell from 332.62 to **292.84 seconds** on the B70 and from 317.10 to **262.41 seconds** on the T4 pair. The B70 returned all 28 fields correctly. The T4 pair scored 27/28, marking Sonnenau as missing with seed 41. The same input passed at 512/256. Both follow-ups passed on both systems. Two seeds cannot tell us why one answer changed.

With **260,043 actual input tokens**, both systems returned all 14 fields and the correct follow-up code. The T4 pair finished the first answer about 43 seconds sooner. This was a single check with speculation off.

| Mode | Input | Runs if completed | Input time (s) | Decode (tok/s) | Total (s) | Follow-up (s) | GPU Wh |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| base0 | 240K | 2 | 288.83 / 258.52 | 37.62 / 39.88 | 292.84 / 262.41 | 0.52 / 0.79 | 21.34 / 9.62 |
| d83 | 240K | 2 | 292.29 / OOM | 83.41 / OOM | 294.13 / OOM | 0.48 / OOM | 21.10 / OOM |
| base0 | 260K | 1 | 331.18 / 287.89 | 35.83 / 39.18 | 335.40 / 291.90 | 0.55 / 0.81 | 24.48 / 10.68 |

On the B70, DFlash Q8 with three proposals returned all 28 fields and both follow-ups correctly. The T4 pair ran out of VRAM during the 4K primer at 4,096/512 (OOM). Keeping the batch at 4,096 and reducing the microbatch to 256 [worked on both inputs](https://github.com/LyriC-spec/tesla-t4-llm-benchmarks/blob/0546f331b3a07dc69a6daf9c7df8e6acd70b6abd/benchmarks/qwen4-mtp-dflash-256k/micro.csv). The T4 pair then averaged 321.62 seconds and 56.07 tokens/s with 28/28 fields and both follow-ups correct. That retry uses a different microbatch and is separate from the table.

## Correctness and repeatability

All 32 lookup answers and 16 follow-ups in the main comparison matched byte for byte between systems. Every field and follow-up passed, as did all five SQLite fixtures per response. The B70 met the 100–140 word constraint in 9 of 16 prose responses. The T4s met it in 12 of the same 16 and in 15 of 20 including the two additional controls. This checks length only. Two seeds and a predictable list format cannot establish general chat quality or speed.

In the timed series, the B70 reached 71 °C on the GPU and 78 °C on memory. The monitored PCIe error counters did not increase. When the card was needed elsewhere, the benchmark yielded. We discarded interrupted attempts and retained only complete requests with their follow-ups. For the near-full check, we restarted the server and repeated the warm-up and primer before sending the 260K input.

## How to repeat the comparison

### Hardware and models

One ASRock Arc Pro B70 (32 GB, 275 W cap) in an external enclosure on a Minisforum MS-02 Ultra (Core Ultra 9 285HX, 64 GB, Ubuntu 26.04.1, Linux 7.0.0-48, xe, libze-intel-gpu1 26.35.39758.10-0). The front USB4 v2 / Thunderbolt 5 link reported 80 Gbit/s in each direction. The enclosure bridge reported PCIe 16 GT/s ×4 and the GPU endpoint 2.5 GT/s ×1, as in the [earlier link checks](../b70-usb4-40-vs-80/method.md). We did not measure payload bandwidth here. The test container had access to one GPU. Other work could use the host's second card. See the [40 vs 80 Gbit/s test](../b70-usb4-40-vs-80/README.md) for a separate experiment on link speed.

The [two T4s](https://github.com/LyriC-spec/tesla-t4-llm-benchmarks/tree/0546f331b3a07dc69a6daf9c7df8e6acd70b6abd/benchmarks/qwen4-mtp-dflash-256k/) used tensor parallelism and NCCL on a different host. The B70 used a local SYCL build based on [llama.cpp b13537](https://github.com/ggml-org/llama.cpp/tree/3e09b6332076c062356d4fd3201247cb2d2b8d7d) with [B70-specific changes](../../patches/llama.cpp/b13537/README.md), compiled with IntelLLVM 2026.1.1. Server SHA-256 `69e1e38a7a1b162e5ea2f361506973ad420e335e10e2f51e66b74e645962a828`. These settings describe the measured build. A stock binary can give different results. This comparison covers both complete systems, including software and host differences.

[Unsloth Qwen4-35B-A3B UD-Q4_K_XL](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/tree/3260a77d6f04ad2a5b227b1915b6a1d148140fad/UD-Q4_K_XL) · [IncoAI DFlash-2](https://huggingface.co/incoai/Qwen4-35B-A3B-DFlash2) · [maternion GGUF files](https://huggingface.co/maternion/Qwen4-35B-A3B-DFlash2-GGUF/tree/7be07e1b0043b6de7365249638ff8444041f6c9c) · [SHA-256 checksums](models.sha256)

The target contains one MTP layer (`qwen4exp.nextn_predict_layers = 1`). The second shard contains the per-layer embedding table (`per_layer_token_embd.weight`). The server mapped 10,986.57 MiB on the CPU. The mapping size does not tell us how much RAM was resident. All 42 target layers ran on GPU. Both DFlash-2 files use a block size of eight, selector top-k 16 and `attn_input` at layers 20, 24, 28, 32 and 36. Q4 and Q8 refer to draft weights. We used the same target weights and Q8_0 K and V settings for all timed runs.

### Launch on a single B70

Expose only the intended card as SYCL0. Start a fresh server for each mode from the directory containing the four GGUF files and the build directory.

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
          --spec-draft-model "Qwen4-35B-A3B-DFlash2-$quant.gguf") ;;
  *) exit 2 ;;
esac
build/bin/llama-server -m Qwen4-35B-A3B-UD-Q4_K_XL-00001-of-00002.gguf \
  --alias qwen4 --host 127.0.0.1 --port 18886 --split-mode none \
  --device SYCL0 --override-tensor per_layer_token_embd.weight=CPU,token_embd.weight=SYCL0 --no-host \
  --main-gpu 0 --gpu-layers all -fit off --parallel 1 --cache-ram 0 \
  --no-context-shift --ctx-size 262144 --batch-size 512 --ubatch-size 256 \
  --flash-attn on --cache-type-k q8_0 --cache-type-v q8_0 -lv 4 --jinja \
  --temp 1 --top-p 0.95 --top-k 64 --min-p 0 \
  --chat-template-kwargs '{"enable_thinking":false}' "${spec[@]}"
```

### Workload

Use [the same Python replay script and inputs as the T4 run](https://github.com/LyriC-spec/tesla-t4-llm-benchmarks/tree/0546f331b3a07dc69a6daf9c7df8e6acd70b6abd/benchmarks/qwen4-mtp-dflash-256k/#replay-and-scoring) in a second terminal. The script runs against the local server on port 18886. Use this sequence for each mode from the T4 benchmark directory.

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
    python3 reproduce.py --target 240000 --seed "$seed"
done
```

The mode order was `base0 d43 mtp3 d87 mtp7 d83 mtp1 d47`. Each long journal gets one follow-up that includes the model's answer. The CSV records the original journal hash on that row. All other prompts start without cached tokens. Four preliminary checks, arithmetic warm-ups and seed 43 primers are excluded.

For [the larger batches](large.csv), change the server flags to `--batch-size 4096 --ubatch-size 512`. Start a fresh server for each mode, first `base0` and then `d83`. Run the following in a second terminal. The 260K check uses just one seed and includes its own follow-up.

```bash
mode=base0  # match the server
python3 reproduce.py --task warm
python3 reproduce.py --target 4096 --seed 43
if [ "$mode" = base0 ]; then
    python3 reproduce.py --target 240000 --seed 41
    python3 reproduce.py --target 240000 --seed 42
    python3 reproduce.py --target 260000 --seed 41
else
    python3 reproduce.py --target 240000 --seed 42
    python3 reproduce.py --target 240000 --seed 41
fi
```

### Check the tables offline

Save the [T4 requests.csv](https://github.com/LyriC-spec/tesla-t4-llm-benchmarks/blob/0546f331b3a07dc69a6daf9c7df8e6acd70b6abd/benchmarks/qwen4-mtp-dflash-256k/requests.csv) as `t4/requests.csv` in this directory and run `python3 compare.py`. The script verifies the source checksum, matches settings, seeds, initial input hashes and prompt counts, then writes [paired.csv](paired.csv). Each rate or duration averages two runs. Acceptance pools accepted and proposed tokens before division.

Decode and prefill rates come from server timings. Elapsed time covers the non-streaming HTTP request through the final token, excluding model load and input sizing. The B70 energy counter (xe hwmon) and T4 NVML totals cover the monitoring interval, including local input sizing. The two sensors need not cover exactly the same components. Host and enclosure power are outside the comparison. B70 memory is the server's sampled resident VRAM from xe fdinfo. T4 memory includes driver reservations. One-second samples can miss peaks.
