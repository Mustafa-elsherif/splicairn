# After an edit, which value reaches the next session?

This small exploratory follow-up was run after the 0.1.0 release. It leaves the [preregistered results](evaluation.md) unchanged.

Each of eight synthetic workspaces has one Python constant, a privacy rule, ten short events and a handoff. The first session indexes the file. An edit changes the constant outside the engine. A new session asks for its current integer value. [Read the 48 recorded inputs and answers](../bench/evidence/continuity.json).

| Evidence passed to Qwen | New assignment present | Exact integer returned |
|---|---:|---:|
| No context | 0/8 | 0/8 |
| Direct context before refresh | 0/8 | 0/8 |
| Resume with refresh | 8/8 | 7/8 |
| Truncated history after refresh | 8/8 | 7/8 |
| First sentences after refresh | 8/8 | 7/8 |
| Five hybrid passages after refresh | 8/8 | 2/8 |

The direct request rejected stale code but could not recover the new value. The refresh step made that value available. A manual reindex can do the same. The two history baselines benefited from the newest record being the answer. Top five contained the right assignment each time even though the reader frequently picked a wrong value. Packet order and formatting differ, so the test does not isolate a causal effect of any single design choice.

Direct retrieval took a median 73 ms and resume 95 ms including indexing and verification, excluding generation. These single passes in fixed order are sensitive to caching. Tiny files with a single integer are a deliberately easy stress test for freshness. Results cannot establish real-world coding ability. For example, with `RETENTION_DAYS = 21` in the packet, the reader still returned 10.

## Repeat on a CUDA device

Use the [research environment](evaluation.md#reproduction), verified weights and a new output directory. The [script](../bench/continuity.py) resumes from completed fixtures. It decodes Qwen2.5-0.5B-Instruct greedily for up to ten tokens. The stripped output must equal the expected integer. Generated text is never executed.

```sh
splicairn models mini tiny qwen
python bench/continuity.py ../edit-study
```
