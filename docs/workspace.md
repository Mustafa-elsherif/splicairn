# Splicairn workspace

Install the wheel from the [latest release](https://github.com/Mustafa-elsherif/splicairn/releases/latest), then start from a trusted working directory. Keep the state directory separate from any indexed source. See [active memory](active.md) for optional offline variables.

```powershell
splicairn --lexical workspace --sample Dispatch --manage
```

Open the complete private link printed by the launcher. Stop it with Ctrl+C. The first run creates fictional Dispatch records in a new or empty sample directory. **Try Dispatch** opens that sample. Choose **Prepare context** or enter `retry policy` in Context Studio. Inspect the 30-second ceiling, the source of the correction and the privacy instruction.

## Authorize real work

```powershell
splicairn --lexical workspace . --manage
```

The command lists each folder and asks for confirmation before indexing. Without a terminal prompt pass `--yes` after reviewing the path, or use `--project DIR`. To pick folders from the browser instead:

```powershell
splicairn --lexical workspace --manage --project "D:\Projects\YourProject" --allow-picker
```

- Substitute a reviewed local root. Repeat `--project` or list several folders for up to 16 roots. Omit `--sample` to skip Dispatch. **Recent projects** uses last-opened dates within the currently authorized set. Reauthorize paths after a restart. Never choose a drive, home directory, network mount or an untrusted checkout.
- **Add local project** can request a native directory chooser if the launcher enables both management and the picker and a desktop with Tk is available. Select a directory in the OS prompt. The HTTP API accepts no registration path. On a headless system, use explicit launcher paths.
- Omit `--manage` for inspection. This disables application edits and indexing. Opening stores and caching retrieval data may still write locally. The original single-project `ui` command is available. Omit `--lexical` only with verified local weights for neural search and optional topic suggestions.
- Language and appearance are available in the header and Settings. Preferences are local to this browser origin. Arabic changes direction and interface labels. Authored data and code keep their original text. Arabic semantic retrieval quality has not been evaluated.

## From change to handoff

1. **Home → Indexing preview** shows eligible paths and sizes before you index. Preview applies scan boundaries and reads ignore configuration. It cannot detect every secret. Check exclusions first. Indexing reads eligible source and can store snippets locally. **Projects** includes a searchable inventory and likely entry points. Dependency names and filename conventions are clues, with source paths for review. Inspect individual connections in **Knowledge Graph**.
2. **Activity** shows recent changes and pending decisions. For example, a Markdown line `Decision[delivery]: Keep a retry log.` can produce a suggestion on refresh. Inspect its source before approving. A file alone cannot authorize a rule. Settings can poll the open project every 30 seconds in a visible, idle tab. Switching projects stops it. Use full verification to recheck content even if file metadata is unchanged.
3. **Memory** filters current and historical records. Inspect provenance, correct a decision or finish a task. Ctrl+K opens commands and project search. Use **Context Studio** to compile a specific task, narrow scope, inspect excluded evidence, change budgets or copy the result. Policy checks are advisory. Review citations before acting.
4. **Record outcome** on a packet and label evidence by topic. **Analytics** counts this project's own records, pending reviews, decisions affected by changes and session activity. Delete individual reports through Memory. The option under advanced planning or `plan "retry policy" --learning` uses eligible prior outcomes only for relevance ties. It is off by default.
5. **Sessions** saves a structured handoff. Export writes plaintext JSON. Import fills a review form. Save only after checking every field. **Resume last session** opens the last handoff or checkpoint. Prepare fresh context and reconcile it with today's rules. **Agents** generates local configuration and can test server discovery. From a terminal, `splicairn connect claude-code --print` prints the same kind of entry. See [connection limits](clients.md).

The static bilingual [demo](demo/index.html) uses a fixed fictional snapshot and simplified matching. It cannot access projects, save real memory or diagnose a client. Serve the docs directory over local HTTP to try it. For inventory caps, expiration, SDK calls and troubleshooting see [active memory](active.md) and [security](../SECURITY.md).
