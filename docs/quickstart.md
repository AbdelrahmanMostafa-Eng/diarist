# Quick start

Diarist keeps an AI agent's project memory (decisions, facts, constraints,
to-dos, notes) in an encrypted SQLite database inside the project, at
`.diarist/`. Agents write with `diarist record` and read the whole state
back as JSON with `diarist fetch`. There is no server, account or network
access.

## Install

### Without Python (standalone executable)

From 2.2.0, every [GitHub release](https://github.com/AbdelrahmanMostafa-Eng/diarist/releases)
carries a single executable for each system, with Python and every
dependency built in. One command downloads it, checks it against the
release's `SHA256SUMS` and installs it.

Linux and macOS (into `~/.local/bin`):

```sh
curl -fsSL https://diarist-agents.vercel.app/install.sh | sh
```

Windows PowerShell (into `%LOCALAPPDATA%\Programs\diarist`, added to your user PATH):

```powershell
irm https://diarist-agents.vercel.app/install.ps1 | iex
```

Set `DIARIST_VERSION=2.2.0` to pin a release or `DIARIST_INSTALL_DIR` to choose
the folder. The scripts are short: read [install.sh](https://github.com/AbdelrahmanMostafa-Eng/diarist/blob/main/install.sh)
and [install.ps1](https://github.com/AbdelrahmanMostafa-Eng/diarist/blob/main/install.ps1)
before piping them to a shell. A mismatched checksum installs nothing.

| System | Release file |
| --- | --- |
| Linux x86-64 (glibc 2.35 or newer) | `diarist-linux-x86_64.tar.gz` |
| Linux ARM64 (glibc 2.35 or newer) | `diarist-linux-aarch64.tar.gz` |
| macOS Apple silicon | `diarist-macos-arm64.tar.gz` |
| macOS Intel | `diarist-macos-x86_64.tar.gz` |
| Windows x64 and ARM64 | `diarist-windows-amd64.zip` |

To install by hand, download the file for your system and `SHA256SUMS`, check
the hash, unpack it and put `diarist` (`diarist.exe`) on your PATH. The
executables are not code-signed: a browser download may trigger macOS
Gatekeeper or Windows SmartScreen, which the install scripts avoid. Use pipx
where your organization requires signed or allowlisted interpreters.

### With Python

Diarist supports Python 3.10 or newer on Linux, macOS, and Windows. Install the CLI with [pipx](https://pipx.pypa.io/):

```sh
pipx install diarist
```

Use one method. Package managers may download tools and dependencies.
Diarist itself works offline.

| Method | Command | Use it when |
| --- | --- | --- |
| pipx | `pipx install diarist` | You want the CLI on your PATH in its own environment. |
| uvx | `uvx diarist --help` | You have uv. Prefix subsequent commands with `uvx`. |
| npx | `npx diarist --help` | You have Node.js and pipx on PATH. The npm launcher requests its matching Python version through pipx. Check the version before relying on a new feature. |
| Virtual environment | `python -m venv .venv` | You want an explicit interpreter for a project or CI. Finish with the commands below. |

On Windows, run these commands from the directory containing `.venv`.

```powershell
.venv\Scripts\python.exe -m pip install diarist
.venv\Scripts\python.exe -m diarist --help
```

On Linux and macOS, use `.venv/bin/python` in both commands. Use the same
interpreter with `-m diarist` in place of `diarist` throughout this guide.

### Container example

This Dockerfile targets the public version used in the checks below.
Review the Python image digest and package version before building.
Keep project files and keys outside the build context.

```dockerfile
FROM python:3.14.7-slim-bookworm@sha256:82bc3c539b8813ada9d68c63b40158fa002f7f33de9bf3312a3dfdc0620dff56
RUN python -m pip install --no-cache-dir diarist==2.0.0
WORKDIR /project
USER 10001:10001
ENTRYPOINT ["python", "-m", "diarist"]
```

Mount a private local directory writable by UID 10001 at `/project`.
Initialize it at runtime, then reuse that mount for record and fetch,
including after a restart. The directory contains the key and the database.
Keep one writer environment per vault and avoid network shares.

### Installation results

We tested on Windows 11 with Python 3.14.7 on 16 December 2026. Both
PyPI and npm listed Diarist 2.0.0.

| Method | Observed result |
| --- | --- |
| Virtual environment | Installed with pip. Module help, version, init, record and fetch passed. |
| pipx 1.19.2 | Installation succeeded. Windows Application Control blocked the generated executable. |
| uvx 0.12.17 | Resolved Diarist. Application Control blocked the launch. |
| npx | Ran the launcher with `--yes`. Application Control blocked the Python executable requested through pipx. |
| Container | Checked the image digest in Docker Hub. Neither Docker nor Podman was available to test the build or restart. |

For each blocked launch, running `python -m diarist` with the installed
environment's interpreter passed help, version, init, record and fetch
in a fresh directory. The fetched row matched the recorded row. Those
checks used the public package. The repository's separate CI smoke tests
exercise the local wheel and packed npm launcher.

If upgrading from Agent-Vault, stop the old clients and run `diarist migrate-name PATH` for each project.

Check the installation:

```bash
diarist --version
```

## Create a vault

Run this in the project's root directory:

```bash
diarist init . --name "Checkout Service"
```

This creates `.diarist/` with a new random key (`context.key`), the
database (`context.db`), a lock file and a `.gitignore` that makes Git ignore
the whole directory. Nothing in it should ever be committed.

## Record memories

```bash
diarist record "Use SQLite for the local memory store" --kind decision --tag storage
diarist record "The service must stay usable offline" --kind constraint --tag architecture
```

Text given as an argument is visible in shell history and in the process list
while the command runs. For anything sensitive, pass it on standard input or in
a file:

```bash
printf '%s' 'The recovery contact is the on-call owner.' |
  diarist record --stdin --kind fact --sensitivity private
diarist record --file note.txt --kind note --sensitivity secret
```

Text read with `--stdin` or `--file` is stored as it is, including a final
newline; `printf '%s'` adds none.

Kinds are `decision`, `fact`, `constraint`, `todo` and `note`. Tags are stored
in lower case; up to 32 per memory. The sensitivity label is stored inside the
encrypted payload; every memory is encrypted the same way whatever its label.

## Fetch

```bash
diarist fetch . --pretty
diarist fetch . --kind decision --limit 20
diarist fetch . --tag architecture --offset 20 --limit 20
```

`fetch` prints one JSON document: the project and the matching memories,
newest first. The format is described in the [JSON schema](memory-schema.md).

## Read them in a browser

```bash
diarist export ~/Desktop/memories.html --format html
```

This writes one offline page with search and filters that anyone on the team
can open, no terminal needed. It contains decrypted memories, so keep it out
of the project and delete it afterwards. See [the viewer](transfer.md#read-memories-in-a-browser).

## Give every new agent session the memories

```bash
diarist recall
```

`recall` prints the newest normal-sensitivity memories, with trust guidance,
ready to paste into or be read by any agent. Claude Code can load them at
every session start through a one-line hook: see
[automatic recall](agents.md#automatic-recall).

## Check and back up

```bash
diarist verify .
diarist backup ~/diarist-backups/checkout-service.zip --path .
```

`verify` decrypts every memory and checks the database and its search index.
A backup archive contains the key, so keep it somewhere private and outside
the project and outside any Git repository. See
[Backup and restore](backup-and-restore.md).

## Next

- [CLI reference](cli-reference.md): every command and option.
- [Recovery](recovery.md): what happens when a command is interrupted.
- [Security model](security-model.md): what Diarist protects, and what it
  does not.
- [Troubleshooting](troubleshooting.md): what each error means.
