# Phase 2 protocol · 2026-12-14

Prior release results are public and therefore regression checks only. Independent CPU replay used the full frozen protocol. GPU replay limited to top5, lexical, dense, hybrid and full. Use the same RTX 4060 Laptop environment to compare warm latency. A reduced method list changes the bootstrap RNG stream.

## New study

Freeze corpus.json and labels.json before optimization. Generate 1,093 comment-to-symbol tasks across 12 public repository slices. Split by repository and snapshot date. Training uses 238 queries from requests, Werkzeug and Go. Development uses 135 from Jinja and NetworkX. Calibration uses 192 from pytest and Cobra. Test once on 528 queries from Django, Tornado, Gin, Lodash and Matplotlib. Each lookup searches only its own project with one document per labeled symbol. Up to 110 examples per repository. Exclude duplicate symbols, identical bodies and high Jaccard query overlap. No future snapshots or project pairs across splits. Common concepts, pretraining and undocumented semantic overlap remain possible.

Query = first summary with the function name masked. Target = extracted implementation with summary removed. No public redistribution of source slices or docstrings. Hashes and line positions reconstruct labels locally. Small controlled pools isolate ranking. They do not measure whole-project recall or developer-authored questions. This is an English evaluation even for multilingual encoders.

Primary endpoint is micro Recall@5. Report MRR@10 and paired project-resampled uncertainty. Compare v0.1 and new full on identical masked records. Goal +.03 absolute. Include external rank-bm25, neural alternatives, fusion and graph ablations. For learned adapters and fusion use seeds 7, 41, 4060 and stop on development MRR stagnation. Only consider adoption if the mean gain over the untrained control reaches .03 Recall@5 on both development and final without material MRR loss. Calibrate top-one reliability only on calibration. Untested model combinations stay experimental.

Legacy targets are ≥35/42 Recall@5 and ≥34/42 cited spans, all pins, zero invalid packets, mean <227 encoder tokens, GPU warm p95 <300 ms. No tuning to either final test set. Report misses. Separately exercise long histories, ambiguity, invalid input and actual handoffs. No overall percentage grade.
