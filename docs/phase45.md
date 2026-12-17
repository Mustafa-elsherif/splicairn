# Evidence delivery and parameter selection

**The adoption gate failed.** Splitting a typed problem into two prompts tied the strongest prior retrieval method on six new controls. The experiment does not establish an improvement in autonomous editing. [Raw trial rows](../bench/evidence/v45/actions.jsonl) · [Harness](../bench/action_contracts.py)

## What went wrong previously

The [earlier trials](active-evaluation.md) remain frozen. All 54 free responses with retrieval failed the pair parser. The six accepted no-memory edits broke existing behavior. Constraining output made all 66 proposals parseable. The planner and handoff still failed all six repairs each, despite delivering the decision. Each chose 1 for the first parameter every time. The second parameter was correct three times with planning and four with handoff. Both arms broke previously passing checks in all six cases. Code retrieval solved two.

This separates an output-format failure from a parameter-selection failure. A narrow output grammar, correlated tasks, distracting claims, the model's capacity and the framing of the tool may all have mattered. Those trials cannot identify a single cause.

## Fresh controls

Six new instructions name an offset and stride. Two additional controls omit or conflict on the decision. A trusted tool writes a Python slice using two range-checked integers. For each supported case it executes the function on six input lengths and compares against an independent reference. All six checks must pass. A regression breaks any initially passing check. This small baseline leaves few opportunities to detect regressions.

The same cached Qwen2.5-0.5B-Instruct chose two greedy digits under the same bounds on the RTX 4060 Laptop GPU. The code profile used CPU ONNX. Joint decoding forces a comma between the two choices. Split prompts ask for one field at a time. Arm order is shuffled per case. Oracle supplies only the expected claim and rule on supported cases. Reverse flips the order of planner lines. Schema and split use deterministic field extraction from the delivered decision, which materially simplifies the task.

A separate [reference consumer](../src/splicairn/mapping.py) requires one current whole decision, field order, integer syntax and bounds. It solved 6/6 in each evidence arm and 0/6 without memory. The verifier accepts exactly matching model values. Missing, conflicting or mismatched values cause abstention. The harness executes raw proposals on disposable fixtures to score them independently of the veto. No values are repaired by the verifier.

| Arm | Evidence /6 | Raw solved /6 | Checks /36 | Regressions /6 | Supported veto /6 | Negative veto /2 | Bytes | Tokens | Seconds |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| None | 0 | 0 | 13 | 0 | 6 | 2 | 0 | 0 | 0.229 |
| Code | 6 | 6 | 36 | 0 | 0 | 2 | 389.75 | 122.88 | 0.477 |
| Planner | 6 | 3 | 24 | 0 | 3 | 2 | 186.50 | 51.25 | 0.231 |
| Reverse | 6 | 3 | 24 | 0 | 3 | 2 | 186.50 | 51.25 | 0.228 |
| Schema | 6 | 2 | 20 | 0 | 4 | 2 | 82.50 | 29 | 0.230 |
| Oracle | 6 | 3 | 24 | 0 | 3 | 2 | 51.63 | 11.75 | 0.217 |
| Split | 6 | 6 | 36 | 0 | 0 | 2 | 82.50 | 29 | 0.385 |

Means include eight trials per arm. Bytes and retrieval tokens describe evidence only. Timing includes selection, inference and tool execution with shared caches. The mandatory rule survived all 48 nonempty conditions. All accepted supported edits passed. Abstention here belongs to the validator. The model itself always chooses digits.

The oracle's three misses show that perfect delivery alone was insufficient. Reordering had no aggregate benefit. Shortening evidence alone did not consistently help. The split result is compatible with a task decomposition effect in this specific grammar. It required more time than joint schema decoding. Different tasks and tools preclude a direct gain estimate over the earlier rate-and-fee trials. The gate required strictly more solves than code retrieval, no additional regressions and both negative controls withheld.

## Feedback controls

The earlier preview only reported scores. An explicit learning request can now break ties before recency in the planner. It reads up to 500 active, unexpired local owner or workspace reports outside the current session. Query overlap must cover at least half the query terms and at least two terms when available. Each evidence item needs three distinct contributing sessions. The latest qualifying vote per session counts once. Successful use adds one and incorrect or unnecessary use subtracts one. Dividing the sum by the vote count plus two shrinks sparse signals. Mandatory instructions and scope checks keep their priority.

[Eight synthetic controls](../bench/feedback_cases.py) use prior reports and distinct subsequent consumer sessions. [Results](../bench/evidence/v45/feedback.json) measure the first choice among two relevant records.

| Ordering | Aligned /6 | Misleading /2 |
|---|---:|---:|
| Insertion | 3 | 1 |
| Lexical | 3 | 1 |
| Lexical with feedback | 6 | 0 |
| Explicit topic planner | 3 | 1 |
| Planner with feedback | 6 | 0 |

The reports encode a preference, including deliberately wrong preferences. There are no independent human utility labels. The interface suppresses feedback on reordered packets. Session names are forgeable and the API cannot prevent every feedback loop. Delete mistaken reports in Memory. Learning stays experimental and off by default.
