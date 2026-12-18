# What makes it into a handoff?

[Study protocol](../bench/PHASE2.md) · [Source commits and licenses](../bench/corpus.json) · [Frozen labels](../bench/labels.json) · [Observations](../bench/evidence/v2/) · [Machine-readable tables](../bench/evidence/v2/summary.json)

## Finding a symbol

Each query is the summary of a documented symbol with its name masked. Each candidate contains the implementation without that summary. The target is the originating symbol. The experiment indexes standardized units directly, so it isolates retrieval and packet assembly from parser quality. Delivery requires the actual target identifier inside its own cited excerpt under a 256-token budget. It can succeed when a target ranks below fifth and can fail on a top-five hit.

| Engine | Top five | MRR@10 | Delivered | Mean tokens | Warm p95 |
|---|---:|---:|---:|---:|---:|
| v0.1.0 | 442/528 | .684 | 403 | 247.4 | 490 ms |
| v0.2.0 default | 442/528 | .676 | 437 | 201.7 | 80 ms |
| v0.2.0 code | 491/528 | .803 | 489 | 201.5 | 114 ms |

The default missed the +3 percentage point recall goal and dropped slightly in reciprocal rank. Code improved recall by 9.28 points relative to v0.1.0. A paired bootstrap samples five whole repositories with replacement 10,000 times using seed 4060, then computes micro recall differences. The percentile intervals are −0.55 to +0.55 points for default and +7.51 to +10.91 for code. Five clusters give limited precision. These intervals do not cover dataset design or model selection uncertainty. Code remains optional because it adds model size and CPU work and the study does not establish a benefit for general memory.

The [generator](../bench/corpus.py) reconstructs 1,093 labels from 51 pinned files. Repositories and snapshot dates separate 238 training, 135 development, 192 calibration and 528 test cases. The test projects are Django, Tornado, Gin, Lodash and Matplotlib. One project per search, at most 110 candidates. Identical bodies and near-duplicate queries are filtered. Pretraining exposure and related concepts can remain. These English summaries favor documented symbols. Issues, multilingual tasks, complete monorepos and independent human questions need separate evaluations.

## Controlled ranking comparisons

These scores use each entire candidate pool and the [study inputs](../bench/study.py). Rendering, retrieval thresholds and reranking differ from the product. In this setting the code encoder alone beats the shipped code pipeline.

| Scorer | Test Recall@5 | MRR@10 |
|---|---:|---:|
| rank-bm25 0.2.2 Okapi | .784 | .620 |
| BM25 k1=.8, b=.25 | .758 | .592 |
| MiniLM | .862 | .709 |
| MiniLM with 32 largest absolute coordinates | .688 | .511 |
| BGE small | .875 | .741 |
| Multilingual MiniLM | .697 | .525 |
| Quantized MiniLM | .858 | .704 |
| Quantized Jina code | .945 | .847 |
| Reciprocal rank fusion, MiniLM and Okapi | .864 | .690 |
| MiniLM and TinyBERT | .813 | .683 |
| Fixed three-encoder blend | .922 | .792 |
| Learned fusion, mean of three seeds | .942 | .843 |
| Contrastive residual adapter, mean | .850 | .687 |
| Distilled adapter, mean | .845 | .681 |

Coordinate sparsification is a diagnostic. A learned sparse lexical model such as SPLADE remains untested. The teacher scores only MiniLM's top 12 and assigns zero logits elsewhere. This can make unscored items look better than negative predictions. The GPU training loop uses hard negatives, seeds 7, 41 and 4060, and selects development MRR with five epochs of patience. [Training curves](../bench/evidence/v2/training.json) include selected epochs. Learned fusion gained 2.72 points over the blend on development and 1.96 points on test. Neither clears the 3-point gate. No learned checkpoints ship.

An exploratory ten-bin reliability map estimates top-one success from peak MiniLM cosine using only the calibration projects and one pseudo-count per outcome. Test expected calibration error decreased .103 to .097 while Brier score worsened .227 to .231. Scores remain uncalibrated in the product.

## Existing workload and reader

The [original 42 questions](evaluation.md) were already public. We independently replayed the tagged engine before changing it. The CPU run covers all 14 methods. The archived-engine GPU replay covers five. Limit comparisons to the same hardware and stack.

| Measure | v0.1.0 replay | v0.2.0 |
|---|---:|---:|
| Recall@5 | 35/42 | 35/42 |
| Exact answer span in cited excerpt | 34/42 | 35/42 |
| Mean encoder tokens | 227.3 | 184 |
| Reduction vs 702.3 uncapped top-five tokens | 67.6% | 73.8% |
| Mandatory constraints present | 42/42 | 42/42 |
| Stale evidence observed | 0/42 | 0/42 |
| CPU p95 | 488 ms | 163 ms |
| GPU p95 | 448 ms | 83 ms |
| Qwen phrase match | 14/24 archived | 16/24 |

The development allocation revision moved from 23 to 24 delivered spans out of 28 while reducing the mean from 235 to 192 tokens. On the legacy test, removing graph expansion gave 33 hits and 34 delivered spans. Disabling compression gave 31 spans. Removing age or reranking independently left the hit and delivery totals unchanged. Full-history inclusion also delivers all 42 strings at about 12,767 tokens. See [all CPU ablations](../bench/evidence/v2/release-cpu.json).

The [local reader](../bench/evidence/v2/reader.json) scored 11/24 with lexical retrieval, zero with truncated history or no context. Phrase containment can reward an incorrect answer that mentions the right string. On [eight changed constants](../bench/evidence/v2/continuity.json), direct retrieval suppressed the modified file. Resume recovered all eight assignments and the reader returned seven exact values. Two simple baselines run after reindexing also reached seven. Results reflect the refresh order. [Revision replay](../bench/replay.py) uses 20 real commit IDs per repository in synthetic ordered updates. All 12 fresh consumers selected the final checkout, retained a required rule and rejected delayed input. No patch execution or human productivity is measured.

## Questions the project cannot answer

An exploratory [Dispatch check](../bench/challenge.py) ran 21 prompts on three CPU configurations after the main study. [All 63 packets](../bench/evidence/v2/challenge.json) included the privacy rule and none included the obsolete immediate retry. On six unrelated questions, lexical, default and multilingual modes returned only the rule 6, 5 and 6 times. For six missing details with project-related vocabulary they did so just 1, 0 and 0 times. A nonempty packet does **not** establish answerability. Three ambiguous questions have no accuracy labels.

For six versions of a single retry question in English, Arabic, Spanish, French, German and Japanese, the 30 second phrase appeared 1, 1 and 6 times respectively. This checks one fact with translated prompts. The lexical run counted bytes and the neural runs counted MiniLM tokens. The respective budgets have different capacities. To reproduce with the research extra, verified mini, tiny and multi files, run `python bench/challenge.py`.

## Cost and scale

Windows, Python 3.12.10. CPU Torch 2.15.0+cpu and Transformers 5.27.1. RTX 4060 Laptop GPU research stack Torch 2.8.0+cu128 and Transformers 4.57.6, outside the distribution's dependency range. ONNX uses CPU even during GPU runs. Warm query timing includes retrieval and assembly, excluding initial indexing, downloads and model load. Legacy mean CPU/GPU times 127/67 ms imply about 7.9/15 sequential queries per second. End RSS 514/1,042 MiB. Peak Torch GPU allocation 252 MiB and 1,202 MiB for the reader. Driver allocations are separate. Cached feature reuse during training means fit-stage memory counters miss some encoding costs.

The [scale script](../bench/scale.py) grows one synthetic workspace. CPU lexical search p95 across 20 marker lookups at 100, 1,000 and 2,500 events with 10, 100 and 250 files was 15, 143 and 354 ms. At the largest size v0.1 measured 329 ms. Concurrent background work and one run per configuration limit interpretation. Twelve concurrent operations took 8.88 s combined vs 7.79 s before. Work remains linear in live rows and source checks. The denser graph cost 335 ms to traverse. Inspect [before](../bench/evidence/v2/scale1.json) and [after](../bench/evidence/v2/scale2.json) before deploying on larger projects.

## Reproduction

Run in the repository root. Offline verification uses the test extra and requires no weights. The report prints the study tables.

```sh
python bench/verify.py
python bench/report.py
python bench/replay.py
```

For a fresh study use Python 3.12 with the research extra and CUDA. Acquire weights only once. Keep study files outside the checkout. Treat numeric caches and training checkpoints as trusted local files. Use fresh output paths whenever inputs change. The generator verifies the frozen manifest before model scoring.

```sh
python -m pip install ".[research]"
splicairn models mini tiny bge code multi int8 qwen
python bench/corpus.py ../symbol-data
python bench/study.py ../symbol-data ../study fit
python bench/expanded.py ../symbol-data ../dev-code dev code
python bench/study.py ../symbol-data ../study final
python bench/expanded.py ../symbol-data ../final-mini test mini
python bench/expanded.py ../symbol-data ../final-code test code
python bench/scale.py ../scale.json
python bench/continuity.py ../continuity
```

For the old engine run the same expanded driver with the v0.1.0 source first on PYTHONPATH and profile mini. Keep each output directory separate. Legacy commands and datasets are in the [original report](evaluation.md). Raw ranks, observations, timings, package metadata and labels allow offline auditing. Exact timing and floating-point agreement across environments are not expected.
