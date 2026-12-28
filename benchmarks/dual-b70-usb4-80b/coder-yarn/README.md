# Qwen3-Coder-Next beyond 262K on two Intel Arc Pro B70 eGPUs

**The model fit at one million input tokens and generated 16.44 tokens/s, but got only 16 of 28 fields right.** It returned four superseded codes, missed another revision and repeated the old code in both follow-ups. For these long revision histories we would choose Qwen4. Its slower decode still produced a complete list sooner because it processed the long input faster.

[Coder responses](responses.jsonl) · [Per-field audit](fields.csv) · [Summary](summary.csv) · [Settings](launch.sh) · [GGUF hashes](models.sha256) · [Direct comparison and programming tasks](../coder-next/README.md)

## Two German journals per length

| Configuration | Actual input tokens | Fields right | Latest of 8 | Old of 8 | Follow-ups | Input tok/s | Decode tok/s | List time |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Coder-Next, YaRN, Q8 | 524,332 both | 16/28 | 0 | 8 | 0/2 | 357.43 | 26.11 | 24m 33s |
| [Qwen4, FP16](../long-qwen4/README.md) | 524,387–524,391 | 27/28 | 8 | 0 | 2/2 | 405.96 | 16.32 | 21m 41s |
| Coder-Next, YaRN, Q8 | 1,000,078–1,000,100 | 16/28 | 3 | 4 | 0/2 | 225.25 | 16.44 | 74m 09s |
| [Qwen4, FP16](../long-qwen4/README.md) | 1,000,076–1,000,091 | 28/28 | 8 | 0 | 2/2 | 238.40 | 9.73 | 70m 10s |

At 512K Coder-Next chose the earlier entry for every revision. At one million, the two runs scored 9/14 and 7/14. For example, in the second run it marked Waldhagen missing but placed its current code under Birkenau. Fewer exact old codes did not improve the total score.

Each list contains four revised codes, eight unchanged codes and two intentionally missing locations. The follow-up asks again for one revision with the answer visible. All four Coder-Next follow-ups returned the old code. The rates and times are means. List time includes input processing and generation, excluding loading, warm-up, sizing and follow-up.

**These lengths match by token count.** The [generator](../journal.py), seeds 41 and 42, expected values and approximate positions are shared. Different tokenizers require different filler lengths, which can also change the order of the final questions. The two configurations differ in model, quantization, cache format, scaling and execution settings. Two samples per length cannot isolate the cause of the errors. For byte-identical texts and FP16 caches see [the native comparison](../coder-next/README.md).

## How it fit

The [Qwen3-Coder-Next GGUF model card](https://huggingface.co/Qwen/Qwen3-Coder-Next-GGUF) lists 262,144 native tokens. We used its YaRN settings with scale 4 and original context 262,144. This is an experimental extension. Q4_K_M refers to weights, Q8_0 to both K and V.

The first setup with a 1,048,576-token window, equal split and microbatch 256 failed **before inference**. The first card had 1,824 MiB free and needed a 2,592 MiB compute buffer. We kept the memory checks enabled and changed three settings together.

| Setting | Completed runs |
|---|---|
| Context / batch / microbatch | 1,015,808 / 512 / 128 |
| Layer split weights | 47,53 in rear USB4 40 Gbit/s then front USB4 v2 80 Gbit/s order |
| Model buffers | 23,043 MiB rear and 23,119 MiB front, 49/49 layers on GPU |
| Q8_0 cache | 6,324 MiB per card |
| Compute buffers | 2,248 MiB rear and 2,247 MiB front |
| Peak sampled process VRAM | 32,072 MiB rear and 32,126 MiB front |

We ran the same [patched llama.cpp b13537 SYCL build and two external 32 GB cards](../README.md#hardware-and-software). Flash Attention on, one slot, temperature zero, default template, no draft model or context shift. Each pair used a fresh server and a warm-up. All lists started with zero cached tokens and finished with a stop response. No increases in monitored PCIe error counts. Peak GPU and memory temperatures were 66 °C and 68 °C.

## Reproduce

From this directory in a checkout, run `python3 verify.py` to regenerate the two CSV files from responses. It rebuilds and checks each journal and its SHA-256, then confirms the expected values against the shared 240K control. In the summary, `other` counts errors on revised locations only.

For inference, verify [the four model shards](models.sha256) in the model directory. Check device order and free memory first. Run `MODEL_DIR=/path/to/shards bash launch.sh` here and `python3 verify.py --repeat 524288` or `python3 verify.py --repeat 1000000` in another terminal. Use `--seed 41` or `--seed 42` and restart the server between seeds to mirror the original runs. The client prints fresh results to stdout.
