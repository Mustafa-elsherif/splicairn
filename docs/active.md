# Active project memory · source preview

For multiple projects and Arabic or English onboarding see the [workspace guide](workspace.md). The Phase 4 commands run from this checkout. The published 0.3.0 wheel predates them. Use an existing Python 3.11+ environment with the [project dependencies](../pyproject.toml) available, or an operator-provided offline environment. Point PYTHONPATH at this checkout's absolute src directory. Run from a trusted working directory. On PowerShell, for example, start at the repository root.

```powershell
$env:PYTHONPATH = (Resolve-Path .\src).Path
$env:HF_HUB_OFFLINE = $env:TRANSFORMERS_OFFLINE = $env:HF_DATASETS_OFFLINE = "1"
$env:PIP_NO_INDEX = $env:UV_OFFLINE = "1"
python -m splicairn --root Dispatch sample
python -m splicairn --root Dispatch --lexical refresh
python -m splicairn --root Dispatch --lexical plan "retry policy"
python -m splicairn --root Dispatch --lexical ui --manage --no-browser
```

Use an empty folder for the fictional Dispatch sample. For a real project skip sample and substitute the approved project directory. Open the complete private URL printed in the terminal. Stop with Ctrl+C. The launcher binds to 127.0.0.1. Set a different port with `ui --port 7870` for a second project. Without `--manage`, the viewer cannot approve, edit, refresh or delete records. Retrieval may still cache vectors.

## A daily loop

1. **Refresh.** In Projects and Activity, review the inventory, changed files and suggestions. For continuous updates run `python -m splicairn --root Dispatch watch --interval 10` separately. Stop with Ctrl+C. A watcher polls only its selected root. Use Refresh on Home to resync the view.
2. **Decide.** Add a Markdown line such as `Decision[delivery/window]: Ship on weekdays.` and refresh. Inspect the path, line and body before approving. In the CLI use `project`, then `review ID approve` or `review ID reject`. Existing source chunks are searchable as untrusted code. A suggestion cannot create an instruction on its own.
3. **Plan.** Enter a task in Context Studio. With Dispatch, try “retry policy” and inspect the cited decision, its source and the global privacy rule. Review exclusions by ID. Use an explicit scope only after verifying its meaning. Try “retry policy pricing” with strict withholding to see what is missing.
4. **Check.** Record a constraint with topic `deny/install/requests` and body “Use the standard library”. Run `guard install requests` or check the proposed operation in Context Studio. Inspect the matched rule before editing. The guard is advisory.
5. **Close or hand off.** Create a task in Memory, then open its details and finish it or run `finish ID "Verified retry behavior"`. Closing a task supersedes it and adds a linked completion in one transaction. Handoff saves the current objective, completed work, pending items, decisions, files, tests, failures, constraints and next step. A different session can run `latest`. Check the report against current files and rules.
6. **Report.** Compile a packet, then choose Record outcome. Supply the actual outcome and test observations. Mark used, unnecessary or incorrect IDs from the selection. Feedback remains local. The separate learning option can reorder relevance ties for that plan. See [feedback controls](phase45.md).

Global options such as `--root`, `--session`, `--lexical` and `--pretty` precede the command. The shorter commands above follow `python -m splicairn --root Dispatch`. CLI events accept JSON on standard input. Use `handoff --ttl 86400` for one day and `latest --from-session NAME` to select an originating session.

```json
{"objective":"Check retries","completed":"Read ADR-07","pending":"Run tests","decisions":"retry policy","files":"backoff.py","tests":"Pending","failures":"None known","constraints":"Keep delivery IDs stable","next":"Check the cap"}
```

An outcome has string fields `task, outcome, tests, missing, conflicts, corrections` and arrays of local integer IDs `selected, used, unnecessary, incorrect`. Use success, partial or failed. Write “none” for empty text fields and use empty arrays when appropriate. Both event types have a total encoded limit of 8,000 characters and 1,000 per field. The browser limits the entire request to under 8 KiB.

## How planning works

```text
reviewed project root → bounded walk → changed files → parsers + inventory
                                        Markdown → review queue → approval
owner writes + approved claims → project SQLite, FTS, links, revision history
task → candidates → status and conflict checks → global rules → intact citations
human review → advisory action check → explicit handoff → optional outcome
```

The planner is an additional path alongside existing lexical, dense, hybrid, reranked and [focused](focus.md) retrieval. It ranks up to 81 lexical hits plus up to 81 scoped rows, validates related competing claims, and warns when the candidate window is limited. A single fully named live topic can narrow claims. Competing named topics and historical questions withhold optional records. Unscoped broad matches carry a warning. A code request favors matching symbols. Up to six optional records fit after mandatory instructions and constraints. Budget omissions, unresolved records and unsupported terms remain inspectable. Listed exclusions cover the inspected window only.

Use `plan QUERY --scope TOPIC --budget 512 --bytes 2048` to bound packet text. An explicit scope restricts optional topic matches, including code. Global rules always apply. With verified MiniLM assets the first limit counts tokenizer units. In lexical mode or without the tokenizer both limits count UTF-8 bytes. Metadata, copied warnings and JSON framing cost extra. No excerpts are shortened. Stale or conflicting mandatory rules and insufficient rule budgets stop compilation. Use `plan QUERY --strict` to withhold optional evidence on warnings or when no single included row covers the task terms. Lexical coverage cannot prove answerability. Read the evidence.

For paraphrases, run `topics QUERY` without `--lexical` using already verified local MiniLM and TinyBERT files. It compares at most 128 recent active claim candidates and suggests up to three topics. Cosine similarity is a ranking signal. It never confirms a policy or changes the plan automatically. Context Studio lets you choose a suggestion and recompile. If weights are unavailable, use lexical planning and explicit scope.

## Boundaries and migration

- Existing v2 stores work in place. First active refresh adds inventory, changes and suggestions tables. Keep a private backup with all clients stopped before migration. Older clients may omit new constraint kinds. Use this checkout for every client sharing active state.
- The walker enumerates directory metadata and reads nested ignore rules at each pass. It reuses file identity, size and timestamps for unchanged sources. Use `refresh --verify` after timestamp-preserving copies. This checks all hashes. The legacy `index` covers code and Markdown only and can drop manifest inventory until the next refresh. Use `index --rebuild` after parser changes, then refresh.
- Active refresh adds pyproject.toml, package.json, requirements.txt, Cargo.toml, go.mod, tsconfig.json, pytest.ini and ruff.toml. Manifest extraction reads common direct dependency names only. Test paths and top-level areas are heuristics. Conventions include AGENTS.md, CONTRIBUTING.md and SECURITY.md. Supported suggestion tags are decision, requirement, task, preference, constraint, question, architecture and instruction. Only the first 32 matching lines per Markdown file are considered. The scanner does not interpret Markdown semantics.
- Limits include 512,000 bytes per source, 100 MB per scan, 10,000 eligible files and 200,000 directory entries. Hidden files, linked files, nested repositories, sensitive names, common build directories and ignored paths are excluded. Review the root before enabling a watcher. The last 500 path changes are local. The workspace shows 30 recent changes, 50 pending suggestions and up to 500 inventory paths. Memory shows the newest 1,200 records and suppresses inferred symbol edges on partial graphs.
- Set SPLICAIRN_HOME to a private directory outside all indexed roots. The state key is the canonical root path. A replacement checkout at that path inherits the store. Use `doctor` for local model and storage diagnostics, `timeline` for older revisions, `remember KIND TOPIC BODY --correct ID` for same-topic corrections, `forget ID` for an individual memory and `compact` for expired records. Tasks default to seven days. Workspace retention defaults apply to new entries in that tab. Deletion does not erase source files, backups or other records that quote the content.
- Sessions exports one plaintext handoff. Import only fills a form until explicitly saved. Full CLI transfers require inspection and explicit trust. Outcome IDs are project-local and excluded from transfer. See [security](../SECURITY.md) and [client setup](clients.md).

## Python SDK

```python
from splicairn import Engine
from splicairn.project import overview
from splicairn.planner import plan_task
from splicairn.continuity import guard, latest, ranking_preview

project = Engine("Dispatch", session="review", models=None)
project.index(active=True)
print(overview(project)["recent"])
packet = plan_task(project, "retry policy", budget=1024, strict=True)
print(packet["text"], packet["warnings"])
print(guard(project, "write", "backoff.py"))
print(latest(project))
optional = [c["id"] for c in packet["citations"] if not c["mandatory"]]
print(ranking_preview(project, packet["query"], optional))
```

Guard rules use exact topic conventions. Use constraint or instruction topics `deny/OPERATION/TARGET`, `deny/OPERATION/*` or `allow/path/PREFIX`. Examples include `deny/import/ui/internal` and `allow/path/src`. Operations are read, write, delete, install, import, run, publish and decision. A decision target selects a topic and flags obsolete versions. The check uses string matching and relative prefixes. It cannot resolve aliases, analyze arbitrary code, enforce architectural boundaries, or intercept another program's filesystem operations.

The preview uses smoothed counts of successful uses against incorrect or unnecessary evidence in up to 500 recent local reports sharing a task term. It can be biased or poisoned. No learned default was promoted. See [executable editing results](active-evaluation.md).
