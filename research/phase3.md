# When does more context help?

Splicairn 0.3 retains the previous neural default. The clearest gain was latency for a narrow lexical lookup. The issue ranker won by one query. Even when a packet carried the right policy, a small editor often chose the wrong patch.

[Protocol](../bench/PHASE3.md) · [Raw observations](../bench/evidence/v3/) · [Computed results](../bench/evidence/v3/summary.json) · [Diagnostics](../bench/evidence/v3/diagnostics.json) · [Earlier experiments](research.md)

## Earlier issues with a shared file

We used the training partition of [SWE-bench](https://huggingface.co/datasets/princeton-nlp/SWE-bench/tree/e48e2bd1e9fecd5bbd641e9414ac59da9f2e69f6) for a separate retrieval study. The [original benchmark](https://arxiv.org/abs/2310.06770) evaluates resolving software issues. This study asks whether a similar report might point a developer to a relevant Python path. No official SWE-bench test scores are reported. The source reports and patches remain with the upstream dataset and their respective authors. Review upstream licensing before reuse. Only IDs and measurements are included here.

[Construction](../bench/issues.py) uses the first 360 characters after whitespace normalization, at least six word tokens, and a 60-day gap between report creation dates. Take the latest 10–128 eligible reports in the same repository. A match shares a modified production Python path according to a patch-header heuristic. Test files are filtered heuristically. Only labels and pool eligibility use patch information. Fix dates can be later than query dates. Paths can be generic or renamed. An unmatched pool can contain useful answers.

| Partition | Query dates | Repositories | Queries |
|---|---|---:|---:|
| Fit | 2000 through 2018 | 7 | 5,149 |
| Development | Jan 2019 through May 2020 | 4 | 1,280 |
| Calibration | Jun 2020 through Oct 2021 | 4 | 431 |
| Final | Nov 2021 through Dec 2024 | 5 | 1,351 |

Each project appears in only one partition. Its history may precede the query window. We dropped repeated normalized prefixes and queries with token Jaccard similarity ≥0.8 to a candidate. A post hoc MiniLM cosine audit compared every later query with all earlier partitions. The maximum across partitions was 0.767. Paraphrases, shared libraries and pretraining exposure remain possible. [Feature extraction](../bench/issue_features.py) checks a frozen manifest digest before encoding.

Of the final reports, 942 have a labeled match. The other 409 enter only the existence evaluation. The retrieval metric counts any match at five. Reciprocal rank is zero after rank ten.

| Policy | Hits | Recall@5 | MRR@10 |
|---|---:|---:|---:|
| Okapi BM25 | 348 | 36.9% | .251 |
| MiniLM | 482 | 51.2% | .359 |
| Reciprocal ranks, offset 20 | 456 | 48.4% | .339 |
| 40% normalized lexical + 60% dense | 431 | 45.8% | .327 |
| Route to lexical above half query overlap | 443 | 47.0% | .330 |
| Hard-negative pairwise ensemble | 421 | 44.7% | .323 |
| Multi-positive listwise ensemble | 483 | 51.3% | .359 |

The [rankers](../bench/issue_train.py) learn from eight score, overlap, position, length and interaction features. A 24-unit hidden layer is trained with AdamW, seeds 7, 41 and 4060, up to 25 epochs, patience four on development MRR@10. Pairwise training compares each positive with the highest-scoring negative. Listwise training distributes mass across positives. We average scores across seeds. Individual listwise results ranged from 454 to 503 hits. Selecting a seed on the final data would inflate results. [Validation curves](../bench/evidence/v3/curves.json) include selected epochs.

MiniLM improved over BM25 by 14.2 percentage points. A paired 95% percentile interval spans +9.4 to +16.0 points. Listwise versus MiniLM was +0.11 points with interval −1.11 to +1.59. We resampled five projects with replacement 10,000 times, seed 4060, aggregating paired counts. With so few clusters, interpret intervals cautiously. The two-point adoption gate was missed.

## Can the system tell when evidence is missing?

A separate classifier estimated whether any candidate shared a path. Platt scaling on calibration projects reduced Brier from .2204 to .2155 and ten-bin ECE from .1201 to .1157. At 0.5 the calibrated classifier reached .706 precision, .993 recall and .825 F1. AUROC was .612 and average precision .771. Even among the highest-scoring 136 pools, 19.9% lacked a matching path. The 90% precision gate failed. This model stays outside the product.

The optional strict packet check instead tests for unsupported terms. On [40 templated controls](../bench/evidence/v3/controls.json) it withheld all 20 missing details and half of the 20 supported answers. Every pinned rule survived. Review withheld queries manually. The same controls found 24 of 24 expected explicit Python call edges with zero extra edges under alias, shadow and missing-target fixtures. Real dependency graphs can be substantially harder.

## Can the next session apply a changed requirement?

The [constrained editor](../bench/editor.py) uses local Qwen2.5 0.5B Instruct on CUDA to choose among five trusted edits. Each of 20 policy families has five variants. All five arms use the same prompt template, a 160-token context limit, a smoke check and at most one retry. Verification runs the selected predefined code against held-out inputs. Generated model text never becomes executable code. The 500 trials measure small policy changes with a restricted action space. They cannot establish performance on open-ended repository work.

| Condition | Solved / 100 | Checks passed / 2,040 | Tasks with regressions | Tool operations | Mean seconds |
|---|---:|---:|---:|---:|---:|
| No context | 30 | 1,217 | 26 | 300 | .149 |
| Lexical | 30 | 1,217 | 26 | 400 | .161 |
| Dense | 29 | 1,203 | 27 | 400 | .187 |
| Code | 30 | 1,217 | 26 | 400 | .216 |
| Adaptive | 29 | 1,203 | 27 | 402 | .179 |

A regression breaks a previously passing input. All four retrieval arms delivered the policy on 100 tasks each. Adaptive averaged 125.8 evidence tokens and 382.5 input tokens across attempts versus 205.8 input tokens without memory. The paired family bootstrap difference in completion was −1 point, interval −3 to 0. An evidence hit alone is insufficient to demonstrate a coding benefit. [Individual actions and resource measurements](../bench/evidence/v3/editor.jsonl) are available.

## Follow-up with a parameter tool

The [follow-up protocol](../bench/PARAMETER.md) reused the same 20 templates with new customer assignments. The model could choose the parameter directly via a unique leading digit. The tool applied a predefined change and executed the checks once. Prompt wording, mapping and retry rules changed, so comparisons are valid within this experiment. The 100 tasks are related to the earlier ones.

| Evidence | Solved / 100 | Checks passed / 2,040 | Regressions | Mean evidence tokens |
|---|---:|---:|---:|---:|
| None | 18 | 1,005 | 38 | 0 |
| Lexical | 64 | 1,703 | 17 | 124.0 |
| Dense | 44 | 1,453 | 21 | 111.4 |
| Code | 56 | 1,559 | 20 | 114.6 |
| Adaptive | 30 | 1,227 | 28 | 124.0 |
| Lexical with known topic, exploratory | 80 | 1,859 | 12 | 25.3 |

The [five-arm study](../bench/evidence/v3/parameter.json) found a 46-point gain for lexical versus none (paired family interval +31 to +60). Adaptive lost 34 points versus lexical (−45 to −23). All four delivered the relevant policy every time. More complex retrieval missed its gate.

After observing these results we tested a [sixth condition](../bench/evidence/v3/scoped.json). Supplying the exact topic key narrowed optional evidence while retaining the mandatory instruction in all 100 cases. This yielded 16 more successes than unscoped lexical (descriptive interval +3 to +29). Access to the correct key is an advantage. It may be unavailable for open-ended tasks. The sample is small and the new condition was chosen after looking at errors. Use [topic filtering](../docs/guide.md#review-and-transfer) when the caller already knows the relevant decision. Validate on independent work before drawing wider conclusions.

## Historical failure analysis

* On the [previous 528 masked symbols](research.md), standalone Jina found 499 targets. Rounding its document vectors to signed bytes with identical inputs lost one. The integrated code profile lost ten standalone hits and gained two, then omitted two target identifiers during packing. The integrated path also changes representation and ranking. This comparison cannot assign all losses to fusion, quantization or the cross-encoder.
* On the [42-question replay](../bench/evidence/v3/replay.json), the previous default delivered 35 answer spans. The [new CUDA run](../bench/evidence/v3/gpu3.json) preserved 35 top-five hits, 35 spans, every required instruction and zero observed stale hits. Removing graph evidence or using adaptive mode lost two hits and one span. Removing reranking left both counts unchanged. No general benefit follows from these few cases.
* Full packets averaged 184 tokens versus 702.3 for uncapped top five. Compact packets averaged 89.8, a reduction of 87.2%, with only 33 spans. Compact mode missed the preservation gate. Warm full p95 was 72.1 ms on GPU and [120.8 ms on CPU](../bench/evidence/v3/cpu3.json). Both missed the 50/100 ms goals. The earlier GPU replay measured 69.2 ms.

## Selective lexical performance

Windows, Python 3.12.10, local SQLite, neural models disabled, 250 files and synthetic event markers. The historical [scale run](research.md) measured 354 ms search p95 and 8.88 s for twelve concurrent packets. Replaying 0.2 in this session produced [211.8 ms and 6.08 s](../bench/evidence/v3/baseline-scale.json). The [first scoped build](../bench/evidence/v3/scale1.json) measured 5.37 ms and 35.3 ms on that same 2,500-event workload. These are separate runs with background load variation.

For packet generation the [old profile](../bench/evidence/v3/base-large.json) showed 500 safe-path calls per lookup. Candidate scoping avoids unrelated anchors and retains conflict checks. A partial index reduces additional filtering. Working builds still identified themselves as 0.2.0 during profiling. Compare the filenames, workload and source changes in commit eb4c9f4.

| Events | [First scoped p95](../bench/evidence/v3/large1.json) | [With index p50 / p95 / p99](../bench/evidence/v3/large2.json) | 12 concurrent packets |
|---:|---:|---:|---:|
| 2,500 | 7.8 ms | 8.1 / 10.1 / 10.9 ms | 78 ms |
| 10,000 | 17.3 ms | 12.2 / 15.2 / 15.7 ms | 83 ms |
| 100,000 | 69.6 ms | 49.8 / 53.1 / 53.6 ms | 233 ms |

The first lookup after 100,000 events took 51.3 ms. OS caches were warm from ingestion. The store used 40.4 MB and process RSS was 44.9 MB. Twelve concurrent requests yielded 51.5 packets/s. Percentiles use 25 lookups per size. The small workload slowed in the second iteration. Common terms, heavily anchored stores and exhaustive neural scans can cost much more. Lexical scoping can miss graph-only neighbors and identifier fragments.

## Reproduction

From a checkout with Python 3.12 and the research extra, verify the published observations offline with `python bench/verify.py` and view the tables using `python bench/phase3_report.py`. Use the [model guide](../docs/models.md) for pinned weights. The Windows CUDA research environment used an existing PyTorch 2.8.0+cu128 and Transformers 4.57.6 on an RTX 4060 Laptop GPU. The CPU package checks used PyTorch 2.15.0+cpu and Transformers 5.27.1. The CUDA study used source imports in a separate research environment outside the package version constraints. Keep the supported runtime for installation.

For a new evaluation use fresh private output paths. Skip downloads when verified caches already exist. Keep Qwen, MiniLM and TinyBERT in the model directory and enable the ONNX code profile dependencies. Use the [historical data](evaluation.md) and [symbol study](research.md) for the last two commands.

```sh
splicairn models mini tiny code qwen
python bench/issues.py ../issues
python bench/issue_features.py ../issues
python bench/issue_train.py ../issues
python bench/editor.py ../editor
python bench/parameter.py ../parameters
python bench/parameter.py ../parameters --scoped
python bench/parameter_report.py ../parameters
python bench/parameter_report.py ../parameters --scoped
python bench/controls.py
python bench/large.py ../series.json 2500 10000 100000
python bench/regression.py ../data ../gpu3 cuda
python bench/diagnostics.py ../issues ../study
```

The report module reads bundled observations by default. To summarize an independent run set `phase3_report.ROOT` to a fresh directory containing the three `issues-*.jsonl` files and `editor.jsonl` before calling `report()`. Never reuse model or feature caches across different input revisions. Timings and floating-point results vary.

## Related work and interpretation

[Adaptive-RAG](https://arxiv.org/abs/2403.14403) studies selecting strategies by question complexity. [Self-RAG](https://arxiv.org/abs/2310.11511) studies learned retrieval and critique. Our opt-in router uses deterministic signals. [Calibration research](https://arxiv.org/abs/1706.04599) motivates separate reliability measurements. [Zep](https://arxiv.org/abs/2501.13956) explores temporal graphs. Here the engineering question is whether a corrected decision reaches the next session with its evidence and constraints intact. See the [client and system comparison](../docs/clients.md). No equivalent external product trials or claim of algorithmic novelty follow from this study.
