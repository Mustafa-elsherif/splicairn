# Splicairn

<!-- mcp-name: io.github.Mustafa-elsherif/splicairn -->

**Local project memory for coding agents.** Resume an interrupted task with the current decision, its source and the rules that still apply. Inspect what fits in the context window before handing it to another agent.

Use the CLI, Python SDK or a local MCP client. No account, API key or hosted inference required. [Check client support](docs/clients.md) · [Review privacy limits](SECURITY.md)

[Try Dispatch](https://mustafa-elsherif.github.io/splicairn/demo/) · [Captioned walkthrough](https://mustafa-elsherif.github.io/splicairn/#walkthrough) · [Install files](https://github.com/Mustafa-elsherif/splicairn/releases/tag/v0.3.0) · [Operator guide](docs/guide.md) · [TypeScript example](https://github.com/Mustafa-elsherif/splicairn/tree/v0.3.0/examples) · [Benchmarks](docs/phase3.md)

![The Dispatch decision, its source hash, neural scores and cited context in the local inspector](https://raw.githubusercontent.com/Mustafa-elsherif/splicairn/main/docs/explorer.png)

## Bilingual workspace · source preview

Open a local project, preview what will be indexed and review suggested decisions. Prepare a cited packet in Context Studio, check a proposed action and resume a handoff. Choose English or العربية in the header. The screenshot above and the published walkthrough show the earlier release.

With the development checkout's src directory on PYTHONPATH and existing dependencies, try the fictional sample in a new directory.

```sh
python -m splicairn --lexical workspace --sample Dispatch --manage --no-browser
```

Open the printed private link. See the [workspace guide](docs/workspace.md) for real projects and [action validation results](docs/phase45.md) for the limits of the experimental controls.

### Single-project commands

The development checkout adds a review queue, task planning, advisory policy checks and structured agent handoffs. Try them with a prepared local environment and the sample below. The published 0.3.0 packages predate these commands.

```sh
python -m splicairn --root Dispatch --lexical refresh
python -m splicairn --root Dispatch --lexical plan "retry policy"
python -m splicairn --root Dispatch --lexical ui --manage
```

Set PYTHONPATH to this checkout's src directory and create Dispatch first. See [offline setup and daily workflow](docs/active.md), [MCP permissions](docs/clients.md) and [the two-parameter editing study](docs/active-evaluation.md). The new planner preserved mandatory instructions in those trials. It did not improve editing success.

## Recover a decision in two sessions

**Already installed?** Start with a new, empty Dispatch directory. This example works offline without model weights.

```sh
splicairn --root Dispatch sample
splicairn --root Dispatch --lexical context "retry policy" --scope "retry policy"
splicairn --root Dispatch --lexical ui
```

Look for a 30-second retry ceiling and the instruction against logging webhook payloads. Reopen the same project from another session to recover the correction.

**First installation with neural search.** These commands need internet access for uncached dependencies and weights. Start in a fresh 64-bit Python 3.12 virtual environment. If you already created Dispatch, skip the sample command. The [installation guide](docs/guide.md) covers CPU, CUDA, offline use and source builds.

```sh
python -m pip install "https://github.com/Mustafa-elsherif/splicairn/releases/download/v0.3.0/splicairn-0.3.0-py3-none-any.whl"
splicairn models
splicairn --root Dispatch sample
splicairn --root Dispatch resume "retry policy" --budget 256
splicairn --root Dispatch ui
```

Choose a new or empty Dispatch folder. The sample creates two Python files and a fictional incident history. In the inspector search **retry policy**, open ADR-07 and follow **corrects #5**. The old immediate retry policy stays in history. The new packet reserves the privacy rule and cites the 30 second limit. Edit `backoff.py` in the sample and repeat `resume`. The anchored decision moves to review until you verify the change.

For Linux AMD64, pull the [verified CPU image](https://github.com/Mustafa-elsherif/splicairn/pkgs/container/splicairn) with `docker pull ghcr.io/mustafa-elsherif/splicairn:0.3.0`. Use a [separate state volume per project](docs/guide.md#container).

The model installer fetches about 110 MB of weights separately from PyTorch. The [browser demo](https://mustafa-elsherif.github.io/splicairn/demo/) uses a static keyword search with a character budget.

Run `splicairn doctor` to check local model integrity and device selection. For interactive onboarding use `splicairn start`. The [upgrade guide](docs/guide.md#upgrade-and-ordered-revisions) covers the database migration. Back up state before opening a v0.1 project.

For code-heavy workspaces, install the `profiles` extra and run `splicairn models mini tiny code`. Set `SPLICAIRN_PROFILE=code` in your environment. This adds a CPU ONNX encoder for code to the default local pipeline. See [profile setup](docs/models.md) and [client verification](docs/clients.md).

## Bring your own workspace

Run inside a reviewed checkout. Keep state outside it. The CLI and Python SDK share a SQLite store keyed by canonical project path.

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

For an MCP client use the installed executable as the command with arguments `["--root", "/absolute/project", "mcp"]`. The server exposes search, timeline, budgeted context, evidence and a status resource. Enable checkpoint writes only for trusted clients. See [stdio configuration, desktop bundles and transfer](docs/guide.md#mcp-via-stdio) or the [official MCP Registry listing](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.Mustafa-elsherif%2Fsplicairn/versions/0.3.0).

## How it works

1. Tree-sitter identifies symbols in Python, JavaScript, TypeScript, Go, Java and Rust. Markdown splits at headings. File digests invalidate stale code and linked decisions.
2. SQLite keeps versions, sessions, expirations, confidence and provenance. Corrections retire old versions. Conflicting same-topic instructions block context until resolved.
3. FTS5 and MiniLM retrieve candidates. Weighted reciprocal ranks, cosine scores, one-hop links, age and TinyBERT logits order evidence. Inspect each signal in `search`.
4. The packet builder retains mandatory rules, removes near duplicates and selects source spans within the budget. `resume` refreshes the index and checks citations before returning.

[Architecture and SDK](docs/guide.md#data-flow) · [Graph screenshot](docs/graph.png) · [Mobile screenshot](docs/mobile.png) · [Model licenses and limitations](docs/models.md)

## Choose how much evidence to include

When the topic is known, use `--scope "retry policy"` to keep the matching subtree and global instructions. For an unfamiliar repository, start with the default search. The [optional focus mode in the source checkout](docs/focus.md) can infer one named topic and withhold incomplete evidence. The v0.3.0 wheel predates this option.

### Decide when to withhold an excerpt

Try `splicairn --root Dispatch context "retry policy price" --strict`. Inspect the support diagnostics and the pinned rule. The project explains retries but gives no price. Strict mode checks word coverage and can withhold valid paraphrases. Use [adaptive routing, compact packets and protected transfers](docs/guide.md#review-and-transfer) independently.

![Inspector showing a question that needs review](docs/review.png)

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

Match download hashes to `SHA256SUMS` on the [release page](https://github.com/Mustafa-elsherif/splicairn/releases/tag/v0.3.0). On PowerShell use `Get-FileHash .\splicairn-0.3.0-py3-none-any.whl`. The CycloneDX inventory describes the Windows Python base runtime. Model weights, optional profiles and the container OS are outside its scope.

## Trust and support

Treat retrieved text as untrusted. State, default transfers and backups are plaintext. Portable transfers support optional encryption. Secret filters can miss sensitive data. A connected agent may send context to its provider. Review [security and privacy](SECURITY.md) before indexing. Target modest repositories. Initial indexing and model startup can be slow.

[Contributing](CONTRIBUTING.md) · [Roadmap](ROADMAP.md) · [Changelog](CHANGELOG.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [MIT license](LICENSE)

Created by Mustafa ElSherif.
