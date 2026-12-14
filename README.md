# Splicairn

<!-- mcp-name: io.github.Mustafa-elsherif/splicairn -->

**Local project memory for coding agents.** Keep a decision attached to its source, correct it without losing the history, and recover the evidence in a later session. No hosted model or API key is required.

[Try Dispatch](https://mustafa-elsherif.github.io/splicairn/demo/) · [Captioned walkthrough](https://mustafa-elsherif.github.io/splicairn/#walkthrough) · [Install files](https://github.com/Mustafa-elsherif/splicairn/releases/tag/v0.1.0) · [Operator guide](docs/guide.md) · [Benchmarks](docs/evaluation.md)

![The Dispatch decision, its source hash, neural scores and cited context in the local inspector](https://raw.githubusercontent.com/Mustafa-elsherif/splicairn/main/docs/explorer.png)

## Recover a decision in two sessions

Use a fresh 64-bit Python 3.12 virtual environment. The [installation guide](docs/guide.md) covers CPU and CUDA wheels, storage, offline use and source builds.

```sh
python -m pip install "https://github.com/Mustafa-elsherif/splicairn/releases/download/v0.1.0/splicairn-0.1.0-py3-none-any.whl"
splicairn models
splicairn --root Dispatch sample
splicairn --root Dispatch resume "retry policy" --budget 256
splicairn --root Dispatch ui
```

Choose a new or empty Dispatch folder. The sample creates two Python files and a fictional incident history. In the inspector search **retry policy**, open ADR-07 and follow **corrects #5**. The old immediate retry policy stays in history. The new packet reserves the privacy rule and cites the 30 second limit. Edit `backoff.py` in the sample and repeat `resume`. The anchored decision moves to review until you verify the change.

For Linux AMD64, pull the [verified CPU image](https://github.com/Mustafa-elsherif/splicairn/pkgs/container/splicairn) with `docker pull ghcr.io/mustafa-elsherif/splicairn:0.1.0`. Use a [separate state volume per project](docs/guide.md#container).

The model installer fetches about 110 MB of weights separately from PyTorch. For an initial text-only trial skip the models command and put `--lexical` before `resume` or `ui`. The [browser demo](https://mustafa-elsherif.github.io/splicairn/demo/) uses a static keyword search with a character budget.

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

For an MCP client use the installed executable as the command with arguments `["--root", "/absolute/project", "mcp"]`. The server exposes search, budgeted context, evidence and status. Enable checkpoint writes only for trusted clients. See [stdio configuration, desktop bundles and transfer](docs/guide.md#mcp-via-stdio) or the [official MCP Registry listing](https://registry.modelcontextprotocol.io/v0.1/servers/io.github.Mustafa-elsherif%2Fsplicairn/versions/0.1.0).

## How it works

1. Tree-sitter identifies symbols in Python, JavaScript, TypeScript and Go. Markdown splits at headings. File digests invalidate stale code and linked decisions.
2. SQLite keeps versions, sessions, expirations, confidence and provenance. Corrections retire old versions. Conflicting same-topic instructions block context until resolved.
3. FTS5 and MiniLM retrieve candidates. Weighted reciprocal ranks, cosine scores, one-hop links, age and TinyBERT logits order evidence. Inspect each signal in `search`.
4. The packet builder retains mandatory rules, removes near duplicates and selects source spans within the budget. `resume` refreshes the index and checks citations before returning.

[Architecture and SDK](docs/guide.md#data-flow) · [Graph screenshot](docs/graph.png) · [Mobile screenshot](docs/mobile.png) · [Model licenses and limitations](docs/models.md)

## What was measured

On 42 questions from three held-out project slices with synthetic histories, the full pipeline found the labeled record in the top five **35 times**, versus 16 for lexical and 33 for dense retrieval. The correct cited excerpt contained the answer on 34 questions. Packets averaged 227 encoder tokens, down from 702 for uncapped hybrid top five. In a separate small reader experiment Qwen returned the target phrase on 14 of 24 memory questions. Reranker adaptation produced no held-out gain.

These are narrow results with repeated question templates. They measure retrieval and answer strings. Coding success and generalization to other projects remain open. Read the [frozen targets](bench/PREREGISTRATION.md), [method and ablations](docs/evaluation.md) and [raw results](bench/evidence/).

In an [eight-case follow-up](docs/continuity.md), changing a file made direct retrieval suppress its obsolete value. Refreshing the index recovered all eight new assignments. The reader still returned one wrong number.

## Trust and support

Treat retrieved text as untrusted. State, transfers and backups are plaintext. Secret filters can miss sensitive data. A connected agent may send context to its provider. Review [security and privacy](SECURITY.md) before indexing. Target modest repositories. Initial indexing and model startup can be slow.

[Contributing](CONTRIBUTING.md) · [Roadmap](ROADMAP.md) · [Changelog](CHANGELOG.md) · [Code of conduct](CODE_OF_CONDUCT.md) · [MIT license](LICENSE)

Created by Mustafa ElSherif.
