# Phase 3 frozen protocol

14 December 2026. Historical regressions alone cannot select a new default. Keep full mode unless a candidate gains 2 absolute points over the strongest simple baseline on fresh comparable tasks, with no critical correctness regression.

## Issue history

Use only SWE-bench's public training parquet at e48e2bd1e9fecd5bbd641e9414ac59da9f2e69f6. Construct a separate historical retrieval experiment. Candidate text is the first 360 characters of an earlier issue report. A positive shares at least one modified production Python path from the corresponding patch. Patch text is used only to derive labels. This weak signal measures related issue retrieval, not solutions, causal relevance, code search or actual patch availability. Dates are creation dates. Allow a 60-day gap and at most 128 candidates, at least 10. Filter short and repeated reports. Keep repository groups separate. Restrict query dates in order to train before 2019, development before June 2020, calibration before November 2021 and test thereafter. Each partition can use its own older same-project history. Keep final labels out of fitting and threshold selection.

Primary metric is any matching issue at five, conditional on one or more positives. Also report MRR@10 and probability of any match in the entire candidate pool (including no-positive queries). Compare Okapi BM25, dense MiniLM, reciprocal ranks, fixed blend, deterministic routing, pairwise and multi-positive listwise models. Three seeds, early stopping on development. Calibrate only on calibration projects. Use paired project bootstrap. Score all frozen policies once, report failures. Do not ship an issue-specific classifier for general memory.

## Executable editor

Freeze a separate controlled benchmark of 20 policy families with five variants. Use local Qwen2.5 0.5B Instruct to choose a constrained edit, run a smoke check and allow a second edit after feedback. Only trusted predefined expressions can enter executable source. No arbitrary model text execution. Match tool, prompt, budget and verification across no context, lexical, dense, code and Splicairn conditions. Report hidden test success, regressions and tool cost with family-level uncertainty. These original microtasks measure constrained editing under changing contracts. They are distinct from unconstrained issue resolution.

## Other endpoints

Explicit opt-in evidence checking must retain rules and report uncertainty. Do not enable learned rejection by default without >=90% precision and >=70% recall and better Brier on independent same-domain evidence. Try for 85% context reduction against the prior top five while retaining 35/42 cited spans. Target 100 ms lexical p95 at 2,500 events and 250 files and under three seconds for twelve concurrent reads. Measure all misses.
