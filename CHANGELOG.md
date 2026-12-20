# Changelog

## 1.0.0

Memory that runs itself.

- Autopilot for Claude Code: `splicairn autopilot claude-code` adds project hooks. Each session starts with a short cited memory packet, and what a session decides waits in the review queue when it ends.
- A living project brief that `splicairn brief sync` keeps inside CLAUDE.md, AGENTS.md, Cursor rules, Copilot instructions or GEMINI.md, between Splicairn's markers only.
- Suggestions from commit messages, ADRs, agent instruction files and TODO comments, with an "Accept all from this source" action after preview.
- Home is a daily cockpit: recent sessions, the review queue, decisions affected by new commits, brief status and agent connections. Ctrl+K runs actions.
- Ask your project: `splicairn ask`, the Ask box and the `ask_memory` MCP tool answer with quoted sentences and their sources, or say that memory has no answer.
- Arabic questions rank with the optional multilingual model.
- One-line install for Windows, macOS and Linux, `splicairn setup` for a guided first run and `splicairn app` with recent projects.
- A new website, demo and README in English and Arabic.

## 0.4.0

- Bilingual English and Arabic workspace: home, projects, memory, agents, context studio, knowledge graph, sessions, activity and settings.
- `splicairn workspace` opens one or more authorized project folders, or the Dispatch sample.
- `splicairn connect` prints or writes project MCP configuration for Claude Code, Codex, Cursor, VS Code, Gemini CLI and other clients.
- Task packets with `plan`, policy checks with `guard`, structured handoffs and task completion.
- Change tracking with `watch` and `refresh --verify`, with source suggestions waiting for review.
- Focus mode returns one current decision for a named topic.
- Faster dense search and a faster CLI start.

## 0.3.0

- Faster lexical lookups and topic filters in CLI and MCP context requests.
- Compact packets and strict evidence review across CLI, Python, MCP and the inspector.
- Python import tracing and rename detection.
- Authenticated transfers between machines and Bash completion.

## 0.2.0

- Ordered revisions, importance, topic scopes and a timeline view.
- Java and Rust symbols, move tracking and call candidates.
- Optional verified ONNX encoders and explicit packet omissions.
- Offline diagnostics, guided setup and a session explorer.

## 0.1.0

- Local SQLite memory store, code index, MiniLM search with TinyBERT reranking, budgeted context, Python interface, CLI, MCP server and the Dispatch sample.
