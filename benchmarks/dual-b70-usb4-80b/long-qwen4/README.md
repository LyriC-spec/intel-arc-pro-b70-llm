# Qwen4-35B at 512K and one million tokens on two B70 eGPUs

**Qwen4 returned all eight revised codes at each length.** At 512K it copied a correct code to a second, wrong location. At one million tokens it got all 28 fields right across two lists. Reading the million-token journal and returning the list took **70 minutes 10 seconds** on average. A follow-up using that history took about two seconds.

[Coder-Next beyond its native context](../coder-yarn/README.md) fit one million tokens with YaRN and Q8 K/V on the same two B70 cards. It got 16/28 fields right at each length.

[Coder-Next vs Qwen4 on the same journals and six programming tasks](../coder-next/README.md) includes both direct and Markdown-stripped test results.

[Answers and timings](responses.jsonl) · [Every field](fields.csv) · [Summary](summary.csv) · [Launch settings](launch.sh) · [Model hashes](models.sha256)

| Input tokens including template | Correct fields | Current revisions | Old codes | Correct follow-ups | Input tok/s | Decode tok/s | List time | Follow-up |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| [240,020–240,028](../dense-vs-moe/35B-control.jsonl) | 28/28 | 8/8 | 0 | 2/2 | 699.27 | 34.75 | 5m 48s | 0.66 s |
| 524,387–524,391 | 27/28 | 8/8 | 0 | 2/2 | 405.96 | 16.32 | 21m 41s | 1.21 s |
| 1,000,076–1,000,091 | 28/28 | 8/8 | 0 | 2/2 | 238.40 | 9.73 | 70m 10s | 2.04 s |

The 240K control comes from the [previous comparison](../dense-vs-moe/README.md) with a 262,144-token window. Both new lengths used a 1,048,576-token window. Going from 512K to a million tokens increased list time by **3.24×**. Rates and times are arithmetic means across two requests. List time includes input processing and generation, excluding server startup, warm-up, input sizing and follow-up. The follow-up asks again for one revised code, with the previous answer visible.

## Where the error occurred

Each German journal has four revised codes, eight unchanged codes and two absent locations requiring `FEHLT`. In the second 512K list, Hirschwalde had a single entry, `293930`. Qwen4 returned `752018` for both Hirschwalde and Waldhagen. That was the latest value for Waldhagen. Counting only superseded codes would miss the error.

The [generator](../journal.py) kept locations, values and approximate positions fixed for each seed (41 and 42). Filler length and the order of the final questions can change. Two samples per length cannot establish an accuracy threshold or show that longer prompts improve recall. These are synthetic lookups.

## Setup and checks

We ran Qwen4-35B-A3B UD-Q4_K_XL on the [same two external 32 GB Intel Arc Pro B70 cards and patched llama.cpp b13537 SYCL build](../README.md#hardware-and-software). The rear card used USB4 at 40 Gbit/s and the front card used USB4 v2 at 80 Gbit/s. A 1:1 layer split put 42/42 layers on the GPUs. The per-layer token embedding tensor occupied about 10.73 GiB on the host. **K and V were FP16 at both lengths**, with 20 GiB for the main cache and 5 GiB for the indexer across both cards.

Peak sampled process VRAM was 25,526 MiB rear and 26,063 MiB front. Peak GPU and memory temperatures were 68 °C and 72 °C. Both cards showed zero change in monitored PCIe error counters during accepted requests. Interrupted attempts were discarded and retried as complete pairs. Every list started with zero cached tokens and finished with a stop response. No context shifting, thinking or speculative decoding. Temperature zero, one slot, batch 512, microbatch 256.

## Reproduce

From this directory in a checkout, run `python3 verify.py` to rebuild both CSVs offline. This regenerates each input, checks SHA-256, verifies code order against the text and compares expected fields with the 240K control. The journal text alone was 524,364–524,368 or 1,000,053–1,000,068 tokens. The template added 23.

For inference, put both GGUF shards together, verify them with `sha256sum -c` using [the manifest](models.sha256) from the model directory, then run `MODEL_DIR=/path/to/shards bash launch.sh` here. Check device order first. Once the local server is ready, run `python3 verify.py --repeat 524288` or `python3 verify.py --repeat 1000000`. The client prints fresh responses and per-field results to stdout. Timing will depend on hardware and build.
