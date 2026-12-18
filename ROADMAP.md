# Roadmap

The [0.3 study](docs/phase3.md) found no reliable advantage from learned issue ranking or constrained editing with memory. Priorities for the next evaluation follow.

1. Extend fixture coverage to multi-package monorepos, semantic renames and ambiguous imports. Evaluate incremental invalidation against real edit traces.
2. Add calibrated abstention and semantic contradiction review after building a separately labeled corpus. Measure cost, false suppression and precision.
3. Investigate encrypted local storage and more granular client capabilities. Profile vector search above 100,000 chunks before selecting an approximate index.
4. Evaluate on independently authored tasks and executable patches. Report confidence intervals by project, generation failures and full cost per successful task.

## After 0.4

The [0.4 study](docs/phase45.md) failed its editing adoption gate, so learned tie-breaking stays experimental and off by default. The following items are planned. None is implemented or evaluated yet.

5. Run a bilingual Arabic and English retrieval evaluation. Register the cases and analysis before the first run.
6. Add opt-in name and value facts. Each fact cites its source and goes through review before use.
7. Show recent Git history that touches the cited files on the workspace Home view, after a privacy review of what is read.
8. Add `handoff --draft` and a matching Sessions button to prepare a handoff for review before saving it.
9. Split the browser workspace into ES modules behind an automated browser test gate.
10. Add commands to the workspace command palette, in addition to navigation and search.
