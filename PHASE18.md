# Phase 18 · WhatsApp profiles and identity review

On the Mac, choose **WhatsApp · multiple ZIPs for review**. Use one paired TXT and Markdown export per ZIP. Add a shared context if known. A context such as Durham records how you know someone. It does not establish a college or degree.

* **Review → Identities** lets you confirm several unique full-name suggestions in one action. Unmatched numbers are grouped separately. First names only narrow the choices. A unique matching phone on a two-way chat or three matching long messages on two days with the same sender label can link a new export. Conflicts and sparse exports need review. A reassigned number or copied messages can still mislead these checks.
* Reopening an identical ZIP retains its identity decision. Profiles show days with incoming messages in the latest attached export and recent themes. Keyword matches describe mentions only. A message about football says little about whether someone enjoys it.
* Tick **Suggest extra details** to run Gemma locally on selected short first-person or activity messages. This adds time. Separate prompts look for personal facts and discussion topics. Up to four additional verbatim phrases per export go to review, prioritising personal details and recurring topics. The Mac keeps the date and export line for checking. Only accepted profile information and activity summaries reach phone snapshots. Raw ZIPs stay local.
* Narrow statement patterns can save explicit former workplaces, education, meeting places and offers after identity resolution. A dated statement can become outdated. Check current employment separately. No delivery settings change.

## Evaluation on a Mac

[PAED](https://aclanthology.org/2023.acl-long.544/) informed the use of speaker-specific relations. [Persona extraction with natural language inference](https://arxiv.org/abs/2401.06742) motivated separating supported claims from plausible interpretations. Following [FActScore](https://arxiv.org/abs/2305.14251), score individual facts. Here a match requires the correct line, relation and phrase after case and whitespace normalisation.

Across 42 fictional messages with 27 labelled facts, the model comparison used only the verbatim span guard. These figures precede the application's additional filters and review limit.

| Method | Correct | Extra | Precision | Recall |
|---|---:|---:|---:|---:|
| Original rules at 8509a79 | 7 | 0 | 100% | 25.9% |
| Expanded rules | 10 | 0 | 100% | 37.0% |
| Gemma E4B | 18 | 1 | 94.7% | 66.7% |
| Qwen 3.5 9B | 18 | 2 | 90.0% | 66.7% |
| Mistral Nemo 12B | 23 | 6 | 79.3% | 85.2% |

Gemma had the fewest extra model claims and took 6.59 seconds of inference across both suites, compared with 9.89 and 16.67 seconds. It found just 3 of 10 facts on the harder split and misclassified one. No model can save directly. In a separate 12-message development check, a combined prompt found zero exact activities. A dedicated prompt found five of six and returned one longer phrase. This small test was used for tuning and cannot estimate real-world precision.

Run from mvp with installed local weights and llama-server.

```sh
uv run --locked python -m benchmarks.phase18_models --suite both gemma qwen mistral
uv run --locked python -m benchmarks.activities18
uv run --locked python -m unittest
node benchmarks/review11.cjs
node benchmarks/memory17.mjs
node benchmarks/phone9.cjs
node benchmarks/workspace15.cjs
```
