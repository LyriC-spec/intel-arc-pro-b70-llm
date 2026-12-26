# Qwen4-35B-A3B on one Arc Pro B70 and two Tesla T4s

[Follow-up at 256K with Q8_0 KV cache](../qwen4-mtp-dflash-256k/README.md) includes tests at 240K and a near-full baseline check.

**The decode lead changed with input length.** With seven MTP proposals, the B70 over USB4 v2 generated a 150-token list at 171.08 tokens/s after 4K input tokens. Two T4s reached 95.09. After 120K input tokens, the T4 pair led at 82.56 versus 65.70. Yet the B70 returned the complete answer about 37 seconds earlier because it read the document faster.

[80 B70 requests](requests.csv) · [Paired results](paired.csv) · [T4 results and replay](https://github.com/LyriC-spec/tesla-t4-llm-benchmarks/tree/44609ebdfa50a597e6435efe3c64a7c85a6fad2e/benchmarks/qwen4-mtp-dflash/) · [Four separate startup checks](checks.csv) · [Batch check](large.csv) · [Offline comparison script](compare.py)

We tested the same Qwen4-35B-A3B UD-Q4_K_XL weights with a 131,072-token context, FP16 KV cache, German prompts, sampling settings and seeds on 26 December 2026. Each system ran eight shared modes. We excluded the two T4-only controls for output replication from the paired results.

## Settings by workload

- **New long documents, short answers.** Start without speculation. At a batch size of 512 and microbatch size of 256, the B70 finished in 112.93 s and the pair in 138.92 s. Larger batches saved more time here than any speculative mode.
- **Structured output.** MTP with seven proposals led both lookups on both systems. With three proposals the B70 reached 63.91 tokens/s at 120K, close to the 64.30 with DFlash Q4. The T4s reached 71.73 with MTP and 61.43 with DFlash Q4.
- **Free writing.** On the B70, MTP with one proposal produced 72.79 tokens/s and finished in 2.37 s. The T4 pair did best without speculation at 58.55 tokens/s. Seven MTP proposals reduced the rate on both systems.
- **SQL.** The B70 reached 158.47 tokens/s with DFlash Q4 and seven proposals. DFlash Q8 finished the same task in a similar time. This was a single short query with two seeds. Do not extrapolate to general coding performance.

## Decode rates in tokens per second

Each pair reads **one B70 / two T4s**. `base0` disables speculation, `mtp` uses built-in multi-token prediction and `d4` or `d8` selects the IncoAI DFlash-2 Q4_K_M or Q8_0 draft. The last digit is the maximum proposal count. The T4s used [mirrored output for DFlash](https://github.com/LyriC-spec/tesla-t4-llm-benchmarks/tree/44609ebdfa50a597e6435efe3c64a7c85a6fad2e/benchmarks/qwen4-mtp-dflash/#decode-rates-in-tokens-per-second) and the standard tensor split for the other paired settings.

| Mode | 4K lookup | 120K lookup | Prose | SQL |
| --- | ---: | ---: | ---: | ---: |
| base0 | 73.19 / 55.38 | 49.22 / 46.05 | 69.90 / 58.55 | 73.71 / 55.81 |
| mtp1 | 93.06 / 66.55 | 41.72 / 55.66 | 72.79 / 51.36 | 95.98 / 63.19 |
| mtp3 | 142.09 / 88.21 | 63.91 / 71.73 | 65.48 / 43.23 | 149.09 / 79.72 |
| mtp7 | 171.08 / 95.09 | 65.70 / 82.56 | 46.15 / 26.10 | 100.75 / 54.72 |
| d43 | 147.50 / 72.51 | 64.30 / 61.43 | 61.27 / 34.56 | 149.99 / 72.63 |
| d47 | 147.52 / 69.10 | 48.19 / 57.94 | 53.65 / 24.83 | 158.47 / 62.56 |
| d83 | 146.43 / 77.64 | 63.26 / 61.45 | 71.35 / 35.14 | 147.48 / 72.62 |
| d87 | 147.40 / 73.31 | 51.71 / 60.25 | 52.87 / 24.82 | 154.38 / 69.38 |

## Time to the full answer

The journals used 4,105 and 4,095 input tokens for the short test and 120,041 and 120,067 for the long one. The long input time is part of the total. The cached follow-up returned a single code in seven tokens.

| Mode | 4K (s) | 120K input (s) | 120K total (s) | Follow-up (s) | 120K GPU Wh |
| --- | ---: | ---: | ---: | ---: | ---: |
| base0 | 4.33 / 6.91 | 109.87 / 135.56 | 112.93 / 138.92 | 0.44 / 0.64 | 8.06 / 5.12 |
| mtp1 | 4.13 / 7.39 | 122.27 / 160.24 | 125.87 / 163.04 | 0.46 / 0.78 | 8.70 / 5.85 |
| mtp3 | 3.58 / 6.86 | 122.47 / 160.52 | 124.83 / 162.73 | 0.47 / 0.79 | 8.67 / 5.84 |
| mtp7 | 3.42 / 6.79 | 122.56 / 160.03 | 124.85 / 161.97 | 0.46 / 0.83 | 8.67 / 5.81 |
| d43 | 3.44 / 6.89 | 113.64 / 148.28 | 115.98 / 150.84 | 0.43 / 0.77 | 8.08 / 5.42 |
| d47 | 3.45 / 7.09 | 113.72 / 149.08 | 116.85 / 151.80 | 0.43 / 0.87 | 8.12 / 5.44 |
| d83 | 3.45 / 6.79 | 113.73 / 149.40 | 116.11 / 151.94 | 0.45 / 0.83 | 8.07 / 5.45 |
| d87 | 3.44 / 6.94 | 113.69 / 148.47 | 116.61 / 151.07 | 0.47 / 0.85 | 8.11 / 5.43 |

The T4 pair reported less GPU energy on the first long request in all eight modes. For example, with speculation off the counters showed 5.12 Wh across both T4s and 8.06 Wh on the B70. The systems use different sensors. These figures exclude the rest of each machine.

## Batch size check

We repeated the two long lookups with **batch 4,096 and microbatch 512** on the B70. We paired these with the [earlier T4 measurements from the same day](https://github.com/LyriC-spec/tesla-t4-llm-benchmarks/blob/02d6e52f8d8c03baf91a9d28e595a99b74e691ef/benchmarks/muse-glimmer-1m/qwen4-tp.csv). We matched the document hashes, seeds, token counts, scores and draft weights. Only this table uses the earlier T4 run.

| Setting | B70 512/256 | B70 4096/512 | T4s 512/256 | T4s 4096/512 |
| --- | ---: | ---: | ---: | ---: |
| Off, full answer (s) | 112.93 | **97.87** | 138.92 | **112.88** |
| DFlash Q8, 3 proposals (s) | 116.11 | 98.44 | 151.94 | 116.94 |
| Off, decode (tok/s) | 49.22 | 49.33 | 46.05 | 46.51 |
| DFlash Q8, 3 proposals (tok/s) | 63.26 | 64.18 | 61.45 | 63.60 |

The gain came mostly from input processing. The B70 baseline went from 1,093 tokens/s to about 1,266. The B70 used the same binary for both runs. The T4 runs were separate builds with the same base revision and patches. The larger-batch test also had a shorter warm-up sequence. This comparison cannot isolate those factors or establish a universally optimal batch size.

To repeat the extra test, change the two batch flags below, start a fresh server for each mode and use an arithmetic warm-up followed by the 4K primer at seed 43. Run only the two 120K journals and follow-ups, in order 41 then 42 for `base0`, 42 then 41 for `d83`.

## Short tasks, draft acceptance and B70 memory

| Mode | Prose (s) | SQL (s) | 120K accepted (%) | Prose accepted (%) | B70 peak MiB |
| --- | ---: | ---: | ---: | ---: | ---: |
| base0 | 2.73 / 3.05 | 0.77 / 1.09 | — | — | 26833 |
| mtp1 | 2.37 / 3.81 | 0.64 / 1.13 | 100.00 / 100.00 | 46.70 / 46.75 | 27779 |
| mtp3 | 2.61 / 4.49 | 0.50 / 1.01 | 96.10 / 94.02 | 25.05 / 24.91 | 27782 |
| mtp7 | 3.61 / 7.33 | 0.63 / 1.27 | 84.72 / 84.72 | 11.61 / 10.24 | 27789 |
| d43 | 2.76 / 5.42 | 0.49 / 1.05 | 78.65 / 77.41 | 19.12 / 18.03 | 27235 |
| d47 | 3.12 / 7.66 | 0.48 / 1.17 | 44.03 / 45.67 | 8.66 / 7.77 | 27241 |
| d83 | 2.41 / 5.37 | 0.49 / 1.05 | 77.04 / 77.04 | 21.05 / 18.50 | 27416 |
| d87 | 3.17 / 7.67 | 0.48 / 1.10 | 48.32 / 48.32 | 9.40 / 7.77 | 27423 |

The B70 accepted 84.72% of MTP proposals with a limit of seven on the long list and 11.61% on prose. Acceptance alone cannot predict throughput. With one proposal, all draft tokens were accepted on the long list, yet the B70 slowed from 49.22 to 41.72 tokens/s. Peak sampled GPU and memory temperatures in the main B70 run were 71 °C and 76 °C. The monitored PCIe error counters did not increase during the requests.

## Checks and limitations

Both systems got all 448 journal fields, 16 follow-ups and 80 SQLite fixture checks right in the paired runs. The lookup and follow-up answers matched across systems. The SQL texts sometimes differed but passed the same fixtures. For the requested 100–140 words of German prose, 15 of 16 B70 answers and all 16 T4 answers met the length constraint. That score does not assess writing quality. Two seeds per task are too few to rank small differences confidently.

## How to repeat the comparison

### Hardware and models

One ASRock Arc Pro B70 (32 GB, 275 W cap) in an external enclosure on a Minisforum MS-02 Ultra (Core Ultra 9 285HX, 64 GB, Ubuntu 26.04.1, Linux 7.0.0-48, xe, libze-intel-gpu1 26.35.39758.10-0). The front USB4 v2 / Thunderbolt 5 link reported 80 Gbit/s in each direction. The enclosure bridge reported PCIe 16 GT/s ×4 and the GPU endpoint 2.5 GT/s ×1, as in the [earlier link checks](../b70-usb4-40-vs-80/method.md). We did not measure payload bandwidth here. The test container had access to one GPU. Other work could use the host's second card. See the [40 vs 80 Gbit/s test](../b70-usb4-40-vs-80/README.md) for a separate experiment on link speed.

The [two T4s](https://github.com/LyriC-spec/tesla-t4-llm-benchmarks/tree/44609ebdfa50a597e6435efe3c64a7c85a6fad2e/benchmarks/qwen4-mtp-dflash/) used tensor parallelism and NCCL on a different host. The B70 used a local SYCL build based on [llama.cpp b13537](https://github.com/ggml-org/llama.cpp/tree/3e09b6332076c062356d4fd3201247cb2d2b8d7d) with [B70-specific changes](../../patches/llama.cpp/b13537/README.md), compiled with IntelLLVM 2026.1.1. Server SHA-256 `69e1e38a7a1b162e5ea2f361506973ad420e335e10e2f51e66b74e645962a828`. These settings describe the measured build. A stock binary can give different results. This comparison covers both complete systems, including software and host differences.

[Unsloth Qwen4-35B-A3B UD-Q4_K_XL](https://huggingface.co/unsloth/Qwen4-35B-A3B-GGUF/tree/3260a77d6f04ad2a5b227b1915b6a1d148140fad/UD-Q4_K_XL) · [IncoAI DFlash-2](https://huggingface.co/incoai/Qwen4-35B-A3B-DFlash2) · [maternion GGUF files](https://huggingface.co/maternion/Qwen4-35B-A3B-DFlash2-GGUF/tree/7be07e1b0043b6de7365249638ff8444041f6c9c) · [SHA-256 checksums](models.sha256)

The target contains one MTP layer (`qwen4exp.nextn_predict_layers = 1`). The second shard contains the per-layer embedding table (`per_layer_token_embd.weight`). The server mapped 10,986.57 MiB on the CPU. The mapping size does not tell us how much RAM was resident. All 42 target layers ran on GPU. Both DFlash-2 files use a block size of eight, selector top-k 16 and `attn_input` at layers 20, 24, 28, 32 and 36. Q4 and Q8 refer to draft weights. The target and FP16 KV cache stay the same.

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
  --no-context-shift --ctx-size 131072 --batch-size 512 --ubatch-size 256 \
  --flash-attn on --cache-type-k f16 --cache-type-v f16 -lv 4 --jinja \
  --temp 1 --top-p 0.95 --top-k 64 --min-p 0 \
  --chat-template-kwargs '{"enable_thinking":false}' "${spec[@]}"
```

### Workload

Use [the same Python replay script and inputs as the T4 run](https://github.com/LyriC-spec/tesla-t4-llm-benchmarks/tree/44609ebdfa50a597e6435efe3c64a7c85a6fad2e/benchmarks/qwen4-mtp-dflash/#replay-and-scoring) in a second terminal. The script runs against the local server on port 18886. Use this sequence for each mode from the T4 benchmark directory.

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

The mode order was `base0 d43 mtp3 d87 mtp7 d83 mtp1 d47`. Each long journal gets one follow-up that includes the model's answer. The CSV records the original journal hash on that row. All other prompts start without cached tokens. Four preliminary checks, arithmetic warm-ups and seed 43 primers are excluded.

### Check the tables offline

Save the [T4 requests.csv](https://github.com/LyriC-spec/tesla-t4-llm-benchmarks/blob/44609ebdfa50a597e6435efe3c64a7c85a6fad2e/benchmarks/qwen4-mtp-dflash/requests.csv) as `t4/requests.csv` in this directory and run `python3 compare.py`. The script verifies the source checksum, matches settings, seeds, initial input hashes and prompt counts, then writes [paired.csv](paired.csv). Each value averages two runs. Acceptance pools accepted and proposed tokens before division.

Decode and prefill rates come from server timings. Elapsed time covers the non-streaming HTTP request through the final token, excluding model load and input sizing. The B70 energy counter (xe hwmon) and T4 NVML totals cover the monitoring interval, including local input sizing. The two sensors need not cover exactly the same components. Host and enclosure power are outside the comparison. B70 memory is the server's sampled resident VRAM from xe fdinfo. T4 memory includes driver reservations. One-second samples can miss peaks.
