# Roadmap

The [0.3 study](docs/phase3.md) found no reliable advantage from learned issue ranking or constrained editing with memory. Priorities for the next evaluation follow.

1. Extend fixture coverage to multi-package monorepos, semantic renames and ambiguous imports. Evaluate incremental invalidation against real edit traces.
2. Add calibrated abstention and semantic contradiction review after building a separately labeled corpus. Measure cost, false suppression and precision.
3. Investigate encrypted local storage and more granular client capabilities. Profile vector search above 100,000 chunks before selecting an approximate index.
4. Evaluate on independently authored tasks and executable patches. Report confidence intervals by project, generation failures and full cost per successful task.
