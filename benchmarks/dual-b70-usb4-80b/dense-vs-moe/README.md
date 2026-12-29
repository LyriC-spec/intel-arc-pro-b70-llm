# Dense vs MoE on two Arc Pro B70 cards

**Qwen4-35B-A3B and Qwen3.8-27B found all 120 revised codes across the same 30 German journals.** On the two longest texts, Qwen4 finished the list in 298 seconds on average, compared with 472 seconds for the dense 27B. Qwen3-Next-80B took 247 seconds and returned seven superseded values out of eight revisions on those two texts.

[Python API changes across 96 responses](../api-revisions/README.md) compares all four models through 240K and separates retired calls from formatting and import errors.

[Coder-Next beyond its native context](../coder-yarn/README.md) fit one million tokens with YaRN and Q8 K/V on the same two B70 cards. It got 16/28 fields right at each length.

[Coder-Next vs Qwen4 on the same journals and six programming tasks](../coder-next/README.md) includes both direct and Markdown-stripped test results.

[Qwen4 at 512K and one million tokens](../long-qwen4/README.md) returned all 16 revisions correctly and mixed up one unchanged location at 512K.

[Timings and counts](summary.csv) · [27B answers](27B.jsonl) · [35B answers](35B.jsonl) · [80B answers](../revision-test/responses.jsonl) · [Run locally](#reproduction)

| Model | Type | Current revisions | Exact old codes | All fields correct | Follow-ups correct |
| --- | --- | ---: | ---: | ---: | ---: |
| [Qwen3.8-27B](27B-fields.csv) | Dense | 120/120 | 0 | 420/420 | 30/30 |
| [Qwen4-35B-A3B](35B-fields.csv) | MoE | 120/120 | 0 | 420/420 | 30/30 |
| [Qwen3-Next-80B-A3B Instruct](80B-fields.csv) | MoE | 109/120 | 11 | 409/420 | 27/30 |

![Revision outcomes on identical text. The 80B returned four old codes at 128K and seven at 240,000.](revisions.svg)

The fastest model to get every field right in this sample was Qwen4. The two MoE models differ in accuracy, and the dense model tied one of them. With different model generations, quantizations, tokenizers and training data, these results cannot isolate the effect of the architecture.

## Same text, different input lengths

We used [the 80B run](../revision-test/README.md) as a fixed reference and ran the two smaller models on December 27, 2026. We checked the SHA-256 of every unformatted prompt against that reference. All three received exactly the same journal, including filler, values, order and question. Each used its own chat template. The follow-up included that model's own answer.

**The labels on the chart are 80B targets.** K means 1,024 tokens. For the 128K group, the dense model saw 118,818–118,908 tokens, Qwen4 saw 118,829–118,919 and Qwen3-Next saw 131,037–131,068. For the longest group, those ranges were 217,677–217,690, 217,688–217,701 and 239,937–239,945. These counts include the template.

For example, the last code for Falkenort in journal 41 was 314301. At the 128K target the 27B and 35B gave 314301. The 80B returned the earlier 976192, then repeated it on the follow-up. All four misses at that length came from this one journal. The other three were correct.

## Time to get the list

Each cell gives **seconds to the complete list / decode tokens per second**, averaged over journals. For the same document, elapsed time is easier to compare across tokenizers. Timings exclude loading, token counting, warm-up and follow-ups.

| 80B target | 27B Dense | 35B MoE | 80B MoE |
| --- | ---: | ---: | ---: |
| 16K | 26.88 / 23.77 | 12.02 / 64.19 | 12.30 / 75.86 |
| 32K | 48.84 / 22.22 | 22.59 / 59.39 | 23.06 / 67.64 |
| 64K | 98.53 / 19.74 | 49.95 / 49.69 | 48.19 / 59.16 |
| 96K | 154.45 / 18.57 | 82.63 / 49.25 | 77.26 / 54.81 |
| 112K | 184.86 / 18.32 | 102.19 / 46.82 | 92.84 / 53.69 |
| 120K | 200.47 / 18.18 | 111.41 / 47.00 | 101.23 / 53.29 |
| 128K | 216.41 / 18.00 | 122.24 / 45.85 | 109.88 / 52.07 |
| 240,000 | 471.72 / 14.04 | 297.93 / 35.38 | 247.39 / 39.86 |

## Control at similar token counts

The tokenizer difference raised a question. Would the two smaller models still find the revisions if they had to process as many tokens as the 80B? **Both found all 24 revisions across the six longer journals.** All 84 fields and six follow-ups per model were correct.

We added filler rows for the 27B and 35B, keeping their texts identical to each other. The sites, codes, replacements and follow-up site matched the corresponding 80B journals. The absolute positions and the order of the requested sites can change. This comparison aligns token budgets approximately and changes the document. It cannot isolate token count as the cause of the 80B misses.

| Target | Model | Actual prompt tokens | Current codes | Seconds per list | Decode (tok/s) |
| --- | --- | ---: | ---: | ---: | ---: |
| 128K | 27B | 131,053–131,147 | 16/16 | 244.65 | 16.85 |
| 128K | 35B | 131,064–131,158 | 16/16 | 140.16 | 44.44 |
| 128K | 80B reference | 131,037–131,068 | 12/16 | 109.88 | 52.07 |
| 240,000 | 27B | 240,009–240,017 | 8/8 | 538.61 | 13.97 |
| 240,000 | 35B | 240,020–240,028 | 8/8 | 347.59 | 34.75 |
| 240,000 | 80B reference | 239,937–239,945 | 1/8 | 247.39 | 39.86 |

The 80B rows repeat the original reference. The other four rows are additional measurements and are excluded from the 30-journal totals.

[Control summary](control.csv) · [27B responses](27B-control.jsonl) · [35B responses](35B-control.jsonl) · [27B fields](27B-control-fields.csv) · [35B fields](35B-control-fields.csv)

## Method

The [journal generator](../journal.py) inserts four codes that are later replaced and eight that stay current. It also asks about two sites that never occur. Each of the four seeds (41–44) uses the same codes across the first seven lengths. The 240,000 group uses only 41 and 42. A repeated earlier code must match that site's old value exactly. Missing, ambiguous and unrelated replies count separately. The follow-up asks about one changed site and is scored separately because it can repeat an error from the list.

All models used [the same host, SYCL build and two 32 GB eGPUs](../README.md#hardware-and-software). The rear card over 40 Gbit/s USB4 came first and the front card over 80 Gbit/s USB4 v2 second. We used llama.cpp b13537, 1:1 layer split, a 262,144-token window, FP16 K and V, batch 512, microbatch 256, one slot and temperature zero. Speculative decoding was off. The two smaller models ran with thinking disabled. The 80B used its Instruct template. Each new list had zero cached tokens. The follow-up reused the chat history. We restarted interrupted pairs and kept only complete pairs.

The [GGUF files](models.sha256) were UD-Q5_K_M for the dense 27B, UD-Q4_K_XL for the 35B and Q4_K_M for the 80B. For Qwen4 the per-layer embedding table stayed CPU-mapped. We saw 42/42 layers offloaded and a 10,986.57 MiB CPU-mapped model buffer. The 27B offloaded 66/66 layers with 8,192 MiB of KV cache on each card.

These are a few related synthetic journals, with repeated values across lengths. A perfect score here does not guarantee reliable retrieval on other documents. The task measures revision lookup.

## Reproduction

From a repository checkout, change to this directory. Use Python 3 with standard library modules and LF line endings. The offline checks read the 80B reference directly, verify the input hashes, regenerate and score every field, then write the CSV files. The chart uses the summary.

```bash
python3 compare.py
python3 plot.py
```

For inference, verify the files with [models.sha256](models.sha256) and expose the two cards in the same order. Edit the paths below. The [launcher](launch.sh) accepts `27B`, `35B` or `80B`. Use one server at a time.

```bash
MODEL_DIR=/path/to/gguf LLAMA_SERVER=/path/to/llama-server bash launch.sh 35B
```

In another terminal, choose a reference group by target. The replay warms up the server and prints new answers, leaving the published data intact. The original measurements warmed up once per server start.

```bash
python3 compare.py --repeat 131072
python3 compare.py --repeat 240000
```

For the longer control journals use either smaller model and add `--control`. For the 80B reference use the original commands above.

```bash
python3 compare.py --repeat 131072 --control
python3 compare.py --repeat 240000 --control
```
