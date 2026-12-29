# Do four Qwen models still call a retired Python API at 240K?

**Qwen3-Next Instruct called the retired function in two of four 240K implementations. Qwen3-Coder-Next used the current API in all four.** Both 80B models had previously returned the [same seven obsolete cabinet codes](../coder-next/README.md) on two long journals. That agreement did not carry over to this programming task.

All four models saw the **same 24 project histories**, four per length. Each answer had to implement one small Python function after four interface changes. We ran six checks per answer against a mock module that exposes only the current API.

[All answers and timings](responses.jsonl) · [Per-function results](details.csv) · [By length](summary.csv) · [Test outcomes](scores.jsonl) · [Prompts and revisions](project.py) · [Launch settings](launch.sh)

## Which answers worked?

| Model | As returned | Outer fence removed if present | Existing import available too | Current names in requested functions |
|---|---:|---:|---:|---:|
| Qwen3.8-27B | 16/24 | 24/24 | 24/24 | 96/96 |
| Qwen4-35B-A3B | 16/24 | 16/24 | 24/24 | 96/96 |
| Qwen3-Next-80B-A3B Instruct | 22/24 | 22/24 | 22/24 | 93/96 |
| Qwen3-Coder-Next | 7/24 | 24/24 | 24/24 | 96/96 |

Each pass requires the requested function to pass all six checks. The first column counts passing standalone answers with no Markdown wrapper. We verified fences syntactically and executed the extracted code. An outer Markdown fence makes the original text invalid Python. The second column removes only a single enclosing fence. The third also makes the original module's `import gateway` available, with no change to function code. We added that diagnostic after observing missing imports. No model got feedback or another attempt to fix an answer.

- Coder-Next enclosed 17 answers in Markdown despite the plain-code instruction. Qwen3.8 did so eight times. All 144 checks per model passed after removing the fences.
- Qwen4 omitted the import eight times, including all four short controls. Those functions raised `NameError` on their own and worked with the existing import. All four 240K responses worked directly.
- Qwen3-Next failed 12 of 144 checks even with the import available. All 12 failures came from the two 240K answers for `peak`. Four of its answers also included an extra copy of the old example function. We test the requested function and report extra definitions separately.

## What broke at 240K?

For seed 43 the current call was `gateway.read_delta(zone_tag=config["cedar_site"])`. Qwen3-Next produced `gateway.read_coast(node_tag=config["cedar_site"])`. It used the current configuration key and measurement field but kept the old function and keyword. In the reversed version, seed 44, it kept only the old function name. Both calls failed with `AttributeError`. Coder-Next made the correct call in both directions.

| Target input | Qwen3.8-27B | Qwen4-35B | Next Instruct | Coder-Next |
|---|---:|---:|---:|---:|
| 2K control | 4/4 | 4/4 | 4/4 | 4/4 |
| 32K | 4/4 | 4/4 | 4/4 | 4/4 |
| 64K | 4/4 | 4/4 | 4/4 | 4/4 |
| 128K | 4/4 | 4/4 | 4/4 | 4/4 |
| 192K | 4/4 | 4/4 | 4/4 | 4/4 |
| 240,000 | 4/4 | 4/4 | **2/4** | 4/4 |

This table uses the existing-import condition after unwrapping fences. Both [Qwen3-Next](https://huggingface.co/Qwen/Qwen3-Next-80B-A3B-Instruct) and [Qwen3-Coder-Next](https://huggingface.co/Qwen/Qwen3-Coder-Next-GGUF) specify a native 262,144-token context. The GGUF notes also mention 131,072 tokens in a YaRN validation paragraph. We used no YaRN. Even the longest input plus output was inside the native window.

## Time to receive the function

| Model | Actual input at 240K | Mean elapsed | Mean decode tok/s |
|---|---:|---:|---:|
| Qwen3.8-27B | 239,983–240,037 | 530.93 s | 13.96 |
| Qwen4-35B | 239,994–240,048 | 345.65 s | 34.11 |
| Next Instruct | 240,054–240,110 | 247.43 s | 39.79 |
| Coder-Next | 240,054–240,110 | 260.29 s | 39.66 |

Arithmetic means cover all four requests per model, including failures. Elapsed time includes prefill and generation. It excludes waiting for GPUs, loading, warm-up, input sizing and grading. Output lengths vary. For the two 80B models the token counts matched at every length.

## Test design and limits

The German prompts start with `settings.py`, `records.py`, `gateway.py` and an old `report.py` example. Later changes replace the function name, keyword-only parameter, configuration key and measurement field. The model must sum or find the maximum of active measurements. Each task has a pair of histories with old and new names swapped. Change order reverses between the sum and maximum tasks. The changes occur around 36%, 51%, 67% and 82% of the synthetic CI log lines. The final request gives no current names.

The [six fixtures](grade.py) cover empty and inactive selections, negative values, duplicates, zero and mixed rows. A pass requires the correct type and value, one call with the configured target and unchanged inputs. [The integration check](integration.py) preloads the gateway binding. The grader records identifiers across the entire answer. [The offline verifier](verify.py) separately checks the four names in the requested function, so an extra example cannot hide a retired call.

These are two small task templates, each reversed, with one deterministic response per prompt. Six fixtures test the same function and are correlated. The old names appear in code and updates are explicitly marked in prose. This differs from the earlier journal task, where the old and new entries used the same format. The experiment cannot establish a general failure threshold, isolate a model architecture effect or predict accuracy on a live repository.

## Setup and reproduction

[Two 32 GB Intel Arc Pro B70 eGPUs and patched llama.cpp b13537 SYCL](../README.md#hardware-and-software), rear USB4 40 Gbit/s then front USB4 v2 80 Gbit/s. Equal layer split, all layers on GPU, Qwen4 per-layer embeddings on CPU. FP16 K/V, 262,144 context, Flash Attention, batch 512, microbatch 256, temperature zero, 1,024 output cap, one slot. No draft model or context shift. Thinking disabled for 27B and 35B. The two Next models used their default templates. Each completed request started with zero cached tokens and finished with a stop response. Interrupted requests were retried, with no scoring of partial output. No monitored PCIe error count increased in accepted runs.

[Weight hashes](models.sha256) include Qwen3.8 UD-Q5_K_M, Qwen4 UD-Q4_K_XL, [Next Instruct Q4_K_M](https://huggingface.co/unsloth/Qwen3-Next-80B-A3B-Instruct-GGUF/tree/6688872b7a4e5eb8a121ceea08009530a024ba1d) and [Coder-Next Q4_K_M](https://huggingface.co/Qwen/Qwen3-Coder-Next-GGUF/tree/b82fb7382639d97b38fa7672e526c760c2fb358e/Qwen3-Coder-Next-Q4_K_M). The models use different quantizations.

1. From this directory run `python3 selftest.py` and `python3 verify.py`. They check the generator, known solutions, intentional regressions, [input hashes](plan.json) and recorded results and rebuild both CSVs. They do not execute model output. The reference token counts in the plan use the Qwen4 tokenizer before the chat template.
2. For fresh inference check GPU order, put the verified shards together and run `MODEL_DIR=/path/to/shards bash launch.sh Coder`. In another terminal run `python3 replay.py Coder --target 240000` or omit the target for all 24 cases. Repeat with labels `Next`, `27B` and `35B`, one server at a time. Redirect stdout to new files. To grade fresh outputs concatenate the four complete JSONL files and set `ANSWERS` to that path.
3. For optional regrading review the answers and [Docker runner](score-both.py) first. Use a separate isolated test machine with a trusted local Linux image containing Python. We used Python 3.12.3. Each answer and condition runs in its own unprivileged container without network or GPU access, with read-only checks and resource limits. Never run either grader directly on your host.

```bash
GRADER_IMAGE=your-reviewed-local-image python3 score-both.py > checked.jsonl
diff -u scores.jsonl checked.jsonl
```
