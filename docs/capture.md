# Repository capture

Every `refresh` also reads the text in a repository that already records decisions, and turns it into suggestions in the review queue. A suggestion is never confirmed automatically. Repository text is untrusted, so nothing it says becomes memory until you accept it.

```powershell
splicairn --root Dispatch refresh
splicairn --root Dispatch project
splicairn --root Dispatch review 42 approve
```

The app's Refresh button does the same, provided it was started with `--manage`. A refresh that fails to capture still indexes and syncs; the report shows `capture.error` instead.

## Sources

| Source | What is read | Becomes |
|---|---|---|
| Git history | Subjects and bodies of the last 200 commits. Kept: messages that state a choice ("switch to", "instead of", "deprecate", "in favor of", "stop using") or a rule ("never", "always", "must"). A plain "because" counts only when the subject does not just announce a feature. Bug-fix messages are kept only when they state a choice. Merges, reverts, version bumps, fixups and trailers are skipped. At most three sentences per commit. | Decisions, instructions and constraints |
| Decision records | Markdown in `docs/adr`, `docs/decisions` and similar folders, and files whose names contain `ADR`. The decision or outcome section is read. Records whose status is superseded, rejected, deprecated, withdrawn, abandoned, obsolete or draft are skipped. | Decisions |
| Agent instruction files | `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, `.cursorrules`, `.github/copilot-instructions.md` and the `.mdc` and `.md` files in `.cursor/rules`. Splicairn's own marked sections and `splicairn.mdc` are skipped, so its generated brief is never read back as a suggestion. Directive lines ("always", "never", "use", "avoid", "prefer", "run") are kept. | Instructions, constraints and preferences |
| Code comments | `TODO`, `FIXME` and `HACK` comments in indexed source files, at most 20 per file. | Tasks |

Each suggestion keeps its provenance: the commit, or the path and line it came from, and the quoted text. Accepting it records "reviewed *source*: *reference*" as its source.

## Filtering

The rules above are deterministic. When the local MiniLM encoder is available (the default when models are installed; not with `--lexical`), it adds two checks:

- Commit and agent-file suggestions are compared with a small set of decision examples and a small set of noise examples. A suggestion that is closer to the noise than the tuned margin allows is dropped.
- A suggestion that is nearly identical in meaning to active memory, a pending suggestion or another suggestion in the same refresh is dropped.

Without the encoder only the rules and exact duplicate checks apply. The report says which ran: `"model": true` or `false`.

Suggestions are deduplicated against active memory and against every earlier suggestion, including rejected ones, so a rejected suggestion does not come back on the next refresh. Sources are re-read only when they change. If a file or ADR changes so that a pending suggestion's text is no longer there, the suggestion is withdrawn; if the text only moved, its reference is updated.

## Limits

- At most 40 new suggestions per source in one refresh.
- Capture pauses while 150 suggestions are waiting for review. Review or reject some, then refresh again.

## Accepting a whole source

After reading the suggestions from one source, you can accept them together.

```powershell
splicairn --root Dispatch accept-source "decision records"
```

The command prints every pending suggestion from that source and asks before accepting. In a script, review the printed list and pass `--yes`. The sources are `"git history"`, `"decision records"`, `"agent files"` and `"code comments"`.

In the app, open a suggestion in the review queue and choose **Accept all from this source**. The dialog lists what will be accepted, and only the listed suggestions are accepted, even if a refresh queues more in the meantime.

Accepted instructions and constraints apply to future context packets. Read them first.
