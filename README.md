# Splicairn

<!-- mcp-name: io.github.Mustafa-elsherif/splicairn -->

**Local project memory for coding agents.** Resume an interrupted task with the current decision, its source and the rules that still apply. Inspect what fits in the context window before handing it to another agent.

Use the bilingual workspace, the CLI, the Python SDK or a local MCP client. No account, API key or hosted inference required. [Check client support](docs/clients.md) · [Review privacy limits](SECURITY.md) · [العربية](README.ar.md)

[Try Dispatch in the browser](https://mustafa-elsherif.github.io/splicairn/demo/) · [Install files](https://github.com/Mustafa-elsherif/splicairn/releases/latest) · [Operator guide](docs/guide.md) · [Workspace guide](docs/workspace.md) · [TypeScript example](https://github.com/Mustafa-elsherif/splicairn/tree/v0.4.0/examples)

![Splicairn workspace home for the fictional Dispatch project: index status, pending decisions and recent activity](docs/screens/home.png)

[Arabic, right-to-left layout](docs/screens/home-ar.png) · [Knowledge graph](docs/screens/graph.png) · [Memory on a phone](docs/screens/memory-mobile.png) · [First-run welcome](docs/screens/welcome.png)

## Quick start

Start in a fresh 64-bit Python 3.12 virtual environment. Download the wheel from the [latest release](https://github.com/Mustafa-elsherif/splicairn/releases/latest). Installing needs internet access for uncached dependencies. The sample below runs offline without model weights.

```sh
python -m pip install ./splicairn-*-py3-none-any.whl
splicairn --version
splicairn --lexical workspace --sample Dispatch
```

The last command creates fictional Dispatch records in a new or empty `Dispatch` directory and opens a private local link. Choose **Prepare context** or enter `retry policy` in Context Studio. Look for the 30-second retry ceiling, the correction that replaced the old immediate retry and the instruction against logging webhook payloads. Stop the server with Ctrl+C. Running `splicairn` without arguments prints a short start guide.

## Open your own project

Run inside a reviewed checkout. State stays outside it, keyed by the canonical project path.

```sh
splicairn workspace . --manage
splicairn autopilot claude-code
splicairn brief sync --target agents
splicairn connect claude-code --print
splicairn plan "retry policy"
```

- `workspace .` names the folder it will index and asks for confirmation. Use `--yes` for unattended runs, or repeat `--project DIR` for up to 16 roots. Omit `--manage` for read-only inspection. Choose English or العربية in the header.
- `autopilot claude-code` adds Claude Code hooks to `.claude/settings.local.json` (`--shared` for `.claude/settings.json`) after showing the diff. Each new session starts with a short cited memory packet. When a session ends, Splicairn records a checkpoint for sessions that changed files and queues decisions, rules and tasks it heard for your review. Nothing is confirmed without you. Existing hooks are kept, and `--remove` takes Splicairn's hooks out again.
- `refresh` also reads decision-stating commit messages, ADRs, existing agent instruction files and TODO comments, and queues them as suggestions with their source. Repository text is untrusted, so nothing is confirmed until you accept it. `accept-source` accepts a reviewed source in one step. See [repository capture](docs/capture.md).
- `brief sync --target agents` keeps a cited project brief in AGENTS.md: purpose, structure, conventions, active rules, current decisions, open tasks, recent changes and known pitfalls. The brief is built from the code index, confirmed memory and local git history. Other targets are `claude`, `cursor`, `copilot` and `gemini`. Splicairn writes only between its markers and shows the diff before writing. After that, each session end and each `refresh` keeps the brief current. `splicairn brief` shows it, and you can pin, hide, edit or add lines there or in the app. See [project brief](docs/clients.md#project-brief).
- `connect` prints MCP configuration for `claude-code`, `codex`, `cursor`, `vscode`, `gemini` or `generic`. `--write` saves it inside the project root only and refuses user-level configuration. Event and checkpoint tools stay off unless you add `--allow-events` or `--allow-checkpoint`. See [which clients were verified](docs/clients.md).
- `plan` compiles a cited task packet with mandatory rules, scoped evidence and stale-source checks. `guard` checks a proposed action against recorded policy. `finish` and `outcome` record what happened. Policy checks are advisory.

The [workspace guide](docs/workspace.md) covers indexing previews, the review queue, focus mode and handoffs. The [daily workflow](docs/active.md) covers `refresh --verify`, `watch` and offline flags.

## Recover a decision in two sessions

```sh
splicairn models
splicairn --root Dispatch sample
splicairn --root Dispatch resume "retry policy" --budget 256
splicairn --root Dispatch ui
```

`models` fetches about 110 MB of weights separately from PyTorch. Skip it and add `--lexical` to stay offline. Choose a new or empty Dispatch folder, or reuse the one from the quick start and skip `sample`. In the inspector search **retry policy**, open ADR-07 and follow **corrects #5**. The old immediate retry policy stays in history. The new packet reserves the privacy rule and cites the 30 second limit. Edit `backoff.py` in the sample and repeat `resume`. The anchored decision moves to review until you verify the change.

For Linux AMD64, pull the [verified CPU image](https://github.com/Mustafa-elsherif/splicairn/pkgs/container/splicairn) with `docker pull ghcr.io/mustafa-elsherif/splicairn:latest`. Use a [separate state volume per project](docs/guide.md#container). The [browser demo](https://mustafa-elsherif.github.io/splicairn/demo/) uses a static keyword search with a character budget.

Run `splicairn doctor` to check local model integrity and device selection. The [upgrade guide](docs/guide.md#upgrade-and-ordered-revisions) covers the database migration. Back up state before upgrading.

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

## Verify a release

Match download hashes to `SHA256SUMS` on the [release page](https://github.com/Mustafa-elsherif/splicairn/releases/latest). On PowerShell use `Get-FileHash .\splicairn-*.whl`. The CycloneDX inventory describes the Windows Python base runtime. Model weights, optional profiles and the container OS are outside its scope.

## Trust and support

Treat retrieved text as untrusted. State, default transfers and backups are plaintext. Portable transfers support optional encryption. Secret filters can miss sensitive data. A connected agent may send context to its provider. Review [security and privacy](SECURITY.md) before indexing. Target modest repositories. Initial indexing and model startup can be slow.

[Contributing](CONTRIBUTING.md) · [Roadmap](ROADMAP.md) · [Changelog](CHANGELOG.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [MIT license](LICENSE)

Created by Mustafa ElSherif.
