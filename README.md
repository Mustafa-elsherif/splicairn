# Splicairn

<!-- mcp-name: io.github.Mustafa-elsherif/splicairn -->

**Your coding agents never start from zero.**

Splicairn keeps a local memory of your project's decisions, rules and tasks. Every new Claude Code, Codex or Cursor session starts with the part it needs, with sources. When a session ends, what it decided waits in a review queue for you. Nothing leaves your machine.

[**Open the demo**](https://mustafa-elsherif.github.io/splicairn/demo/) · [PyPI](https://pypi.org/project/splicairn/) · [Guide](docs/guide.md) · [Website](https://mustafa-elsherif.github.io/splicairn/) · [العربية](README.ar.md)

<a href="https://mustafa-elsherif.github.io/splicairn/demo/">
<picture>
  <source media="(prefers-color-scheme: light)" srcset="docs/screens/home-light.png">
  <img src="docs/screens/home-dark.png" width="1440" alt="Splicairn Home for the fictional Dispatch project: the next action, recent agent sessions, the review queue and agent connections.">
</picture>
</a>

## How it works

![How it works. Session ends: Decisions, rules and tasks are noted with their source. Review queue: Nothing becomes memory on its own (Dismissed). Local store: SQLite on your machine, with old facts closed and not erased. Retrieval: Words, meaning and links between code and records. Next session: A short packet with sources, before the first question.](docs/diagrams/how-it-works.webp)

![Finds more, and says it in fewer tokens. Preregistered test on 42 questions over three held-out projects. Recall at 5 against words alone. The packet also uses 67.6% fewer tokens than the first five results.](docs/diagrams/results.webp)

## Install

```sh
pip install splicairn
```

You need Python 3.11 or newer. No GPU, account or API key. Then run `splicairn doctor` to check the installation.

<details>
<summary>One-line installers, which find uv, pipx or pip by themselves</summary>

Windows (PowerShell):

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://github.com/Mustafa-elsherif/splicairn/releases/latest/download/install.ps1 | iex"
```

macOS and Linux:

```sh
curl -LsSf https://github.com/Mustafa-elsherif/splicairn/releases/latest/download/install.sh | sh
```

They finish with `splicairn doctor`.

</details>

## Quick start

Run these inside your project:

```sh
splicairn setup
splicairn ask "What is our retry policy?"
splicairn app
```

- `setup` picks the project folder, previews and builds the index, offers the suggestions it found in your commits, ADRs and agent files, then asks which agents to connect. Every file change is shown as a diff before it is written.
- `ask` answers with sentences quoted from memory, each with its source. When memory has no answer, it says so.
- `app` opens the local app on the next action, recent sessions and the review queue.

## What it does

- **Autopilot for Claude Code.** `splicairn autopilot claude-code` adds project hooks. Each session starts with a short cited memory packet. Before compaction and when a session ends, Splicairn saves a checkpoint and queues the decisions, rules and tasks it heard. `--remove` takes the hooks out again.
- **A living brief.** `splicairn brief sync --target agents` writes a cited project brief into AGENTS.md, between Splicairn's markers only. Targets: CLAUDE.md, AGENTS.md, Cursor rules, Copilot instructions and GEMINI.md. Autopilot keeps it fresh.
- **A review queue.** Suggestions from sessions, commit messages, ADRs, agent instruction files and TODO comments wait with their source until you approve or dismiss them. Nothing becomes memory on its own.
- **Ask your project.** Extractive answers with the record and source of every sentence, in the app, the CLI and over MCP.
- **Mission control.** The app shows recent sessions, the queue, decisions affected by recent commits, brief status and each agent's connection. Press Ctrl+K for actions.
- **English and Arabic.** The whole app works in both, with a right-to-left layout. With the multilingual model, questions can be asked in Arabic too.

## Agents

| Agent | Connection | Status |
| --- | --- | --- |
| Claude Code | Hooks, MCP and CLAUDE.md | Hooks verified. MCP connects after you approve it; tool calls not yet tested. |
| Codex | MCP and AGENTS.md | Verified: five MCP tools and AGENTS.md |
| VS Code | MCP | Server registers; chat use not tested |
| Gemini CLI | MCP and GEMINI.md | Configured; Gemini turns it off in folders you have not trusted |
| Cursor | MCP and Cursor rules | Configuration documented, not tested |
| GitHub Copilot CLI | MCP and Copilot instructions | Configuration documented, not tested |
| Any MCP client | `splicairn connect generic` | Standard MCP over stdio |

`splicairn connect <agent>` prints the configuration; `--write` saves it inside the project and refuses user-level files. Details are in [client setup](docs/clients.md).

## Privacy

- Memory is a SQLite database on your machine. There is no account, API key or hosted inference.
- The only downloads are model weights, fetched once: about 110 MB, plus 118 MB for the optional multilingual model. Add `--lexical` to use keyword search without them.
- The app server listens only on 127.0.0.1.
- Memory and backups are plain text, not encrypted. Secret filters reduce leaks but can miss data.
- Retrieved memory is quoted project text; treat it as untrusted. A connected agent may send the context it receives to its own provider.

Read [security and privacy](SECURITY.md) for the details.

## Documentation

[User guide](docs/guide.md) · [The app](docs/workspace.md) · [Daily workflow](docs/active.md) · [Automatic capture](docs/capture.md) · [Agent setup](docs/clients.md) · [Models](docs/models.md) · [Focus mode](docs/focus.md) · [Install and distribution](docs/distribution.md)

A CPU container for Linux on AMD64: `docker pull ghcr.io/mustafa-elsherif/splicairn:latest`. Release files come with `SHA256SUMS` on the [release page](https://github.com/Mustafa-elsherif/splicairn/releases/latest).

## License

[MIT](LICENSE) · [Contributing](CONTRIBUTING.md) · [Changelog](CHANGELOG.md) · [Code of conduct](CODE_OF_CONDUCT.md)

Created by Mustafa ElSherif.
