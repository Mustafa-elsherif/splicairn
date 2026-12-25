# Operator and API guide

## Installation

### From PyPI

```sh
pip install splicairn
splicairn doctor
```

Python 3.11 or newer. The package is [splicairn on PyPI](https://pypi.org/project/splicairn/).

### One-line install

Windows PowerShell:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://github.com/Mustafa-elsherif/splicairn/releases/latest/download/install.ps1 | iex"
```

macOS and Linux:

```sh
curl -LsSf https://github.com/Mustafa-elsherif/splicairn/releases/latest/download/install.sh | sh
```

The script installs the release wheel for the current user with the first tool it finds: `uv tool install`, then `pipx`, then `pip install --user`. It then runs `splicairn doctor`. It changes no agent configuration. Set `SPLICAIRN_WHEEL` to a local wheel file or a wheel URL to install that wheel instead of the release one. Read the script before running it, or download it from the release and compare it with `SHA256SUMS`. After installation, run `splicairn setup` and `splicairn models`.

### Manual install

Use 64-bit Python 3.12 in a dedicated virtual environment. The package declares Python 3.11 or later. Platform support also depends on binary wheels for PyTorch, tokenizers and the syntax grammars. For a checkout, run these commands from its root.

```sh
python -m venv .venv
# Windows PowerShell
.venv\Scripts\Activate.ps1
# Bash or zsh instead
# source .venv/bin/activate
python -m pip install .
splicairn models
```

Linux users who want a smaller CPU installation can install a compatible CPU PyTorch wheel first from the official CPU wheel index. For GPU support use the [official PyTorch selector](https://pytorch.org/get-started/locally/) for a build satisfying the package constraints. Test with `python -c "import torch; print(torch.cuda.is_available())"`. Use `SPLICAIRN_DEVICE=cpu` to force CPU inference. Device selection otherwise checks CUDA and available memory.

`splicairn models` fetches about 110 MB of encoder and cross-encoder weights, plus tokenizers and metadata. Resume by repeating the command. Completed, verified files are reused. The installer uses direct HTTPS to Hugging Face without saved account credentials. Transfer the complete verified model folders to an offline machine when necessary. Do not copy files from an untrusted source.

Setting `HF_HUB_OFFLINE=1` or `TRANSFORMERS_OFFLINE=1` also prevents the explicit model installer from requesting missing or corrupt files. The normal search path uses local weights.

## First session

`splicairn setup` walks through a first run in an interactive terminal: choose the project folder, preview what will be indexed, choose agents (autopilot hooks, the living brief or MCP configuration) and ask a first question answered from memory. Each change to a project file is shown and confirmed before it is written. `splicairn app` then opens the workspace with recent projects.

The same steps by hand: run commands in a stable, reviewed project. Global options precede the command.

```sh
splicairn init
splicairn index
splicairn remember instruction privacy "Never store raw webhook bodies."
splicairn remember decision storage "Use SQLite on the worker." --source ADR-14
splicairn checkpoint "Migrated worker state" "Verify parallel retries"
splicairn resume "worker retries" --budget 384
splicairn ui
```

The viewer opens a private loopback link. Keep its terminal open. Press slash to focus search. Use the kind filter, follow a numbered citation, or use the graph to inspect related records. Handoffs group entries by session. Use Tab and Enter throughout. Reload by reopening the full private link. Close with Ctrl+C.

### Command reference

| Command | Effect |
|---|---|
| `start`, `doctor` | Interactive onboarding or offline model, CUDA and workspace diagnostics. |
| `setup` | Guided first run: project, index preview, agents and a first question. Needs an interactive terminal. |
| `app [DIR...]`, `app --shortcut [desktop\|start-menu]` | Open the workspace with recent projects. Given folders are added after confirmation (or `--yes`). On Windows, `--shortcut` creates a desktop or Start menu shortcut after showing its path and target. |
| `autopilot claude-code`, `brief`, `ask QUESTION` | Install project-scoped Claude Code hooks, keep the living project brief in agent instruction files, or answer a question with sentences quoted from memory. See [clients](clients.md). |
| `--version` | Print the installed version. Running `splicairn` alone prints a short start guide. |
| `workspace --sample DIR`, `workspace DIR --manage` | Open the bilingual multi-project workspace with the Dispatch sample or confirmed project folders. See the [workspace guide](workspace.md). |
| `connect CLIENT --print` or `--write` | Print or merge MCP configuration for claude-code, codex, cursor, vscode, gemini or generic into a project file. See [clients](clients.md). |
| `plan QUERY`, `guard OP TARGET`, `finish ID TEXT` | Compile a cited task packet, check an action against recorded rules (advisory) or close a task. See [active memory](active.md). |
| `timeline --scope api --limit 20` | Browse history newest first. Page with --before ID or restrict with --from-session LABEL. |
| `--root PATH --session LABEL init` | Initialize an isolated store. Sessions are random by default. |
| `index` | Atomically reconcile added, changed, removed and renamed source paths. |
| `remember KIND TOPIC TEXT` | Append a decision, fact, requirement, test, bug, instruction, task, event or checkpoint. Optional flags include --source, --confidence, --ttl in seconds, --anchor and --correct ID. |
| `history`, `evidence ID` | Inspect all versions or one record, even when no longer current. |
| `search QUERY -k 8 --mode full` | Ranked records with individual retrieval signals. Filter using --kind or --scope. Use global --pretty for compact search or context output. Modes include lexical, dense, hybrid and full. |
| `context QUERY --budget 512` | Generate a packet without reindexing. Text contains source labels and local IDs. The surrounding JSON and metadata are outside the budget. Pass only the text as context. |
| `resume QUERY` | Reindex, purge expired records, retrieve, verify live citations and retry once on interruption. State and timings are written to last-run.json in private storage. |
| `refresh`, `project`, `review ID approve`, `accept-source SOURCE` | Reindex, update a synced brief and queue suggestions from the repository, then list and review them. See [repository capture](capture.md). |
| `checkpoint DONE PENDING` | Append a structured session handoff. |
| `forget ID`, `compact` | Delete a selected memory or purge expired entries. Code is managed through source changes followed by index. |
| `status` | SQLite quick check, indexed files and counts by validity. |
| `export PATH`, `import PATH --trust` | Transfer current memory with anchor hashes. No file contents, vectors or old versions. Review before import. |
| `--lexical search QUERY` | Explicit FTS-only operation. Missing models also cause automatic FTS fallback in full mode. Dense and hybrid requests fail if missing. |
| `mcp`, `ui --port 7864` | Serve a local client or loopback inspector. |

An anchor is a workspace-relative file path with forward slashes. Anchor hashes invalidate memory automatically on change. Correct using the original topic and kind, for example `splicairn remember decision storage "Use Postgres." --correct 12` if 12 is the current ID. Independent incompatible bodies for a fact, instruction or decision sharing the same normalized topic cause a conflict. Both are suppressed until resolved. Delete the erroneous version or correct it to the agreed value. An unresolved or stale instruction blocks context. Tasks expire after seven days unless given a TTL. Events are explicitly curated. Nothing listens to terminal activity.

### Upgrade and ordered revisions

Before opening a 0.1 store, stop all writers and back up its entire state directory. The first open migrates the schema to version 2 in a write transaction. IDs are retained. Run status and index afterwards. Restore the backup to roll back. Keep the original project path.

```sh
splicairn remember decision api/retry "Allow two attempts" --source release --sequence 1
splicairn remember decision api/retry "Allow three attempts" --source release --sequence 2 --importance 0.8
splicairn timeline --scope api
```

Sequences must increase within a kind, topic and source. They supersede the previous ordered fact or decision for that source. Use --correct for manual revision instead. Importance ranges from 0 to 1. Competing active claims can enter conflict. The Timeline tab filters by session. Workspace shows diagnostics and refreshes the snapshot. The viewer loads up to 1,200 recent records.

### Look up a single named policy

Use [focus mode](focus.md) to request one intact current fact, decision or requirement. For example, `splicairn --root Dispatch --lexical context "retry policy" --mode focus` uses no model weights. In MCP set `focus` to true on `project_context`. Keep compact and adaptive off. Review the reason when only the global rules are returned.

### Python SDK

```python
from splicairn import Engine
from splicairn.workflow import resume

engine = Engine(".", session="worker-review")
engine.index()
record = engine.remember("decision", "retries", "Retry twice.", source="ADR-2")
engine.remember("decision", "retries", "Retry once.", correct=record["id"])
engine.checkpoint("Reviewed the queue", "Confirm retry counts")
next_agent = Engine(".", session="verification")
print(next_agent.search("retries", k=3, kind="decision"))
print(resume(next_agent, "queue", 256)["context"]["text"])
```

Engine(root, session=None, models="auto") accepts models=None for lexical only. search also supports session, since (Unix seconds), kind, mode, graph_on, temporal, rerank and consolidate. The last four are tuning controls. Leave them enabled in normal operation. context(query, budget, compress=True) returns text, excerpts, ids, tokens, budget, unit, review, abstained and trust. Pass the query positionally or as q. Use timeline(scope=None, session=None, limit=50, before=None) for up to 500 rows, network(limit=None) for graph data and search(q, scope='api') for a subtree. The packet includes reserved token cost and omissions with reasons. Read status(), history() and evidence(id). Mutations include remember(), checkpoint(), forget(), compact(), export() and transfer(path, trusted=True). Exceptions include ValueError for invalid content, OSError for file problems and sqlite3.Error for storage errors.

Treat `abstained` as a check for an empty selection beyond mandatory instructions. A packet may contain related material without an answer. Check that the cited record directly supports each claim.

### MCP via stdio

Set the command to the absolute installed executable. A sample host configuration follows. Change the two paths for your system.

```json
{
  "mcpServers": {
    "splicairn": {
      "command": "/opt/venv/bin/splicairn",
      "args": ["--root", "/work/dispatch", "mcp"]
    }
  }
}
```

Use `memory_timeline(scope, limit=10)` for a topic subtree, including obsolete revisions (1 to 25 rows). Use `ask_memory(query, limit=3)` for an answer quoted from memory with its sources (1 to 5 sentences; `answered` is false when memory holds no answer), `memory_search(query, limit=6)`, `project_context(query, budget=512, adaptive=False, compact=False, strict=False, scope="")`, and `evidence(id)`. Queries are 1–1000 characters. Limits are 1–20 and budgets 32–8192. Only append `--allow-checkpoint` for a client trusted to call `checkpoint(completed, pending)`. Resources include `splicairn://workspace/status` and `splicairn://workspace/evidence/{id}`. Server access includes history. Do not share a server across untrusted users. The automated test connects an MCP Python SDK client in a separate process, writes a checkpoint and recovers it via the Python API. See the [tested client matrix](clients.md) for host-specific evidence.

### Desktop bundle

The release includes `splicairn.mcpb` for MCPB 0.3 clients. It runs Python through `uv` on PATH. Install the CLI and index a reviewed project first. Select that absolute project directory when configuring the bundle. The client needs permission to run uv and download Python dependencies on first startup. It shares the default per-user state directory and exposes the four read tools only. The bundle includes the Python implementation. Model weights stay separate. The automated smoke test uses an unpacked bundle and an MCP SDK client. Desktop host installation flows vary.

### Container

The [public CPU image](https://github.com/Mustafa-elsherif/splicairn/pkgs/container/splicairn) targets Linux AMD64. Fetch the latest image and give it the local name used in the examples.

```sh
docker pull ghcr.io/mustafa-elsherif/splicairn:latest
docker tag ghcr.io/mustafa-elsherif/splicairn:latest splicairn
```

For a Linux CPU build, copy the verified release wheel into the repository root and run `docker build -t splicairn .`. The process runs as UID 10001. Use a **different named volume per project**, because the container sees every checkout at /project. Give the container read access only to the intended worktree. These examples use a POSIX shell.

```sh
docker run --rm -v dispatch-memory:/state splicairn models
docker run --rm --network none -v dispatch-memory:/state -v "$PWD:/project:ro" splicairn index
docker run --rm -i --network none -v dispatch-memory:/state -v "$PWD:/project:ro" splicairn mcp
```

### Review and transfer

After backing up a 0.2 store, run `splicairn status`. Use `splicairn index --rebuild` once to refresh old symbol metadata for import and rename analysis. Code IDs may change. Keep stored memories and check their anchors. For routine edits use incremental indexing.

```sh
splicairn context "worker retries" --mode adaptive --budget 384 --compact --strict
splicairn context "attempts" --scope api/retry
splicairn completion bash
```

When you know a topic, use `--scope`, the SDK keyword `scope="api/retry"`, or the MCP scope string. These narrow optional evidence to that topic and its children. Global mandatory rules still apply. Omit the option for broader questions. A topic filter can hide relevant neighboring decisions. It is a retrieval preference, never an authorization boundary.

The completion command prints a Bash definition for review. The Python call is `engine.context(query, 384, mode="adaptive", strict=True, compact=True)`. In the inspector compare the cited text, omitted evidence and review status before copying. These options are independent and off by default.

* Adaptive routing can short-circuit exact identifier search, use the standalone code encoder for code-only workloads, or select a more expensive path. It can miss targets that the default search finds, so compare before relying on it.
* Compact mode trims the working budget while reserving mandatory text. Review excerpts for lost dependencies. A budget too small for the rules must be raised.
* Strict mode withholds uncertain excerpts and keeps mandatory rules. It tests term support. It cannot verify truth, resolve every ambiguity or certify completeness. Review the sources before acting.
* Large lexical lookups focus on FTS matches, conflict checks and required rules. A pure graph neighbor or camel-case subword can drop out. Use full neural retrieval for broader recall.
* Python import resolution recognizes a subset of direct calls through explicit imports and aliases. A unique structural match can suggest a changed symbol name. Dynamic imports, runtime dispatch and refactorings that change the body can defeat these checks.

For protected transfers install the secure extra from the release checkout. Use new paths outside both projects in owner-only directories. Replace the paths with your own. Keep the key separate from the ciphertext and transfer it through an independent trusted channel.

```sh
python -m pip install ".[secure]"
splicairn keygen ../handoff.key
splicairn export ../handoff.bin --key-file ../handoff.key
```

In the destination checkout use `splicairn import ../handoff.bin --trust --key-file ../handoff.key` only after verifying the sender and content. A trusted key holder can introduce mandatory instructions. Keep protected backups of keys. A missing key cannot be recovered from state. See the [security model](../SECURITY.md).

### Transfer and disaster recovery

Same-root agents under the same OS user need no export. For a separate checkout export to a new file in a trusted directory outside the project, inspect its JSON, and run import there. The destination reissues IDs, rewrites references to earlier imported records, prefixes source names and assigns a fresh session. Anchored files must match byte for byte. Exports without a key are plaintext. A trusted import can add mandatory instructions.

SPLICAIRN_HOME defaults to ~/.splicairn, outside the project. Each canonical path has a SHA-256 subdirectory. SPLICAIRN_MODELS overrides the models subdirectory. To back up, stop all clients, then copy the entire state directory including SQLite sidecars to protected storage. To restore, stop clients and point SPLICAIRN_HOME to a separate verified backup tree, keeping the project at its original path. Run status before continuing. For a corrupt database, preserve the original and use a clean directory to reindex and import the last reviewed transfer. Code can be rebuilt from source. Lost notes cannot be reconstructed without a backup.

### Troubleshooting

* Empty results may indicate no index, stale files, filters, or a conflict. Inspect status and history. Re-run index or resume.
* A hash error calls for a fresh models run. The model loader fails closed on corrupted files. A missing model may use lexical fallback, measured conservatively in UTF-8 bytes.
* The first neural search builds and persists the embedding cache. Decrease workspace size if the 10,000-file or 100 MB corpus bound trips. A single input over 512,000 bytes is excluded.
* After an upgrade rerun status and index. Never open newer schema versions with an older executable. Uninstall using `python -m pip uninstall splicairn`. Data and model caches remain under your control.

## Data flow

```mermaid
flowchart LR
  A[Reviewed workspace] --> B[Tree-sitter + hashes]
  C[Curated session writes] --> D[(SQLite WAL)]
  B --> D
  D --> E{Validity and filters}
  E --> F[FTS5 BM25]
  E --> G[MiniLM + int8 cache]
  F --> H[Weighted reciprocal ranks]
  G --> H
  H --> I[Graph neighbors + age]
  I --> J[TinyBERT cross-encoder]
  J --> K[Rule reservation + span selection]
  K --> L[CLI / SDK / MCP / inspector]
```

The index handles Python, JavaScript, JSX, TypeScript, TSX, Go, Java, Rust and heading-aware Markdown. Import and symbol edges are syntax heuristics. Short names can collide. Direct Git HEAD, loose branch refs and packed refs provide commit provenance where available. Worktree indirection and semantic type resolution are outside this release. Reindexing compares file digests and reparses only changed files. Unambiguous identical symbol moves can attach moved_from provenance to a newly indexed chunk. A location change requires reviewing dependent memories.

Full ranking combines weighted reciprocal ranks (offset 8), cosine similarity, one-hop graph evidence, confidence and age with a bounded cross-encoder logit contribution. One vector per chunk is cached at int8 precision. Exact cosine scoring scans all eligible vectors, targeting modest workspaces. Batch size and sequence lengths are bounded. Graph edges and file validity are recomputed at read time. The inspector lists the newest 1,200 records, with a focused 20-node graph. Compression reserves active rules, filters near duplicates by term overlap, selects matching lines and sentences in source order, and checks the final serialized text against a WordPiece budget. Token counts can differ from a target agent's tokenizer.
