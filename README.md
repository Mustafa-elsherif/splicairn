# Splicairn

<!-- mcp-name: io.github.Mustafa-elsherif/splicairn -->

**Local project memory for coding agents.** Resume an interrupted task with the current decision, its source and the rules that still apply. Inspect what fits in the context window before handing it to another agent.

Use the bilingual workspace, the CLI, the Python SDK or a local MCP client. No account, API key or hosted inference required. [Check client support](docs/clients.md) · [Review privacy limits](SECURITY.md) · [العربية](README.ar.md)

[Try Dispatch in the browser](https://mustafa-elsherif.github.io/splicairn/demo/) · [Install files](https://github.com/Mustafa-elsherif/splicairn/releases/tag/v0.4.0) · [Operator guide](docs/guide.md) · [Workspace guide](docs/workspace.md) · [TypeScript example](https://github.com/Mustafa-elsherif/splicairn/tree/v0.4.0/examples) · [Benchmarks](docs/phase3.md)

![Splicairn workspace home for the fictional Dispatch project: index status, pending decisions and recent activity](docs/screens/home.png)

[Arabic, right-to-left layout](docs/screens/home-ar.png) · [Knowledge graph](docs/screens/graph.png) · [Memory on a phone](docs/screens/memory-mobile.png) · [First-run welcome](docs/screens/welcome.png)

## Quick start

Start in a fresh 64-bit Python 3.12 virtual environment. Installing needs internet access for uncached dependencies. The sample below runs offline without model weights.

```sh
python -m pip install "https://github.com/Mustafa-elsherif/splicairn/releases/download/v0.4.0/splicairn-0.4.0-py3-none-any.whl"
splicairn --version
splicairn --lexical workspace --sample Dispatch
```

The last command creates fictional Dispatch records in a new or empty `Dispatch` directory and opens a private local link. Choose **Prepare context** or enter `retry policy` in Context Studio. Look for the 30-second retry ceiling, the correction that replaced the old immediate retry and the instruction against logging webhook payloads. Stop the server with Ctrl+C. Running `splicairn` without arguments prints a short start guide.

## Open your own project

Run inside a reviewed checkout. State stays outside it, keyed by the canonical project path.

```sh
splicairn workspace . --manage
splicairn connect claude-code --print
splicairn plan "retry policy"
```

- `workspace .` names the folder it will index and asks for confirmation. Use `--yes` for unattended runs, or repeat `--project DIR` for up to 16 roots. Omit `--manage` for read-only inspection. Choose English or العربية in the header.
- `connect` prints MCP configuration for `claude-code`, `codex`, `cursor`, `vscode`, `gemini` or `generic`. `--write` saves it inside the project root only and refuses user-level configuration. Event and checkpoint tools stay off unless you add `--allow-events` or `--allow-checkpoint`. See [which clients were verified](docs/clients.md).
- `plan` compiles a cited task packet with mandatory rules, scoped evidence and stale-source checks. `guard` checks a proposed action against recorded policy. `finish` and `outcome` record what happened. Policy checks are advisory.

Learned outcome tie-breaking (`plan --learning`) is **experimental and off by default**. In the [two-parameter editing study](docs/phase45.md) the editing adoption gate **failed**. The planner kept the mandatory rule in every trial but solved 3 of 6 controls, versus 6 for plain code retrieval. The best new arm only tied code retrieval. See [the active-memory evaluation](docs/active-evaluation.md) for the limits.

The [workspace guide](docs/workspace.md) covers indexing previews, the review queue, focus mode and handoffs. The [daily workflow](docs/active.md) covers `refresh --verify`, `watch` and offline flags.

## Recover a decision in two sessions

```sh
splicairn models
splicairn --root Dispatch sample
splicairn --root Dispatch resume "retry policy" --budget 256
splicairn --root Dispatch ui
```

`models` fetches about 110 MB of weights separately from PyTorch. Skip it and add `--lexical` to stay offline. Choose a new or empty Dispatch folder, or reuse the one from the quick start and skip `sample`. In the inspector search **retry policy**, open ADR-07 and follow **corrects #5**. The old immediate retry policy stays in history. The new packet reserves the privacy rule and cites the 30 second limit. Edit `backoff.py` in the sample and repeat `resume`. The anchored decision moves to review until you verify the change.

For Linux AMD64, pull the [verified CPU image](https://github.com/Mustafa-elsherif/splicairn/pkgs/container/splicairn) with `docker pull ghcr.io/mustafa-elsherif/splicairn:0.4.0`. Use a [separate state volume per project](docs/guide.md#container). The [browser demo](https://mustafa-elsherif.github.io/splicairn/demo/) uses a static keyword search with a character budget. Its captioned [walkthrough](https://mustafa-elsherif.github.io/splicairn/#walkthrough) shows the previous 0.3 interface.

Run `splicairn doctor` to check local model integrity and device selection. The [upgrade guide](docs/guide.md#upgrade-and-ordered-revisions) covers the database migration. Back up state before opening a v0.1 project.

For code-heavy workspaces, install the `profiles` extra and run `splicairn models mini tiny code`. Set `SPLICAIRN_PROFILE=code` in your environment. This adds a CPU ONNX encoder for code to the default local pipeline. See [profile setup](docs/models.md).

## Record memory from the CLI and SDK

```sh
splicairn init
splicairn index
splicairn remember instruction privacy "Never log request bodies."
splicairn remember decision queue "Drain pending writes before shutdown." --source ADR-21
splicairn checkpoint "Added shutdown handling" "Test a worker restart"
```

```python
from splicairn import Engine
from splicairn.workflow import resume

agent = Engine(".", session="review")
packet = resume(agent, "worker shutdown", 384)["context"]
print(packet["text"])
for citation in packet["ids"]:
    print(agent.evidence(citation)["source"])
```

For an MCP client, `splicairn connect` prints the configuration. Manually, use the installed executable as the command with arguments `["--root", "/absolute/project", "mcp"]`. The server exposes search, timeline, budgeted context, evidence and a status resource. Enable checkpoint writes only for trusted clients. See [stdio configuration, desktop bundles and transfer](docs/guide.md#mcp-via-stdio) or the [official MCP Registry listing](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.Mustafa-elsherif%2Fsplicairn/versions/0.4.0).

## How it works

1. Tree-sitter identifies symbols in Python, JavaScript, TypeScript, Go, Java and Rust. Markdown splits at headings. File digests invalidate stale code and linked decisions. Refresh reindexes only changed files.
2. SQLite keeps versions, sessions, expirations, confidence and provenance. Corrections retire old versions. Conflicting same-topic instructions block context until resolved.
3. FTS5 and MiniLM retrieve candidates. Weighted reciprocal ranks, cosine scores, one-hop links, age and TinyBERT logits order evidence. Inspect each signal in `search`.
4. The packet builder retains mandatory rules, removes near duplicates and selects source spans within the budget. `resume` and `plan` refresh the index and check citations before returning.

[Architecture and SDK](docs/guide.md#data-flow) · [Model licenses and limitations](docs/models.md)

## Choose how much evidence to include

When the topic is known, use `--scope "retry policy"` to keep the matching subtree and global instructions. For an unfamiliar repository, start with the default search. [Focus mode](docs/focus.md) can infer one named topic and withhold incomplete evidence.

Try `splicairn --root Dispatch context "retry policy price" --strict`. Inspect the support diagnostics and the pinned rule. The project explains retries but gives no price. Strict mode checks word coverage and can withhold valid paraphrases. Use [adaptive routing, compact packets and protected transfers](docs/guide.md#review-and-transfer) independently.

## What was measured

In the [issue history study](docs/phase3.md), MiniLM retrieved a prior report touching a shared Python path for 482 of 942 eligible queries. A trained ensemble found 483. That one extra hit did not justify a new default. A small editor failed to improve with memory when selecting patches. When the tool instead set a parameter, lexical retrieval solved 64 of 100 cases versus 18 without context. An exploratory trial with the exact topic key solved 80. These narrow tasks reuse the same function templates.

On 42 questions from three held-out project slices with synthetic histories, the full pipeline found the labeled record in the top five **35 times**, versus 16 for lexical and 33 for dense retrieval. The correct cited excerpt contained the answer on 35 questions. Packets averaged 184 encoder tokens, down from 702 for uncapped hybrid top five. Qwen returned the target phrase on 16 of 24 memory questions.

On a separate [528-query test](docs/research.md) the optional code profile found 491 targets in the top five. The default matched v0.1.0 at 442 hits and delivered the target identifier in 437 packets, up from 403. Each query searched at most 110 masked symbols from one repository. The learned models missed the adoption threshold.

These are narrow results with repeated question templates. They measure retrieval and answer strings. Coding success and generalization to other projects remain open. Read the [frozen targets](bench/PREREGISTRATION.md), [historical method and ablations](docs/evaluation.md) and [raw results](bench/evidence/).

In an [eight-case follow-up](docs/continuity.md), changing a file made direct retrieval suppress its obsolete value. Refreshing the index recovered all eight new assignments. The reader still returned one wrong number.

## MCP marketplace

[![Splicairn MCP server](https://mcprush.com/badge/splicairn-mcp/card.svg)](https://mcprush.com/to/splicairn-mcp?ref=badge)

[Splicairn on MCPRush](https://mcprush.com/mustafa-elsherif/splicairn-mcp) is claimed by the project owner. MCPRush reported **Grade A** to the owner as a marketplace assessment. It provides no scientific validation or security certification. [Distribution and measurement guide](docs/distribution.md)

## Verify a release

Match download hashes to `SHA256SUMS` on the [release page](https://github.com/Mustafa-elsherif/splicairn/releases/tag/v0.4.0). On PowerShell use `Get-FileHash .\splicairn-0.4.0-py3-none-any.whl`. The CycloneDX inventory describes the Windows Python base runtime. Model weights, optional profiles and the container OS are outside its scope.

## Trust and support

Treat retrieved text as untrusted. State, default transfers and backups are plaintext. Portable transfers support optional encryption. Secret filters can miss sensitive data. A connected agent may send context to its provider. Review [security and privacy](SECURITY.md) before indexing. Target modest repositories. Initial indexing and model startup can be slow.

[Contributing](CONTRIBUTING.md) · [Roadmap](ROADMAP.md) · [Changelog](CHANGELOG.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [MIT license](LICENSE)

Created by Mustafa ElSherif.
