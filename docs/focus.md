# A single decision for a named topic

This option is available in the development checkout after v0.3.0. The released v0.3.0 wheel supports explicit `--scope`. For the new mode, use the current source with existing compatible dependencies. In the Dispatch sample try both queries.

```sh
splicairn --root Dispatch --lexical context "retry policy" --mode focus
splicairn --root Dispatch --lexical context "retry policy price" --mode focus
```

The first returns the current decision and privacy rule. The second retains only the rule because the decision gives no price. Use `engine.context("retry policy", mode="focus")` in Python or `project_context` with `focus: true` in MCP. An optional `scope` narrows the candidate subtree. Global instructions still apply. Use the default search for unknown names, code navigation, broad tasks and paraphrases.

## What the packet means

The query must name all significant words of a single current fact, decision or requirement. Their order may differ. A mention in an event cannot nominate a topic. One complete record must cover the remaining terms. The engine refuses to guess among multiple matching records. It checks active versions, expiration, file anchors, conflicts and mandatory instructions in the same SQLite read transaction.

Instructions come first. The full cited claim follows only when it fits. If the required instructions alone exceed the budget, increase it. Check `abstained`, `support.reason`, `support.missing` and `omissions` before using a packet. A stored `source_confidence` is supplied by the writer. It has no calibration as an answer probability. Multiple matches, a historical request, more than 40 significant terms or over 2,048 matching title rows before scoping can trigger review. Search the timeline for older decisions.

Focus skips embedding and reranking. Automatic model selection can count with the verified local MiniLM tokenizer alone. Explicit lexical operation uses UTF-8 bytes. Compact mode and adaptive routing are separate strategies and cannot be combined with focus. Strict checking can further reduce coverage. Lexical support cannot establish truth, detect every negation or guarantee that a topic name describes the record accurately. Inspect the exact text before acting.

## Offline checks

[The synthetic control generator](../bench/focus_controls.py) creates eight fictional groups, six fields, a required rule, superseded decisions and distracting reminders. Run each method once in a separate private state directory. No network or model files are required.

```sh
python bench/focus_controls.py lexical
python bench/focus_controls.py strict
python bench/focus_controls.py focus
```

Each JSON line covers one query. Count delivery when the labeled value appears in the labeled record. Count a withheld request when no non-rule excerpt is returned. Mean size includes the rule and source labels on the 96 answerable requests, with a limit of 512 bytes.

| Method | Values delivered / 96 | Only the target plus rule / 96 | Withheld / 102 unsupported requests | Mean bytes |
|---|---:|---:|---:|---:|
| Lexical | 96 | 0 | 0 | 373.2 |
| Strict lexical | 48 | 0 | 102 | 215.1 |
| Focus | 96 | 96 | 102 | 120.0 |

The 102 requests comprise missing fields, earlier versions and ambiguous field names. The required instruction survived every query. The 67.8% size reduction versus lexical applies to these named lookups only. These templated controls were frozen before implementation and are separate from the historical final tests. They deliberately favor a unique topic. On eight development questions about decisions in the signing and concurrency fixtures, lexical delivery was 5/8 and focus was 4/8. Focus missed all four paraphrases. No conclusion about general coding performance follows. See the [earlier study](phase3.md) for independent context.
