# Changelog

## 0.2.0

* Added source-ordered revisions, importance, topic scopes, timeline browsing and a transactional upgrade. Back up your 0.1 state before the first open.
* Added Java and Rust symbols, move provenance, incremental reference hints, call candidates and packed Git refs.
* Added optional verified ONNX encoders, revised hybrid ranking, explicit packet omissions and budget accounting.
* Added offline diagnostics, interactive onboarding, a read-only MCP timeline, stricter tool inputs, bounded inference and a session explorer.
* Published the [expanded benchmark, replay and limitations](docs/research.md). The default tied prior symbol recall and lost some reciprocal rank. Learned weights remain experimental.

## 0.1.0

First distribution of the local SQLite memory store, Tree-sitter code index, pinned model manifest with file digests, MiniLM retrieval and TinyBERT reranking, bounded context builder, Python interface, CLI, MCP stdio server and loopback viewer. Includes evaluation scripts and the Dispatch sample.
