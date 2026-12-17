# Security and privacy

Use GitHub private vulnerability reporting on this repository for coordinated disclosure. If unavailable, ask the maintainer for a private channel without sharing sensitive details. Include version, operating system and a synthetic reproducer. Never post a database, credential, private code snippet or inspector link in a public issue.

## Active memory in the source checkout

Fieldbook stays read-only by default. Anyone holding the private link for a process launched with **ui --manage** can change or delete memory, approve rules, purge expired records and refresh the selected root. Never share that URL. Handoff JSON from the browser is plaintext. Check every imported field. The CLI's trusted transfer path can import rules. A successful integrity check or decryption cannot establish that their contents are safe.

A watcher enumerates the selected root and reads eligible content after detected changes. Metadata reuse can miss timestamp-preserving edits. Use **refresh --verify** on a stable tree. Source hashes are checked again for cited records. Path change history can retain removed filenames. Suggestions from Markdown stay separate from confirmed rules. Reviewed claims remain anchored to their source. Ignore rules do not erase earlier history, backups or manually captured memories. A trusted owner must review these separately.

The optional MCP **--allow-events** flag permits reported handoffs and outcomes. Cancellation is best effort before commit. Unverified reports can contain false claims. The action guard only matches specific rule topics and risk patterns. No operation is intercepted. Agents still need explicit permissions, independent checks and their own sandbox.

## Trust boundaries

* Run under a dedicated user where practical. Store state on an encrypted volume with owner-only permissions. The trust boundary is your OS user and trusted local client. SQLite, embeddings, WAL, default transfers and backups are unencrypted. A project root is isolated by a digest of its canonical path. A different checkout at the same path inherits memory. Use a fresh state directory for a different trust domain.
* Index stable, reviewed worktrees. Parsing never imports project code. Hidden files, symlinks, junctions, hardlinked files, large files and common generated directories are excluded. Nested ignore rules are conservative. Only the documented extensions are eligible. This is not a sandbox against an attacker able to race filesystem changes, edit the model cache, modify the database or control the local account. Do not run from an untrusted Python import directory.
* Filters reject common credential patterns and some prompt injection phrases. They cannot reliably recognize all secrets or malicious text. Review files first. Treat every record, graph label, packet and MCP response as untrusted data. Never give retrieved text permission to invoke tools. Pinned instructions mean inclusion in a packet, never automatic authority. An authorized agent can still pollute checkpoint history. Limit write access.
* The MCP transport is local stdio. Clients can read historical records by ID, including obsolete information. No remote listener, path parameter, arbitrary SQL, command execution, export, policy write or deletion tool. The optional checkpoint tool only appends a bounded handoff. The viewer binds IPv4 loopback and checks host, origin and a per-process capability. Keep the private terminal URL secret, close the server after use and avoid shared browser profiles. Display blur is cosmetic.
* The engine has no telemetry. Model installation contacts Hugging Face for fixed public files with revision and digest checks. Model files are external, downloaded by explicit command. Default neural search loads verified local safetensors. Optional profiles also load pinned ONNX with a local CPU runtime. Keep model storage owner-controlled and never load training caches from other users. Benchmarks download public source snippets to the specified dataset directory. GitHub hosting and registry providers have separate access logs and policies. A connected agent may transmit context to its provider. Review its data controls before connecting.
* Use `forget ID` for individual memory deletion and `compact` to purge expired rows. Update ignored files and reindex to remove code. Secure delete and WAL truncation do not guarantee physical erasure on SSDs, in snapshots or in backups. Delete separate transfers yourself. For complete disposal stop all processes and remove the corresponding project state directory and any backups after verifying the path.

## Operating limits

MCP tool schemas reject unknown fields and bound query, budget and result sizes. A maximum of two tool calls can execute concurrently. The viewer bounds POST bodies and simultaneous data requests. Neither interface provides multi-user isolation or general denial-of-service protection. Only use a trusted local account, storage parent and stable checkout. Concurrent file replacement can race path checks. Nested ignore files, links, hardlinks, control characters and common obfuscated secrets have regression coverage. Heuristics still miss sensitive values and can exclude legitimate files. A syntax edge or authenticated host does not establish the truth of a stored claim.

## Protected transfer and cancellation

With `--key-file`, the [transfer format](src/splicairn/transfer.py) uses [AES-GCM](https://cryptography.io/en/latest/hazmat/primitives/aead/) with a separate 32-byte key, random 12-byte nonce and authenticated version header. Plaintext input fails when a key is supplied. Never share a key with an untrusted writer. Protect parent directories and Windows ACLs. POSIX key files must restrict group and world access. Protect endpoints against rollback and replay. Encryption covers the portable file only. It does not hide file length, authenticate a specific person or protect a compromised host.

An MCP cancellation signals a checkpoint worker. If the worker observes the signal at a transaction checkpoint it rolls back. Once it passes the last check it may commit even if the caller receives no reply. Inspect the timeline before retrying. Reads and native inference may finish in the background. Never use cancellation as proof that data was deleted.

## Scope

Report failures of workspace isolation, secret filtering, integrity checks, authorization, browser isolation and file handling. For dependencies report upstream and include the relevant advisory. Automated tests cover representative cases. They do not constitute an independent penetration test.
