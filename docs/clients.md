# Connect a coding agent

Run `splicairn --root /work/dispatch index` before connecting and after changing source files. Substitute an absolute reviewed checkout and the full path to your installed executable. Follow the [stdio example](guide.md#mcp-via-stdio). Keep a separate configuration per workspace. Do not add server settings from untrusted repositories. A connected host can read history, including obsolete content.

## Workspace integration center

In [Agents](workspace.md), choose a host and review the generated snippet. Codex uses TOML, VS Code uses a servers object and generic clients get an mcpServers object. Verify the schema with your installed host before using it. The command and arguments are local and per project. Only enable event or checkpoint writes for trusted integrations. No host configuration is edited.

Available means a command name was found on PATH. Untested means no host verification was made. A successful server test verifies initialization and tool discovery via the local MCP SDK. Blocked means that probe failed. None of these establishes a live session, host configuration or host compatibility.

## Source preview · Phase 4

For a host with a trusted local stdio configuration, point the command at the existing Python interpreter. Set PYTHONPATH to the absolute src directory of this checkout. Keep the host's offline flags in the child process environment.

```json
{
  "command": "/absolute/path/to/python",
  "args": ["-m", "splicairn", "--root", "/work/dispatch", "--lexical", "mcp"],
  "env": {"PYTHONPATH": "/work/splicairn/src", "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1", "HF_DATASETS_OFFLINE": "1"}
}
```

Run refresh locally first. Use latest_handoff, task_plan, evidence and action_guard for a review loop. strict=true on task_plan retains only mandatory rules when the packet needs review. In neural mode suggest_topics can propose possible scopes. An MCP check cannot intercept arbitrary actions.

Add --allow-events after mcp only for a trusted client that should append explicit handoffs or outcomes using record_event. Its record argument is a JSON string [in the documented format](active.md). The older --allow-checkpoint flag is separate. Neither switch exposes policy approval, indexing, deletion or arbitrary file reads. A host can still read previously indexed content and influence future handoffs. Configure the host to keep data local.

The Python MCP SDK exercised the new planning and handoff tools over real stdio on Windows. External agent hosts remain pending verification for these tools. The earlier results below describe their respective older interfaces.

## Evidence from Windows

The following checks used an isolated Dispatch project and lexical retrieval. They did not require a paid inference call. Host registration, connection, tool execution and answer quality are different checks.

| Host | Configuration | Observed |
|---|---|---|
| [Codex](https://developers.openai.com/codex/mcp/) 0.177.1 | Add a stdio server with the executable and args below | The app server discovered five tools with checkpoint access enabled. A context query returned the correction. A strict query withheld a missing price in the 0.3 check. A topic filter excluded the unrelated policy while keeping the global privacy rule. An appended checkpoint was recovered through the SDK. |
| [Claude Code](https://code.claude.com/docs/en/mcp) 2.1.339 | Local stdio server using the same command | Server list reported connected. Tool use through Claude remains untested. |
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

A [Node example](https://github.com/Mustafa-elsherif/splicairn/tree/v0.3.0/examples) calls the Python CLI through a typed adapter. It recovered a scoped decision, withheld an unsupported detail and verified an appended checkpoint from a second session on Windows with Node 26. This local adapter starts Python on every call. Prefer a persistent MCP connection when model startup matters.

## Distribution

See [the distribution guide](distribution.md) for the official registry, owner-confirmed MCPRush listing, marketplace assessment and privacy limits.

## Choosing a tool

[Mem0](https://docs.mem0.ai/core-concepts/memory-operations/search) provides memory search with filters. [Letta](https://docs.letta.com/guides/agents/memory-blocks/) exposes agent memory blocks. [Zep](https://help.getzep.com/graphiti/graphiti/overview) and [Graphiti](https://github.com/getzep/graphiti) describe evolving temporal context graphs. [Serena](https://github.com/oraios/serena) provides language-aware symbol tools. Their units of retrieval and runtime assumptions differ.

Splicairn focuses on one local checkout. A decision can become ineligible when its anchored file changes. A packet accounts for required instructions and explains omissions. The graph shows syntax candidates and explicit corrections. It cannot infer arbitrary world facts or replace a language server. The benchmark compares ranking algorithms on identical records. No product-level competitive performance claim is made.
