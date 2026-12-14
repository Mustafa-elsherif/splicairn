# Frozen evaluation plan · 2026-12-14

After development and before scoring test queries. Unit = one question with one manually selected relevant record. Code slices were parsed to check that labels exist. No test rankings used for selection. Only project-level isolation is claimed. Some question and history templates recur.

Development on itsdangerous and p-limit (28 questions) yielded lexical Recall@5 of .464, dense .821 and full .857. Full delivered the labeled answer span on .857, averaging 231 WordPieces vs 645 for unbounded hybrid top five. See evidence/development.jsonl. The initial model tournament in evidence/selection.jsonl used the earlier fusion constants. MiniLM dense MRR .734 beat BGE .684. With MiniLM the six-layer reranker scored .646 MRR vs TinyBERT .551, but needed about 1.5 seconds vs .15 median CPU latency. Prefer MiniLM embeddings and TinyBERT with reduced reranking weight, sharper reciprocal ranks and a cosine term. Preserve all results. Neither the adaptation nor the reader replaces the default.

## Primary acceptance gates

Run the frozen engine once on google/uuid, p-queue and Flask (42 questions) with 256 encoder-token budget. Use the release CPU stack for primary results. On the full pipeline require

* Recall@5 ≥ .70 and at least .10 absolute above FTS alone.
* Answer span in the correct cited excerpt ≥ .65, measured independently of any generative model.
* Mean token count at least 25% lower than uncapped hybrid top five.
* 100% mandatory rule retention, zero stale or conflicting packets and both seeded conflicting records flagged in every project.
* Warm local p95 under 2500 ms on this laptop. All release tests including real inference must pass. No known unaddressed dependency advisories in the tested runtime.

Report failures. Do not change gates after opening test scores. Descriptive secondary endpoints include MRR@10, nDCG@5, precision, top-one decisions, graph, time, consolidation, compression, reranker ablations, independent GPU execution and Qwen answer substring accuracy. These are exploratory and need not beat each baseline. GPU linear relevance head uses development hard negatives and selects a nonzero epoch by validation MRR on Click. Never tune on held-out scores. No claims of coding task completion or ecosystem superiority.
