# Connect a coding agent

Run `splicairn --root /work/dispatch index` before connecting and after changing source files. Substitute an absolute reviewed checkout and the full path to your installed executable. Follow the [stdio example](guide.md#mcp-via-stdio). Keep a separate configuration per workspace. Do not add server settings from untrusted repositories. A connected host can read history, including obsolete content.

## Workspace integration center

In [Agents](workspace.md), choose a host and review the generated snippet. Codex uses TOML, VS Code uses a servers object and generic clients get an mcpServers object. Verify the schema with your installed host before using it. The command and arguments are local and per project. Only enable event or checkpoint writes for trusted integrations. No host configuration is edited.

Available means a command name was found on PATH. Untested means no host verification was made. A successful server test verifies initialization and tool discovery via the local MCP SDK. Blocked means that probe failed. None of these establishes a live session, host configuration or host compatibility.

## Generate a project configuration

Run from the reviewed project folder:

```sh
splicairn connect claude-code --print
splicairn connect claude-code --write
```

| Client | Project file written by `--write` |
|---|---|
| claude-code | `.mcp.json` |
| codex | `.codex/config.toml` |
| cursor | `.cursor/mcp.json` |
| vscode | `.vscode/mcp.json` (`servers` with type `stdio`) |
| gemini | `.gemini/settings.json` |
| generic | `splicairn.mcp.json` |

`--print` is the default and changes nothing. `--write` merges a `splicairn` entry into the project file and keeps other servers. `--write PATH` chooses another file inside the project root. It refuses paths outside the root and user-level configuration such as `~/.claude.json`, `~/.codex` or the editor settings folders. An existing Codex `splicairn` table is left alone with an error. Add `--lexical` before `connect` to start the server without neural models. `--allow-events` and `--allow-checkpoint` add the write switches described below.

The entry runs the current Python interpreter with `-P -m splicairn --root ROOT mcp`. It sets PYTHONPATH to the installed package and the offline model flags, and copies SPLICAIRN_HOME and SPLICAIRN_MODELS when they are set. The snippet therefore contains local absolute paths. Review it before sharing or committing it. Automated tests check the generated file format only. Confirm that your host version accepts it.

Run refresh locally first. ask_memory answers a question with sentences quoted verbatim from memory, each with its record id and source, and reports when memory holds no answer. Use latest_handoff, task_plan, evidence and action_guard for a review loop. strict=true on task_plan retains only mandatory rules when the packet needs review. In neural mode suggest_topics can propose possible scopes. An MCP check cannot intercept arbitrary actions.

Add --allow-events after mcp only for a trusted client that should append explicit handoffs or outcomes using record_event. Its record argument is a JSON string [in the documented format](active.md). The older --allow-checkpoint flag is separate. Neither switch exposes policy approval, indexing, deletion or arbitrary file reads. A host can still read previously indexed content and influence future handoffs. Configure the host to keep data local.

The Python MCP SDK exercised the new planning and handoff tools over real stdio on Windows. External agent hosts remain pending verification for these tools. The earlier results below describe their respective older interfaces.

## Project brief

Some agents read instruction files but have no hooks. The project brief gives them the same starting context. It is a short summary in eight sections: purpose, structure, conventions, active rules, current decisions, open tasks, recent changes and known pitfalls. Lines drawn from a file, a memory or a commit cite it, for example `README.md`, `#12` or `commit 3f2a9c1`. The brief is built from the code index, confirmed memory and local git history. Building it makes no network calls.

```bash
splicairn brief                              # print the brief
splicairn brief status                       # each file's state
splicairn brief sync --target agents         # preview the diff, then confirm
splicairn brief sync --target agents --target cursor --yes
splicairn brief sync --target agents --remove
```

| Target | File | Read by |
|---|---|---|
| `claude` | `CLAUDE.md` | Claude Code |
| `agents` | `AGENTS.md` | Codex and other agents that read AGENTS.md |
| `cursor` | `.cursor/rules/splicairn.mdc` | Cursor, as an always-applied rule |
| `copilot` | `.github/copilot-instructions.md` | GitHub Copilot |
| `gemini` | `GEMINI.md` | Gemini CLI |

Each target is opt-in. Splicairn writes the brief between `<!-- splicairn:begin -->` and `<!-- splicairn:end -->`. It never changes text outside those markers. Before writing, `sync` prints each file and its diff and asks for confirmation. `--yes` skips the question. Without `--target`, sync uses the files synced before. A second sync with an unchanged brief leaves the files byte-identical. Splicairn keeps the file's encoding as it is, including a byte order mark and CRLF line endings. `--remove` takes out the marked block. A file that held only the brief is deleted.

Once a target is synced, each `SessionEnd` from `autopilot` and each `refresh` rewrites its block. `splicairn brief status` reports each target as `synced`, `stale`, `missing`, `damaged` or `off`. A file is `damaged` when its markers are unbalanced or out of order, or when it is not UTF-8. Splicairn leaves a damaged file alone until you fix the markers. It also refuses targets that are symbolic links or that resolve outside the project.

Generated lines can be changed without editing the agent files:

```bash
splicairn brief --json                       # every line with its key
splicairn brief pin <key>                    # list the line first, outside the section limit
splicairn brief hide <key>                   # leave the line out
splicairn brief edit <key> "Use the retry helper in relay/retry.py"
splicairn brief add conventions "Tests run with pytest -q"
splicairn brief reset <key>                  # restore the generated line
```

The **Brief** view in the app shows the same lines with their sources and each file's state, and previews the diff. Editing lines and writing files there needs `splicairn ui --manage`.

## Evidence from Windows

The following checks used an isolated Dispatch project and lexical retrieval. Host registration, connection, tool execution and answer quality are different checks.

| Host | Configuration | Observed |
|---|---|---|
| [Codex](https://developers.openai.com/codex/mcp/) 0.177.1 | Add a stdio server with the executable and args below | The app server discovered five tools with checkpoint access enabled. A context query returned the correction. A strict query withheld a missing price in the 0.3 check. A topic filter excluded the unrelated policy while keeping the global privacy rule. An appended checkpoint was recovered through the SDK. In the 0.4 check, a trusted project listed the `.codex/config.toml` from `connect codex --write` as enabled. That listing did not start the server. |
| Codex with `AGENTS.md`, 0.177.1 | Project `AGENTS.md` from `brief sync --target agents` | Verified in a disposable Dispatch project with no hooks or MCP server. Asked for the retry policy and what must not be logged, Codex answered from the brief without reading any file, including the payload logging rule that exists only in memory. With the block removed, it searched the code and reported no project logging rule. |
| [Claude Code](https://code.claude.com/docs/en/mcp) 2.1.352 | Project `.mcp.json` from `connect claude-code --write` | After approval in a disposable project, the server list reported connected. Tool use through Claude remains untested. |
| [Claude Code hooks](https://code.claude.com/docs/en/hooks) 2.1.352 | Project `.claude/settings.local.json` from `autopilot claude-code` | Verified in a disposable Dispatch project with no MCP server configured. Asked for the retry policy and the logging rule, Claude answered from the injected packet and cited the 30-second ceiling and the payload logging rule. A decision stated in a later session appeared in the review queue as pending. An editing session wrote a checkpoint naming the changed file. |
| [VS Code](https://code.visualstudio.com/docs/copilot/customization/mcp-servers) 1.150.0 | Use `servers` with type `stdio` in a trusted profile | Registration in an isolated profile succeeded. Copilot chat was not exercised. |
| [Gemini CLI](https://geminicli.com/docs/tools/mcp-server/) 0.70.0 | Use `mcpServers` in settings | Recognized but disabled in the untrusted folder. No tool execution. |
| [Cursor](https://cursor.com/docs/context/mcp) | Configure `mcpServers` | Documented configuration only |
| [Copilot CLI](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-mcp-servers) | Configure a local MCP server | Documented configuration only |
| MCP Python SDK | Launch a child process through stdio | [Protocol tests](../tests/test_protocol.py) cover resources, invalid inputs, timeline, read-only and checkpoint sessions. |

For a Codex profile use a configuration like this. On Windows use absolute Windows paths, with single-quoted TOML strings for literal backslashes.

```toml
[mcp_servers.splicairn]
command = "/absolute/venv/bin/splicairn"
args = ["--root", "/work/dispatch", "mcp"]
```

1. Request `project_context` for `retry policy`. Check the returned IDs with `evidence`.
2. Use `memory_timeline` with scope `retry policy` to see how the policy changed. Never treat history as current instructions.
3. If a trusted host needs to leave notes, append `--allow-checkpoint` after `mcp`. The next session can search for pending work. Use `resume` in the CLI to refresh after edits.

The server runs over local stdio. Two tool operations can run at once. Cancelling the request stops the wait. Work already running in a worker thread retains its slot until it finishes and a write may still commit. Check history before retrying. There is no shared remote transport or client-controlled workspace path.

## TypeScript handoff

A [Node example](https://github.com/Mustafa-elsherif/splicairn/tree/main/examples) calls the Python CLI through a typed adapter. It recovers a scoped decision, withholds an unsupported detail and reads a checkpoint appended by a second session. This local adapter starts Python on every call. Prefer a persistent MCP connection when model startup matters.

## Distribution

See [the distribution guide](distribution.md) for the MCP Registry listing, container image and release assets.

## Choosing a tool

[Mem0](https://docs.mem0.ai/core-concepts/memory-operations/search) provides memory search with filters. [Letta](https://docs.letta.com/guides/agents/memory-blocks/) exposes agent memory blocks. [Zep](https://help.getzep.com/graphiti/graphiti/overview) and [Graphiti](https://github.com/getzep/graphiti) describe evolving temporal context graphs. [Serena](https://github.com/oraios/serena) provides language-aware symbol tools. Their units of retrieval and runtime assumptions differ.

Splicairn focuses on one local checkout. A decision can become ineligible when its anchored file changes. A packet accounts for required instructions and explains omissions. The graph shows syntax candidates and explicit corrections. It cannot infer arbitrary world facts or replace a language server.
