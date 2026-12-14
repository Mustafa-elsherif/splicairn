# What reached the next session?

Historical v0.1.0 report. Use the [v0.1.0 tag](https://github.com/Mustafa-elsherif/splicairn/tree/v0.1.0) for its engine and the [current study](research.md) for the subsequent replay.

[Preregistration](../bench/PREREGISTRATION.md) · [Model comparison](../bench/evidence/selection.jsonl) · [Development](../bench/evidence/development.json) · [CPU observations](../bench/evidence/test.jsonl) · [CUDA observations](../bench/evidence/gpu.jsonl) · [Reader outputs](../bench/evidence/reader.json)

## Primary study

The 2026-12-14 preregistration followed development on itsdangerous and p-limit. Click was reserved for relevance head validation. Held-out projects were google/uuid (Go), p-queue (TypeScript) and Flask (Python). The [manifest](../bench/sources.json) specifies commits, licenses and paths for all 18 files. The [checksums](../bench/checksums.json) protect their bytes. Fetch the source slices from their respective authors. No upstream code or model weights are bundled as benchmark data.

[Histories and labels](../bench/cases.py) are fictional. Each project has six symbol questions and eight memory questions. Each memory history includes a repeated rule, two corrected decisions queried twice each, an incident, a task, 30 build events, a handoff and a pair of incompatible facts. A temporary code file is deleted, the index refreshed and a new session opened. One labeled record per question limits precision at five to .20. Symbol labels use the first chunk of the specified definition. Templates and answer phrases recur across projects. No guarantee against pretraining exposure.

### Frozen thresholds

| Endpoint | Required | Observed on release CPU |
|---|---|---|
| Recall@5 | ≥ .70, ≥ .10 above lexical | 35/42 (.833), +.452 |
| Target in cited excerpt | ≥ .65 | 34/42 (.810) |
| Mean reduction from top five | ≥ 25% | 67.6% |
| Mandatory rules | 100% retained | 42/42 |
| Invalid evidence | Zero packets | 0/42 |
| Conflicting facts | Both flagged in each project | 6/6 |
| Warm p95 | < 2,500 ms | 613 ms |

The numerical gates passed. The 95% percentile bootstrap interval for full Recall@5 was .714–.929 (2,000 query resamples, seed 4060). Similar questions within three projects reduce effective independence. Treat interval estimates and component differences as descriptive. No population-level significance claim.

### Baselines and ablations

R and P use rank five, MRR uses ten, nDCG uses five. Span means the correct excerpt contains the target string ignoring case. Rule measures verbatim retention. Invalid counts packets with at least one non-current record. D1 measures decision accuracy at rank one across 12 questions. Time includes retrieval and assembly after index warmup. The token column counts MiniLM WordPieces in the packet text.

| Method | R | P | MRR | nDCG | Span | Rule | Invalid | D1 | Tokens | p95 ms |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| none | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 | 0.0 | 0.2 |
| history | 0.071 | 0.014 | 0.024 | 0.036 | 1.000 | 1.000 | 1.000 | 0.000 | 12767.3 | 61.1 |
| truncate | 0.071 | 0.014 | 0.024 | 0.036 | 0.071 | 0.000 | 1.000 | 0.000 | 255.0 | 14.3 |
| lead | 0.071 | 0.014 | 0.024 | 0.036 | 0.000 | 0.000 | 1.000 | 0.000 | 255.0 | 18.6 |
| top5 | 0.762 | 0.152 | 0.621 | 0.657 | 0.762 | 0.143 | 0.000 | 0.583 | 702.3 | 33.5 |
| lexical | 0.381 | 0.076 | 0.346 | 0.348 | 0.429 | 1.000 | 0.000 | 0.583 | 207.6 | 453.7 |
| dense | 0.786 | 0.157 | 0.651 | 0.676 | 0.786 | 1.000 | 0.000 | 0.583 | 195.8 | 493.0 |
| hybrid | 0.762 | 0.152 | 0.638 | 0.657 | 0.810 | 1.000 | 0.000 | 0.583 | 224.0 | 483.8 |
| no_graph | 0.786 | 0.157 | 0.649 | 0.671 | 0.786 | 1.000 | 0.000 | 0.583 | 224.0 | 587.5 |
| no_time | 0.833 | 0.167 | 0.662 | 0.696 | 0.810 | 1.000 | 0.000 | 0.583 | 227.3 | 594.1 |
| no_rerank | 0.810 | 0.162 | 0.660 | 0.687 | 0.810 | 1.000 | 0.000 | 0.583 | 227.2 | 490.1 |
| no_compression | 0.833 | 0.167 | 0.662 | 0.696 | 0.738 | 1.000 | 0.000 | 0.583 | 239.1 | 179.6 |
| no_consolidation | 0.833 | 0.167 | 0.615 | 0.661 | 0.810 | 1.000 | 0.381 | 0.250 | 223.9 | 579.5 |
| full | 0.833 | 0.167 | 0.662 | 0.696 | 0.810 | 1.000 | 0.000 | 0.583 | 227.3 | 613.1 |

Raw history contains all answers and obsolete versions. Its ranking is newest first. Truncate cuts that stream to budget. Lead takes the first sentence or line of each record. Top five uses unbounded hybrid passages. Lexical, dense and hybrid use the same packet builder as full. Lexical scoring uses FTS alone, with the encoder tokenizer for fair budget accounting. The lexical-only runtime without models uses bytes. Full reranks up to 16 candidates and builds from the top 20. Disabling consolidation admits superseded rows while still blocking explicit conflicts. Disabling compression keeps whole records subject to budget.

The graph added two top-five hits over its ablation. Reranking added one but left span delivery unchanged. Age and confidence had no measurable effect on aggregate quality here. Disabling consolidation admitted obsolete evidence on 16 questions. Compression raised span delivery from 31 to 34. The keyword plus dense hybrid trailed dense alone on recall. These results do not establish consistent gains on other repositories.

### Resources and secondary experiments

[CPU](../bench/evidence/test.json) ran on Windows, Python 3.12.10, PyTorch 2.15.0+cpu, Transformers 5.27.1, four Torch threads. Process RSS at completion was 493 MiB. Mean full latency was 399 ms, equivalent to 2.50 sequential queries/s. The [independent CUDA run](../bench/evidence/gpu.json) used the existing RTX 4060 Laptop GPU, Torch 2.8.0+cu128 and Transformers 4.57.6. It matched full retrieval and span rates, averaging 309 ms (3.24 queries/s), p95 500 ms, peak Torch allocation 252 MiB and ending RSS 1,041 MiB. Different library versions confound hardware comparisons. Startup, downloads and indexing are excluded. RSS is a sample and Torch allocation excludes driver overhead.

The [adaptation experiment](../bench/evidence/adaptation.json) freezes TinyBERT features and updates its linear classifier for 12 full-batch pairwise logistic steps at 0.08. Each gold is compared with up to five hybrid hard negatives. Validation MRR selected epoch six on 14 Click queries after training on 28 development queries. Candidate-set test MRR was .645 before and after, top-one .476 for both. This auxiliary ranking task always supplies the gold. The shipped model remains pretrained.

Qwen2.5-0.5B-Instruct ran greedy FP16 decoding for at most 42 new tokens, no tools. Of 24 non-code questions it generated the expected substring 14 times with full context, 12 with lexical, zero with truncated history and zero without memory. The reader reached 1,202 MiB peak Torch allocation. A substring may appear in a wrong answer and valid paraphrases may fail. Inspect the [96 generations](../bench/evidence/reader.json). No code execution or patch success is measured.

## Reproduction

Run from the repository root in an isolated Python 3.12 environment. On Windows the [version snapshot](../bench/windows-qa.txt) records the audited release packages. Use a clean output directory per run. Existing per-project files are resumed without recomputation, so do not reuse a directory after changing inputs. Benchmark fixtures use the configured private storage location. Set SPLICAIRN_HOME to a dedicated external directory for studies.

```sh
python -m pip install ".[test]"
python bench/verify.py
python bench/download.py ../data
splicairn models
python bench/evaluate.py ../data ../cpu-results --split test --device cpu
```

`bench/verify.py` recomputes metrics from the saved rows and checks reader strings without loading weights. For the optional experiments, use a CUDA installation and sufficient memory. Model downloads are separate. The original CUDA research environment predates the supported package minimum. To reproduce its versions, use the source via PYTHONPATH=src with the historical Torch and Transformers versions above and compatible tokenizers 0.22.2 and huggingface-hub 0.36.2 in an isolated offline research context. Use the supported release stack for deployment. Changes in model libraries may affect timing and scores.

```sh
splicairn models mini tiny bge rank qwen
python bench/select_models.py ../data cpu
python bench/evaluate.py ../data ../gpu-results --split test --device cuda
python bench/adapt.py ../data ../checkpoints
python bench/reader.py ../data ../reader test
```

The archived development tournament used earlier fusion weights. Running selection today uses the final ranker. Use the archived ranks for the original choice. No test scores were used to retune ranking. For browser verification install Playwright and Chrome, create an output directory and run `python bench/browser_test.py ../capture`. This regenerates the synthetic demo, screenshots and a WebM recording.
