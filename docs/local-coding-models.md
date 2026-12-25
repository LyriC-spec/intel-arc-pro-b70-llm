# Which local model for coding? Five models on one B70

Measured 23 and 24 December 2026 on one Intel Arc Pro B70 with our `b13537` build
([patches](../patches/llama.cpp/b13537/)). This is a small internal test, not a general ranking.

## Result

| | Muse Glimmer 1.5 | Qwen4 35B-A3B | Inkling 2 Mini | Ornith 1.5 35B | Nemotron 3.5 Lightning |
|---|---:|---:|---:|---:|---:|
| Quant | UD-Q4_K_XL | UD-Q4_K_XL | UD-Q4_K_XL | Q5_K_M | UD-Q5_K_XL |
| Small projects solved | **18/18** | 17/17¹ | **18/18** | 17/18 | 10/18 |
| Time for them | **820 s** | 1,458 s | 3,021 s | 1,937 s | 1,491 s |
| Tokens for them | 49,995 | 84,177 | 167,094 | 160,077 | 155,122 |
| Short coding tasks (4 × 12) | **48/48** | 43/48 | 47/48 | 46/48 | 43/48 |
| Tool-use tasks (4 × 8) | **32/32** | 28/32³ | **32/32** | 29/32³ | 28/32³ |
| Copy a value verbatim | 25/25 | 25/25 | 25/25 | 24/25 | 17/25, 25/25 with a token ban² |

¹ One run is missing because the time window ended. Time and tokens are for 17 runs.

² See below. The projects were run only with the ban, so 10/18 is already the result with it.

³ All misses of these three are one and the same task, an exact file comparison. Qwen4 and Nemotron only dropped the
final newline.

**Small projects:** six invented projects (Python, shell and one German document, three runs each), solved by the agent
OpenCode 2.3.0 in a container without network, then checked by hidden tests. We checked the tests
beforehand against reference solutions and wrong variants. The projects are too easy to separate the
first four models by the number solved. The effort differs much more.

**Thinking effort was not equal.** Muse Glimmer ran at `medium`, the setting we use every day. Inkling
and Qwen4 ran at the default of their chat template, which is `high`. Ornith can only switch thinking on
or off (on). The times therefore compare our settings, not the models alone.

Sampling: the vendor's values for Muse, Qwen4, Inkling and Ornith. Nemotron ran at temperature 0.6, top-p 0.95,
min-p 0.01, because NVIDIA's 1.0 / 0.95 did worse on verbatim copies (13/25 instead of 17/25).
Output limit 32,768 tokens. Single answers went up to 23,631 tokens, so a limit of 8,192, as we had in our client before, is too low.

## Nemotron 3.5: special characters

Nemotron often writes typographic characters instead of plain ones, for example the non-breaking hyphen
U+2011 in a host name. The answer looks right and is wrong for a program. Banning 36 tokens with
`logit_bias` (those containing U+2010, U+2011, U+202F, U+00A0, U+2009 or U+2007) raised verbatim copies
from 17/25 to 25/25. The short coding and tool tasks did not improve (42/48 and 28/32 with the ban). For the small
projects the ban was extended to 39 tokens.

We looked for a fault on our side first: chat template and tokenizer match the reference on 4,482 of
4,482 texts, and for a task it failed every time, the CPU build produced the same wrong function name in
7 of 7 runs. We removed the model from our configuration.

## Rules in AGENTS.md did not help Ornith

We wrote eight working rules from the mistakes in the first test (split the request into single demands, test edge
cases, check the diff before finishing, and so on), froze them, and only then wrote six new projects with
69 single checks. Three runs each:

| Ornith 1.5 | Solved | Single checks | Time |
|---|---:|---:|---:|
| without rules | 18/18 | 196/207 | 2,932 s |
| with rules | 18/18 | 197/207 | 4,046 s |

"Solved" means here that the core checks of a project passed, not all single checks. One run with rules had a correct
solution but did not stop and hit the 15-minute limit. In total the rules cost 38 % more time for the same result;
almost half of the extra time comes from that one run.

## Limits

* Six projects, three runs, German task descriptions. One or two solved projects more or less mean nothing.
* We wrote the tasks and the checks ourselves, with AI assistants.
* One quant per model.
