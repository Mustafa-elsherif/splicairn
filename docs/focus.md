# A single decision for a named topic

Focus returns one current decision for a fully named topic. In the Dispatch sample try both queries.

```sh
splicairn --root Dispatch --lexical context "retry policy" --mode focus
splicairn --root Dispatch --lexical context "retry policy price" --mode focus
```

The first returns the current decision and privacy rule. The second retains only the rule because the decision gives no price. Use `engine.context("retry policy", mode="focus")` in Python or `project_context` with `focus: true` in MCP. An optional `scope` narrows the candidate subtree. Global instructions still apply. Use the default search for unknown names, code navigation, broad tasks and paraphrases.

## What the packet means

The query must name all significant words of a single current fact, decision or requirement. Their order may differ. A mention in an event cannot nominate a topic. One complete record must cover the remaining terms. The engine refuses to guess among multiple matching records. It checks active versions, expiration, file anchors, conflicts and mandatory instructions in the same SQLite read transaction.

Instructions come first. The full cited claim follows only when it fits. If the required instructions alone exceed the budget, increase it. Check `abstained`, `support.reason`, `support.missing` and `omissions` before using a packet. A stored `source_confidence` is supplied by the writer. It has no calibration as an answer probability. Multiple matches, a historical request, more than 40 significant terms or over 2,048 matching title rows before scoping can trigger review. Search the timeline for older decisions.

Focus skips embedding and reranking. Automatic model selection can count with the verified local MiniLM tokenizer alone. Explicit lexical operation uses UTF-8 bytes. Compact mode and adaptive routing are separate strategies and cannot be combined with focus. Strict checking can further reduce coverage. Lexical support cannot establish truth, detect every negation or guarantee that a topic name describes the record accurately. Inspect the exact text before acting.
