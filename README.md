<h1 align="center">Diarist</h1>

<p align="center"><strong>Encrypted, local memory for AI agents.</strong><br>
Record a decision once. Every future agent session starts from it.</p>

<p align="center">
  <a href="https://github.com/AbdelrahmanMostafa-Eng/diarist/actions/workflows/ci.yml"><img src="https://github.com/AbdelrahmanMostafa-Eng/diarist/actions/workflows/ci.yml/badge.svg" alt="CI status"></a>
  <a href="https://pypi.org/project/diarist/"><img src="https://img.shields.io/pypi/v/diarist" alt="PyPI version"></a>
  <a href="https://pypi.org/project/diarist/"><img src="https://img.shields.io/pypi/pyversions/diarist" alt="Supported Python versions"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue" alt="MIT license"></a>
</p>

<p align="center">
  <a href="https://diarist-agents.vercel.app">Website</a> ·
  <a href="docs/quickstart.md">Quick start</a> ·
  <a href="docs/cli-reference.md">CLI reference</a> ·
  <a href="docs/security-model.md">Security model</a> ·
  <a href="CHANGELOG.md">Changelog</a>
</p>

AI coding agents forget everything between sessions. Diarist gives each
project a memory: decisions, facts, constraints, to-dos and notes, kept in an
encrypted SQLite database inside the project (`.diarist/`). Agents write with
`diarist record` and read the state back with `diarist fetch` or
`diarist recall`. There is no server, no account and no network access, and
it works the same on Linux, macOS and Windows.

- **Private by default.** Every memory is encrypted; the vault ignores itself
  in Git and is readable only by your user account.
- **Works with any agent.** Claude Code, Codex, Cursor, Copilot, Gemini CLI,
  Cline, Aider, Zed and Junie read it through their project instructions, and
  Claude Code can load it automatically at every session start.
- **Readable by people, too.** Export a self-contained page that anyone can
  open in a browser, with search and filters, no terminal needed.
- **Hard to break.** Every command takes a lock, writes are crash-safe,
  backups are verified before they are trusted, and 1.0.0 vaults keep working.

## Install

| You have | Run |
| --- | --- |
| Linux or macOS, no Python needed | `curl -fsSL https://diarist-agents.vercel.app/install.sh \| sh` |
| Windows, no Python needed | `irm https://diarist-agents.vercel.app/install.ps1 \| iex` |
| Python 3.10+ and [pipx](https://pipx.pypa.io/) | `pipx install diarist` |
| [uv](https://docs.astral.sh/uv/) | `uvx diarist --help` |
| Node.js and pipx | `npx diarist --help` |

The standalone executables ship with each GitHub release from 2.2.0. The
install scripts verify them against the release's `SHA256SUMS` and change
nothing if the check fails. See the [install guide](docs/quickstart.md#install)
for versions, folders, manual downloads, virtual environments and containers.

## Sixty seconds

```bash
cd your-project
diarist init . --name "Checkout Service"
diarist record "Use SQLite for the local memory store" --kind decision --tag storage
diarist record "Never log card numbers" --kind constraint --sensitivity private
diarist fetch . --pretty                          # the whole state as JSON
diarist recall                                    # agent-ready context
diarist export ~/memories.html --format html      # browse it in any browser
diarist agent-setup --agent claude --write        # tell your agent to use it
```

To have Claude Code read the memories at the start of every session, add one
[SessionStart hook](docs/agents.md#automatic-recall) that runs
`diarist recall --hook claude-code`.

## Commands

| Command | Does |
| --- | --- |
| `diarist init [PATH] [--name NAME]` | Create a vault in `PATH/.diarist` (key, database, lock, `.gitignore`). |
| `diarist record [CONTENT] [--stdin \| --file FILE] [--kind KIND] [--tag TAG]... [--source SOURCE] [--sensitivity LEVEL] [--strict-secrets] [--path PATH]` | Encrypt and store one memory. Use `--stdin` or `--file` for sensitive text. |
| `diarist fetch [PATH] [--kind KIND] [--tag TAG] [--limit N] [--offset N] [--max-sensitivity LEVEL] [--format FORMAT] [--pretty]` | Print the project and matching memories, newest first. See [output formats](docs/memory-schema.md#output-formats). |
| `diarist recall [PATH] [--max-sensitivity LEVEL] [--limit N] [--hook claude-code]` | Print recent memories with trust guidance for a new agent session. |
| `diarist list`, `show ID`, `search QUERY` | Browse metadata, read one memory, or search decrypted content locally. |
| `diarist export FILE --format json\|markdown\|html` | Write decrypted memories to transfer (JSON) or to read (Markdown, or an offline HTML page). |
| `diarist import FILE` | Add the memories from a JSON export, after an automatic backup. |
| `diarist status [PATH]` | Report vault state without decrypting anything. |
| `diarist verify [PATH] [--repair]` | Check the key, the database, every memory and the search index; `--repair` also finishes interrupted operations, migrates, rebuilds the index and restricts permissions. |
| `diarist doctor [PATH] [--json]` | Inspect the environment and vault without decrypting. |
| `diarist backup ARCHIVE [--path PATH] [--force]` | Write a verified ZIP backup. It contains the key. |
| `diarist restore ARCHIVE [--path PATH] [--force]` | Verify an archive completely, then install it. |
| `diarist rotate-key [PATH]` | Re-encrypt every memory under a new key. |
| `diarist forget ID [--path PATH]` | Permanently delete one memory. |
| `diarist agent-setup [--agent AGENT] [--write \| --remove]`, `prompt` | Preview, add or remove the Diarist section in an agent's project instructions, or print it. |
| `diarist completion SHELL` | Print a shell completion script. |
| `diarist migrate [PATH]`, `migrate-name [PATH]` | Upgrade a vault made by 1.0.0, or move `.agentvault` to `.diarist`. |

Successful commands exit 0. List, show, search, recall and `fetch --format markdown` print labeled data. Doctor prints findings and accepts `--json`. Completion prints a shell script. Prompt prints text. Other commands print JSON. Failures print one
`diarist: error: ...` line and exit 1 (2 for malformed usage, 130 for
Ctrl+C), never a traceback, key or plaintext. The full reference is
[docs/cli-reference.md](docs/cli-reference.md), generated from the parser.
The same features are available from Python through the typed
[Vault API](docs/api.md) and to MCP clients through the separate
[stdio adapter](docs/mcp.md).

## What it protects, and what it does not

Memories are encrypted with Fernet (AES-128-CBC with HMAC-SHA-256) under a key
derived from a random 256-bit master key; kind and tag filters use keyed
HMAC tokens under a separate derived key. The vault directory ignores itself in
Git, files are restricted to their owner, and every command takes a lock so
concurrent agents cannot corrupt the vault.

**The key is stored next to the database**, in `.diarist/context.key`.
Encryption protects the database when it leaves the project without the key;
it does not protect against anyone or anything that can read the whole
`.diarist` directory, including programs running as you. Ids, timestamps,
memory sizes, the project name and path, and which memories share a kind or tag
are readable without the key. Backups contain the key. Read the full
[security model](docs/security-model.md) before trusting the vault with secrets.

## Upgrading from Agent-Vault

Stop the 1.x clients that share the project and install Diarist for each client.
Use a fresh Python environment, or uninstall the old `agent-vault-cli`
distribution before installing Diarist in the same environment. Both
distributions supply the `agent-vault` executable.
Run `diarist verify PATH`, then `diarist migrate-name PATH`. The command verifies
the complete vault, moves the directory and verifies it again. You can repeat
it after an interruption. If both names exist, keep both and verify them in
separate project directories before choosing one. Existing 1.x backup archives
can be restored directly with `diarist restore ARCHIVE --path NEW_PROJECT`.

While only `.agentvault` exists, Diarist opens it in place. The `agent-vault`
command remains a deprecated alias in 2.x. Its warning goes to standard error.
`DIARIST_LOCK_TIMEOUT` and `DIARIST_DEBUG` each take precedence over their
`AGENT_VAULT_*` equivalents, including when set to an empty string.

### Database upgrades from 1.0.0

Diarist opens vaults and backups made by 1.0.0. Reading a 1.0.0 vault does not
upgrade it or change its memories; `diarist migrate`, or the first `record`, `rotate-key` or
`verify --repair`, upgrades it to the new internal format after writing a verified backup to `.diarist/backups/`.
Agent-Vault 1.0.0 cannot open an upgraded vault, so upgrade every agent that
shares it. Leftovers from interrupted 1.0.0 commands are recovered
automatically or with `diarist verify --repair`, except the working folder
of an interrupted 1.0.0 backup (`agent-vault-backup-*`, beside the archive),
which `backup` reports for you to delete. See [Recovery](docs/recovery.md) and
the [changelog](CHANGELOG.md).

1.0.0 did not stop Git from committing `.agentvault/`. Check with
`git log --all --oneline -- .agentvault .diarist`; if anything is listed, follow
[If your vault was ever committed to Git](docs/security-model.md#if-your-vault-was-ever-committed-to-git).
Rotating the key does not protect memories that were already committed.

## Documentation

- [Quick start](docs/quickstart.md)
- [CLI reference](docs/cli-reference.md)
- [JSON schema](docs/memory-schema.md)
- [Python API](docs/api.md)
- [Inspect and transfer memories](docs/transfer.md)
- [Safety controls](docs/safety.md)
- [Agent setup](docs/agents.md)
- [Backup and restore](docs/backup-and-restore.md)
- [Recovery](docs/recovery.md)
- [Troubleshooting](docs/troubleshooting.md)
- [Security model](docs/security-model.md)
- [Architecture](ARCHITECTURE.md)

## Repository

```text
diarist/
├── src/diarist/          the package (cli, vault, lifecycle, archive, crypto, ...)
├── tests/                pytest suite; tests/fixtures/v1.0.0 holds 1.0.0-made fixtures
├── scripts/              CLI reference generator, smoke tests, standalone build
├── packaging/            entry point and read-me for the standalone executables
├── packages/diarist-mcp/ the separate MCP stdio adapter
├── install.sh            one-line installer for Linux and macOS
├── install.ps1           one-line installer for Windows
├── docs/                 user documentation (also rendered on the website)
├── web/                  the website (static, generated from docs/ and CHANGELOG.md)
└── .github/workflows/    CI
```

## Development

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
ruff format --check src tests scripts
ruff check src tests scripts
mypy --platform linux src && mypy --platform win32 src && mypy --platform darwin src
pytest -m "not slow" --cov=diarist
pytest -m slow --no-cov
python scripts/generate_cli_reference.py --check
```

CI runs these on Linux, macOS and Windows for Python 3.10 to 3.14, builds the
wheel and smoke-tests a clean install on each system. See
[CONTRIBUTING.md](CONTRIBUTING.md).

<h2 align="center">Contributors</h2>

<!-- contributors:start -->
<p align="center">
  <a href="https://github.com/AbdelrahmanMostafa-Eng"><img src=".github/avatars/252904306.svg" width="56" height="56" alt="@AbdelrahmanMostafa-Eng" title="@AbdelrahmanMostafa-Eng"></a>
  <a href="https://github.com/claude"><img src=".github/avatars/81847.svg" width="56" height="56" alt="@claude" title="@claude"></a>
  <a href="https://github.com/codex"><img src=".github/avatars/267193182.svg" width="56" height="56" alt="@codex" title="@codex"></a>
  <a href="https://github.com/Eric-Kambire"><img src=".github/avatars/202655199.svg" width="56" height="56" alt="@Eric-Kambire" title="@Eric-Kambire"></a>
  <a href="https://github.com/pkray2012"><img src=".github/avatars/262010918.svg" width="56" height="56" alt="@pkray2012" title="@pkray2012"></a>
  <a href="https://github.com/exitliqllm"><img src=".github/avatars/350709677.svg" width="56" height="56" alt="@exitliqllm" title="@exitliqllm"></a>
  <a href="https://github.com/apps/dependabot"><img src=".github/avatars/49699333.svg" width="56" height="56" alt="@dependabot[bot]" title="@dependabot[bot]"></a>
  <a href="https://github.com/ShashankS1011"><img src=".github/avatars/90891533.svg" width="56" height="56" alt="@ShashankS1011" title="@ShashankS1011"></a>
  <a href="https://github.com/Copilot"><img src=".github/avatars/223556219.svg" width="56" height="56" alt="@Copilot" title="@Copilot"></a>
</p>
<!-- contributors:end -->

<p align="center">
  <a href="https://github.com/AbdelrahmanMostafa-Eng/diarist/graphs/contributors">All contributors on GitHub</a>
  &nbsp;·&nbsp;
  <a href="CHANGELOG.md">Release credits</a>
</p>

## Contributing and security

Choose a [good first issue](https://github.com/AbdelrahmanMostafa-Eng/diarist/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22good%20first%20issue%22) and use the [contributor guide](CONTRIBUTING.md) to set up and run the checks. Ask usage or design questions in [Discussions](https://github.com/AbdelrahmanMostafa-Eng/diarist/discussions).

Read the [security model](docs/security-model.md) for the limits of vault encryption. To report a suspected vulnerability privately, follow the [security policy](SECURITY.md).

## License

MIT. See [LICENSE](LICENSE).
