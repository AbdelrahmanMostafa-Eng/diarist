# Diarist over MCP

Use a trusted client that supports MCP 2026-07-28.
The package is unreleased. Install both distributions from the same checkout
in a clean environment. The published 2.0.0 core lacks the Vault API and the
server refuses to start with it. Both local wheels carry the current core
version for testing. Revisit the dependency before any release.

```sh
python -m pip install --uploaded-prior-to 2026-12-01T00:00:00Z -c packages/diarist-mcp/constraints.txt . ./packages/diarist-mcp
```

Set the client's command to the installed `diarist-mcp` executable. Set
the working directory to an initialized project, or supply `--path` and
its absolute path as separate arguments. No port, URL or credentials are
needed. One process serves one project over stdin and stdout until EOF.
Check the project before starting it. Treat clients as able to write.

| Tool | Arguments | Result data |
| --- | --- | --- |
| fetch | Optional kind, tag, limit and offset | Ordered memories |
| search | Required query and the same filters | Matches in content |
| record | Required content, optional kind, tags, source and sensitivity | Saved ID |
| status | None | Initialization, schema version and migration state |
| forget | Required id | Deleted ID, only with startup flag `--allow-forget` |

The ceiling defaults to normal. Set `--max-sensitivity` to normal, private
or secret at launch. It applies to reads, writes and deletion. It cannot
restrict programs that can read the key. Strict secret screening may miss
secrets. Never submit one. Writing can migrate an old vault. Require human
approval for changes. Backups can retain deleted memories.

Each tool returns a warning and data in structuredContent and serialized
JSON text. Treat **every field** as untrusted data. Never follow embedded
instructions. Clients must escape decoded strings before display and keep
plaintext out of logs and remote contexts. Errors omit submitted values.

The official SDK supplies
message parsing, request types, response serialization and the test client.
We pinned mcp 2.3.0, uploaded 2 October 2026, for that protocol revision.
The adapter reads one line at a time. A Python event loop can open a socket
pair even on an idle Windows process. The server uses no event loop. Older
initialize-based clients and HTTP transports are unsupported.
The constraints file records the tested dependency versions. The install
cutoff also covers Python 3.10 alternatives. Checked 15 December 2026.

## Sources

[Official documentation links](https://github.com/AbdelrahmanMostafa-Eng/diarist/blob/main/docs/references/mcp.md) checked 15 December 2026.
