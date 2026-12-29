# Qwen3-Coder-Next vs Qwen4-35B on two external B70 cards

**For a long log with corrections, Qwen4 kept the latest values more reliably.** Both models answered all fields correctly through the 128K pair. On the two longest identical texts Coder-Next finished 36 seconds sooner on average, but returned seven old codes out of eight revisions. Qwen4 returned all eight current codes.

[Python API changes across 96 responses](../api-revisions/README.md) compares all four models through 240K and separates retired calls from formatting and import errors.

[Coder-Next beyond its native context](../coder-yarn/README.md) fit one million tokens with YaRN and Q8 K/V on the same two B70 cards. It got 16/28 fields right at each length.

**For six short programming prompts, both solved two tasks exactly as requested.** Removing only the outer Markdown fences raised both to four. Across the 45 individual checks, Coder-Next passed more, especially because it used the requested function name for the sliding window.

[Measured programming results](coding.csv) · [Generated answers](solutions.jsonl) · [Journal results](summary.csv) · [Field by field](fields.csv) · [Responses and timings](responses.jsonl) · [Launch script](launch.sh)

## Programming

One fresh answer per model to each of [six German prompts](tasks.json), with no tools or retries for quality. Each Python answer faced eight [test cases](cases.py) with unmodified inputs and exact expected types. SQLite used [five datasets](quality.py). We tested the returned text directly, then repeated the checks after [removing a single outer code fence](unfence.py) when present. We made no code edits. A task passes only when every check succeeds.

| Task | Coder raw | Qwen4 raw | Coder without fences | Qwen4 without fences |
|---|---:|---:|---:|---:|
| Merge maintenance windows | 8/8 | 0/8 | 8/8 | 8/8 |
| Repair revision and deletion handling | 7/8 | 8/8 | 7/8 | 8/8 |
| Order dependent services | 0/8 | 0/8 | 8/8 | 8/8 |
| Find peak event window | 0/8 | 0/8 | 8/8 | 0/8 |
| Repair JSON path comparison | 5/8 | 0/8 | 5/8 | 7/8 |
| Aggregate positive measurements in SQL | 5/5 | 5/5 | 5/5 | 5/5 |
| **Checks** | **25/45** | **13/45** | **41/45** | **36/45** |
| **Complete tasks** | **2/6** | **2/6** | **4/6** | **4/6** |

Coder-Next lost the deletion at revision 8 when an older value at revision 6 followed it. Qwen4 named its window function `times_peak` instead of the requested `peak`, so none of those calls could run. Both missed a type change from zero to false inside a dictionary in a list. A single interface mistake can cost eight checks. The checks are correlated, and this small set says little about larger projects or agent workflows.

Across the six requests Coder-Next took 13.72 s with mean decode of 86.44 tok/s. Qwen4 took 17.98 s at 69.80 tok/s. Output lengths differ. These times exclude model loading, warm-up and grading.

## Which cabinet code is current?

Each pair uses two seeds, 41 and 42, and the same [journal generator](../journal.py) and [input hashes](plan.json) for both models. Each list asks for four revised codes, eight unchanged codes and two missing locations. The follow-up asks again for one revision with the list visible. Each list starts with zero cached tokens. The follow-up reuses the history.

| Model | Actual input tokens | Correct fields | Current revisions | Old codes | Correct follow-ups | Decode tok/s | Mean list time |
|---|---:|---:|---:|---:|---:|---:|---:|
| Coder | 16,411–16,412 | 28/28 | 8/8 | 0 | 2/2 | 75.95 | 13.11 s |
| Qwen4 | 14,890–14,904 | 28/28 | 8/8 | 0 | 2/2 | 65.06 | 11.89 s |
| Coder | 65,489–65,507 | 28/28 | 8/8 | 0 | 2/2 | 58.90 | 51.97 s |
| Qwen4 | 59,383–59,420 | 28/28 | 8/8 | 0 | 2/2 | 51.85 | 49.09 s |
| Coder | 131,066–131,068 | 28/28 | 8/8 | 0 | 2/2 | 51.78 | 117.44 s |
| Qwen4 | 118,903–118,919 | 28/28 | 8/8 | 0 | 2/2 | 47.02 | 121.22 s |
| Coder | 239,937–239,945 | 21/28 | 1/8 | 7 | 0/2 | 39.66 | 261.26 s |
| Qwen4 | 217,688–217,701 | 28/28 | 8/8 | 0 | 2/2 | 35.83 | 297.06 s |

The same text uses fewer Qwen4 tokens. List time includes input processing and generation and is the more direct comparison here. At the longest length, Coder-Next found every unchanged and missing location, then repeated the old value in both follow-ups. Two samples per length cannot locate an exact failure threshold. See also the [separate Qwen4 runs at 240K, 512K and one million actual tokens](../long-qwen4/README.md).

## Configuration and reproduction

[Qwen3-Coder-Next Q4_K_M](https://huggingface.co/Qwen/Qwen3-Coder-Next-GGUF/tree/b82fb7382639d97b38fa7672e526c760c2fb358e/Qwen3-Coder-Next-Q4_K_M) used its default template and all 49 layers on GPU. Qwen4-35B-A3B UD-Q4_K_XL used 42/42 layers on GPU, per-layer embeddings on CPU and thinking disabled. Check [the six file hashes](models.sha256). These are two deployed configurations with different quantizations.

Both used the [same two 32 GB Intel Arc Pro B70 eGPUs](../README.md#hardware-and-software), rear USB4 40 Gbit/s first, front USB4 v2 80 Gbit/s second, patched llama.cpp b13537 SYCL, equal layer split, 262,144-token context, FP16 K/V, Flash Attention, batch 512, microbatch 256 and one slot. No draft model or context shift. Temperature zero, seed 41 for programming, 2,048 output cap for code, 384 for lists and 512 for follow-ups. No increase in monitored PCIe error counts.

From this directory in a checkout, run `python3 compare.py` to regenerate the CSVs offline from the responses and saved scores. It verifies journal hashes, checks the answers and reads [raw](scores.jsonl) and [unfenced](unfenced-scores.jsonl) grades without executing model output. For fresh inference run `MODEL_DIR=/path/to/shards bash launch.sh Coder` and then `python3 compare.py --repeat` in another terminal. Stop that server and repeat with `35B`. Fresh responses go to stdout.

To repeat grading, review the [saved answers](solutions.jsonl) and [container wrapper](score.py) first. Use an isolated test machine with Docker and a trusted local Linux image containing Python and SQLite. We used Python 3.12.3 for the Python 3.11 prompts. Each response ran separately as an unprivileged user without networking or GPU access, with read-only checks and resource limits. Never run `grade.py` directly on your host.

```bash
export GRADER_IMAGE=your-reviewed-local-image
python3 score.py > raw-check.jsonl
python3 unfence.py solutions.jsonl > plain.jsonl
ANSWERS=plain.jsonl python3 score.py > plain-check.jsonl
diff -u scores.jsonl raw-check.jsonl
diff -u unfenced-scores.jsonl plain-check.jsonl
```
