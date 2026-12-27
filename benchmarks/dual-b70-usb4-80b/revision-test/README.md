# When does Qwen3-Next 80B return a superseded code?

**At every tested length through 120K, Qwen3-Next picked all 16 current codes. At 128K, it returned four earlier codes, all in the same journal.** A pooled score of 52/56 hides that one document lost every update while three others were entirely correct.

[Compare these journals against Qwen3.8-27B and Qwen4-35B](../dense-vs-moe/README.md). Both smaller models found all 120 revisions on the same text.

[Per-field results](fields.csv) · [Raw synthetic responses](responses.jsonl) · [Summary](summary.csv) · [Offline checks and replay](check.py) · [Two B70 setup](../README.md)

![Current and previous code choices by input length and journal seed](revisions.svg)

Each group of four squares represents one journal. The squares follow the order of the four original entries in the text, with the corresponding replacements later in the same order. The earlier 240,000-token test covered only seeds 41 and 42.


K means 1,024 tokens. Each journal contains four revised codes, eight unchanged codes and two sites with no entry. The first two score columns refer only to the four revisions per journal.

| Target | Actual input range | Current / revised | Old / revised | Fields correct | Follow-ups correct | Decode (tok/s) | Total (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 16K | 16,402–16,422 | 16/16 | 0/16 | 56/56 | 4/4 | 75.86 | 12.30 |
| 32K | 32,785–32,797 | 16/16 | 0/16 | 56/56 | 4/4 | 67.64 | 23.06 |
| 64K | 65,489–65,545 | 16/16 | 0/16 | 56/56 | 4/4 | 59.16 | 48.19 |
| 96K | 98,276–98,321 | 16/16 | 0/16 | 56/56 | 4/4 | 54.81 | 77.26 |
| 112K | 114,644–114,685 | 16/16 | 0/16 | 56/56 | 4/4 | 53.69 | 92.84 |
| 120K | 122,840–122,877 | 16/16 | 0/16 | 56/56 | 4/4 | 53.29 | 101.23 |
| 128K | 131,037–131,068 | 12/16 | 4/16 | 52/56 | 3/4 | 52.07 | 109.88 |
| 240,000¹ | 239,937–239,945 | 1/8 | 7/8 | 21/28 | 0/2 | 39.86 | 247.39 |

¹ [Previous two runs](../README.md#long-context-on-the-pair), included for comparison. Each new length has four journals. Total time is for the initial list only.

## How we chose the three intermediate lengths

We started at 16K, 32K, 64K and 128K. To narrow the gap between the last clean result and the first stale answer, we tested the midpoint three times, keeping the half bounded by those two outcomes. All four journals passed at 96K, 112K and 120K. This leaves an 8K gap between measured points. We did not test every length or assume that a mistake persists at every longer length.

## A concrete miss

For seed 41, the code for Falkenort changed from 976192 to 314301. At 120K (122,845 input tokens) the model returned 314301 in both the list and the follow-up. At 128K (131,066 input tokens) both answers gave 976192. The other three changed entries in that journal also reverted to their exact earlier values. The model still handled every unchanged and absent site correctly in that journal.

Four synthetic journals are too few to establish a universal cutoff. Repeating the same journals across lengths makes the measurements dependent on each other. If an application needs the most recent value, verify the returned entry against the source and check for a later revision before using it.

## What we held constant

We used [the same Qwen3-Next-80B-A3B Instruct Q4_K_M file, server build and two eGPUs](../README.md#hardware-and-software) throughout. The rear B70 (USB4, 40 Gbit/s) came first, the front B70 (USB4 v2, 80 Gbit/s) second. One llama-server process used a 1:1 layer split. The context window stayed at 262,144 tokens, with FP16 K and V, batch 512, microbatch 256, one slot, temperature zero and no speculation. Only the amount of input varied by target. The original 16K measurement used a 32K window. We ran 16K again here with the same 256K window as the other lengths.

The [German journal generator](../journal.py) creates twelve sites with codes and asks about two sites that never appear. Four of the twelve have two codes each. The first versions occur at roughly 4%, 13%, 21% and 29% of the journal rows. Their replacements appear at 71%, 79%, 88% and 96%, respectively. The prompt asks for the last code in reading order. Within each seed, the sites, earlier codes, replacements and follow-up site stay fixed. Changing the number of filler rows also changes the final shuffle of the requested sites. This test cannot separate length from every effect of position or answer order.

We count a stale answer only when the model gives that site's exact earlier code. A missing, ambiguous or unrelated value is a separate error. Each fresh prompt starts with zero cached tokens. A separate follow-up asks for one of the four revised codes with the first answer included in the chat history. It can repeat an earlier mistake, so it is scored separately. All fields are synthetic.

## Reproduce the checks

From the repository checkout, change to this directory. Python 3 and the standard library are enough for the offline checks. The script regenerates every journal, verifies its SHA-256 hash and checks the order of the embedded values. It also checks the previous 240,000-token scores against [the original field data](../long-answers.csv).

```bash
python3 check.py
python3 plot.py
```

To run the model, use [the existing launcher](../launch.sh) with both devices visible in the order above. Set the two paths for your installation. Run one server at a time.

```bash
MODEL_DIR=/path/to/gguf LLAMA_SERVER=/path/to/llama-server bash ../launch.sh next-rear-first-1-1-256k
```

In another terminal in this directory, the following commands replay the three requested lengths on port 18886. Each invocation starts with a short arithmetic warm-up and prints the responses. It leaves the published files untouched. Run `python3 check.py --help` for the other measured targets. Our measurement driver warmed up once per server start.

```bash
python3 check.py --repeat 32768
python3 check.py --repeat 65536
python3 check.py --repeat 131072
```

The [response log](responses.jsonl) stores one list and its follow-up per line, in run order with the previous two cases appended. The input hash refers to the unformatted journal. Prompt counts include the chat template. Elapsed time covers the non-streaming request through the final token, excluding model load, input sizing and the follow-up. Token rates come from server timings. Each timing in [summary.csv](summary.csv) is an arithmetic mean.
