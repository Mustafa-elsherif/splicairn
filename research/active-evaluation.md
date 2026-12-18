# Can a coding agent use the selected evidence?

**The planner missed its adoption target.** We wanted more correct repairs than lexical retrieval without additional regressions, with mandatory rules intact. All retrieval arms retained the rule. Correct evidence often reached the model, yet no planner or handoff condition solved a task. These paths remain optional.

## Protocol

[The runner](../bench/active_edits.py) uses Qwen2.5-0.5B-Instruct locally, greedy decoding, seed 408, MiniLM, the cached Jina code ONNX encoder and a 192-unit retrieval budget. The generation model ran on a Windows RTX 4060 Laptop GPU. The existing research environment used Torch 2.8.0+cu128 and Transformers 4.57.6, outside the release package constraints. The code profile used CPU ONNX. Trials ran in shuffled order per case and shared caches. Timings include retrieval, prompting, generation and result handling. The semantic diagnostic reused precomputed scores, so its time excludes topic encoding.

Each set has **three distinct contracts**, each queried once by name and once by paraphrase. They are correlated synthetic controls. The edit tool writes a Python function computing a rate times an input plus a fixed fee. Two numbers come from the model. No candidate patches are offered. Only a trusted template and validated integers can run. Six behavioral checks per repair compare with repeated addition and a fixed fee. One input was initially correct. Breaking it counts as a regression. Rejected responses leave the original behavior intact. These are restricted coding tasks, with no independent open-ended patch or debugging capability established.

Evidence counts packets containing the complete target sentence. Other claims counts distractor sentences across all six packets. Tokens use the retrieval tokenizer. Tokens, UTF-8 bytes, operation counts and seconds are means. Logical operations count an inference and result check, plus retrieval, handoff read and accepted edit when applicable. They exclude setup and the separate embedding diagnostic. Raw observations record prompt lengths, memory, and retrieval times.

## Free generation

A strict parser accepted one comma-separated pair of one- or two-digit integers within 12 generated tokens. [Trial rows](../bench/evidence/v4/edits.jsonl)

| Condition | Evidence /6 | Other claims | Edited /6 | Solved /6 | Checks /36 | Regressions /6 | Tokens | Bytes | Ops | Seconds |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| none | 0 | 0 | 6 | 0 | 0 | 6 | 0 | 0 | 3 | 0.71 |
| lexical | 6 | 12 | 0 | 0 | 6 | 0 | 133.5 | 405.17 | 3 | 0.96 |
| dense | 6 | 11 | 0 | 0 | 6 | 0 | 154.5 | 453 | 3 | 1.23 |
| code | 6 | 12 | 0 | 0 | 6 | 0 | 156.5 | 460.17 | 3 | 1.75 |
| hybrid | 6 | 12 | 0 | 0 | 6 | 0 | 156.5 | 460.17 | 3 | 1.13 |
| focus | 3 | 0 | 0 | 0 | 6 | 0 | 17 | 73.67 | 3 | 0.96 |
| planner | 6 | 6 | 0 | 0 | 6 | 0 | 41 | 170.33 | 3 | 0.83 |
| explicit | 6 | 0 | 0 | 0 | 6 | 0 | 27 | 115.67 | 3 | 1.15 |
| active | 6 | 0 | 0 | 0 | 6 | 0 | 27 | 115.67 | 4 | 1.2 |
| reverse | 6 | 12 | 0 | 0 | 6 | 0 | 133.5 | 405.17 | 3 | 1.18 |

All six no-memory edits regressed. Every retrieval condition had zero accepted edits. Responses included prose and “rate,fee” even when the values appeared in the prompt. The six passing checks in each retrieval arm came from the original function. Counting them as successful repairs would be misleading.

## Exploratory constrained follow-up

After the first failure we used disjoint topics and single-digit values. A grammar forced a digit, a comma and another digit. The changed contracts and smaller search space prevent attributing differences solely to decoding. [Trial rows](../bench/evidence/v4/grammar.jsonl)

| Condition | Evidence /6 | Other claims | Edited /6 | Solved /6 | Checks /36 | Regressions /6 | Tokens | Bytes | Ops | Seconds |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| none | 0 | 0 | 6 | 0 | 0 | 6 | 0 | 0 | 3 | 0.31 |
| lexical | 6 | 12 | 6 | 0 | 2 | 5 | 136.5 | 403 | 4 | 0.33 |
| dense | 6 | 11 | 6 | 0 | 1 | 6 | 138.17 | 405.5 | 4 | 0.35 |
| code | 6 | 12 | 6 | 2 | 15 | 4 | 159.5 | 457.67 | 4 | 0.83 |
| hybrid | 6 | 12 | 6 | 0 | 2 | 6 | 136.5 | 403 | 4 | 0.35 |
| focus | 3 | 0 | 6 | 0 | 2 | 6 | 17.33 | 73.17 | 4 | 0.41 |
| planner | 6 | 6 | 6 | 0 | 3 | 6 | 43.67 | 168.33 | 4 | 0.31 |
| explicit | 6 | 0 | 6 | 0 | 4 | 6 | 28.33 | 114.67 | 4 | 0.32 |
| active | 6 | 0 | 6 | 0 | 4 | 6 | 28.33 | 114.67 | 5 | 0.31 |
| reverse | 6 | 12 | 6 | 0 | 1 | 6 | 136.5 | 403 | 4 | 0.34 |
| semantic | 6 | 0 | 6 | 0 | 4 | 6 | 28.33 | 114.67 | 4 | 0.33 |

The code encoder delivered two complete repairs, both on named requests. Its four other attempts regressed. The planner and active workflow both regressed on all six. The active condition often generated a rate of 1 despite the supplied decision. Reducing distractors and reversing lexical line order did not produce more correct repairs than lexical retrieval here. No ranking or model default was changed.

## Scope, feedback and interpretation

- Focus supplied all three named requests and withheld the three paraphrases. The planner inferred a title for named requests and allowed broader review on paraphrases. Explicit supplied the exact topic. Active recovered that topic from a producer's structured handoff. The handoff was also in the shared memory corpus. The model received packet text alone, without JSON warning fields. This does not measure a human review workflow or an agent following warnings.
- MiniLM ranked the correct title first in 6/6 queries per set among only three choices. The semantic condition in the follow-up applied the top match as a scope. All six repairs failed. Product suggestions require a caller to choose the scope.
- After each case, the runner injected one synthetic success label and compared the utility preview with fixed insertion order. The preview ranked the target first in 4/6 cases per set versus 2/6 in insertion order. This checks the update mechanism using deliberately supplied labels. It offers no independent evidence of generalization or real user benefit.
- Maximum sampled process RSS was about 2.56 GB and peak allocated CUDA memory about 1.13 GB across both runs. These are process observations. The study has no statistical power to rank coding agents or establish general improvements.

## Reproduction with existing assets

Use a prepared offline environment, an isolated SPLICAIRN_HOME and SPLICAIRN_MODELS pointing at verified local mini, tiny, code and qwen directories. Set the offline flags from the [operator guide](../docs/active.md). Point PYTHONPATH at src. Use separate fresh output directories outside the repository. The runner skips completed case files. Never mix modes in one directory.

```sh
python bench/active_edits.py /work/results/free
python bench/active_edits.py /work/results/grammar --grammar
```

No packages or model files are fetched by the runner. Device, library and runtime differences can change outputs. The earlier [Phase 3 studies](phase3.md) used other tasks and action spaces. Their numbers remain separate.
