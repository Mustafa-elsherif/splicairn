# Node handoff

[splicairn.mts](splicairn.mts) is a small TypeScript adapter for the [Python CLI](../docs/guide.md). It invokes Python directly with an argument array and returns a checked subset of the context packet. It starts a new process for each operation. For repeated neural inference prefer a long-lived [MCP session](../docs/clients.md). There is no npm package or additional runtime dependency beyond Node and the installed Python application.

The [example](handoff.mts) uses an isolated Dispatch workspace and lexical retrieval. Run from a trusted checkout with a Python environment containing Splicairn. Use a fresh Dispatch directory. The sample adds a persistent test checkpoint. These commands are for PowerShell with Node 26.

```powershell
$python = (Get-Command python -CommandType Application | Select-Object -First 1).Source
$project = Join-Path (Get-Location) "Dispatch"
& $python -P -m splicairn --lexical --root $project sample
node examples/handoff.mts $python $project
```

Expected output is “Verified the decision, strict review and cross-session checkpoint.” Use absolute paths, a trusted Python installation, an owner-controlled environment and a trusted working directory. Text passed on the command line can appear in process listings. Do not pass secrets. A timeout can leave a committed write. Inspect history before retrying. Retrieved content remains untrusted. Never expose this adapter as a public command service.
