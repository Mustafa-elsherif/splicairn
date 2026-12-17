# Changelog

## Unreleased

- Add optional focus mode for one intact named policy through the CLI, Python and MCP. Broad retrieval remains the default.
- Count focused packets with the local MiniLM tokenizer without loading either neural network. Lexical operation continues to count UTF-8 bytes.
- Respect Hugging Face and Transformers offline flags during explicit model installation.

## 0.3.0

- Narrow large lexical lookups and reduce repeated file checks. FTS scoping can omit graph-only matches. Full neural ranking remains the default.
- Expose topic filtering in CLI and MCP context requests. Add opt-in adaptive routing, strict evidence review and compact packets across CLI, SDK, MCP and the inspector.
- Trace explicit Python imports and potential renames. Rebuild old file indexes for updated metadata.
- Add authenticated transfers, sequence preservation, file identity checks, cancellation checks and Bash completion.
- Publish [issue history, controlled editing, calibration and scale results](docs/phase3.md), including regressions and unsuccessful models.

## 0.2.0

* Added source-ordered revisions, importance, topic scopes, timeline browsing and a transactional upgrade. Back up your 0.1 state before the first open.
* Added Java and Rust symbols, move provenance, incremental reference hints, call candidates and packed Git refs.
* Added optional verified ONNX encoders, revised hybrid ranking, explicit packet omissions and budget accounting.
* Added offline diagnostics, interactive onboarding, a read-only MCP timeline, stricter tool inputs, bounded inference and a session explorer.
* Published the [expanded benchmark, replay and limitations](docs/research.md). The default tied prior symbol recall and lost some reciprocal rank. Learned weights remain experimental.

## 0.1.0

First distribution of the local SQLite memory store, Tree-sitter code index, pinned model manifest with file digests, MiniLM retrieval and TinyBERT reranking, bounded context builder, Python interface, CLI, MCP stdio server and loopback viewer. Includes evaluation scripts and the Dispatch sample.
