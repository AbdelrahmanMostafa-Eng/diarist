# Contributing to Diarist

Diarist holds data people cannot afford to lose or leak. Changes are judged
first on whether they keep the guarantees in [ARCHITECTURE.md](ARCHITECTURE.md)
and [docs/recovery.md](docs/recovery.md): one lock protocol, one atomic switch
for key changes, typed errors with safe messages, and compatibility with vaults
and archives made by earlier releases.

## Where to start

Browse [good first issues](https://github.com/AbdelrahmanMostafa-Eng/diarist/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22good%20first%20issue%22) for a first contribution or [help wanted](https://github.com/AbdelrahmanMostafa-Eng/diarist/issues?q=is%3Aissue%20is%3Aopen%20label%3A%22help%20wanted%22) for work that needs another pair of hands. Read the latest comments. To claim an issue, leave a comment describing the part you plan to take on so others can coordinate with you.

For a design question, start a [Discussion](https://github.com/AbdelrahmanMostafa-Eng/diarist/discussions) with the use case and the trade-off you want to settle. Link any related issue.

## Reporting a security problem

Send suspected vulnerabilities privately using the contact in [SECURITY.md](SECURITY.md). Keep report details out of public issues, discussions and pull requests.

## Setup

Python 3.10 or newer:

```bash
python -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[dev]'
```

## Required checks

CI uses the committed `uv.lock` files to install pinned, hash-verified Python
dependencies. When changing Python dependencies, regenerate the applicable
locks with `uv lock` at the repository root and `uv lock --project
packages/diarist-mcp` for the MCP package, then commit both lockfiles with the
manifest change.

CI runs all of these on Linux, macOS and Windows for Python 3.10 to 3.14:

```bash
ruff format --check src tests scripts
ruff check src tests scripts
mypy --platform linux src
mypy --platform win32 src
mypy --platform darwin src
pytest -m "not slow" --cov=diarist --cov-report=term-missing
pytest -m slow --no-cov
python scripts/generate_cli_reference.py --check
pip-audit --skip-editable
```

Coverage is measured across the CLI subprocesses the tests start and must stay
at or above 98% on every platform. Lines that can only run on one platform are
marked `# pragma: windows-only`, `posix-only` or `darwin-only`; do not use a
plain `no cover`. Every warning fails the test run, so an unclosed SQLite
connection is a failure.

If you change the CLI, regenerate `docs/cli-reference.md` with
`python scripts/generate_cli_reference.py`. If you change `docs/` or
`CHANGELOG.md`, the website picks them up; run the website checks in `web/`
(see `web/README.md`).

## Tests

With Node.js 22 and npm on `PATH`, `pytest tests/test_npm_launcher.py` packs
and installs the local npm launcher offline, then checks missing and failing
`pipx` commands. These tests skip when Node.js or npm is unavailable. The
`npm-launcher` CI job separately checks the successful path with real `pipx`.

Tests are split by subsystem (see the table in ARCHITECTURE.md). For a fix:

1. write a test that fails on the current code for the reason the defect
   describes (CLI tests can run against another tree with
   `DIARIST_TEST_SRC=/path/to/src`);
2. fix the root cause;
3. keep the test.

Do not weaken or delete a test to get a pass. If a test asserts behavior that
is itself the defect, change it and explain why in a comment.

Anything that changes files on disk must keep the crash tests
(`tests/test_crash_safety.py`) passing: they kill a real process at every
`fs.durable_step` and before every SQLite commit. New steps that change what a
later process sees must call `fs.durable_step("name")`.

`tests/fixtures/v1.0.0` was produced by the unmodified 1.0.0 release with
`tests/fixtures/make_v1_0_0_fixtures.py` (see its docstring). It contains only
synthetic data and throwaway keys. Never put a real vault, key or backup in the
repository.

## Design rules

- All file operations go through `diarist.fs`, all SQLite connections
  through `diarist.db`, and every vault access through
  `diarist.vault.open_vault` (which takes the lock).
- Recovery and migration run only under the exclusive lock. Readers never
  write to the database.
- Use the `cryptography` package's primitives; do not implement cryptography.
- No network access in the core.
- Error messages must be safe to print: no keys, plaintext or ciphertext.
- The public JSON envelope (`schema_version` `1.0`) changes only additively.
  An on-disk format change needs a new internal schema version, a
  transactional migration with an automatic backup, and must make older
  releases refuse the new format cleanly.

## Pull requests

Describe the problem, the change, compatibility impact, security impact and
test evidence. Keep changes focused and update the documentation in the same
pull request. Do not include exploit steps for an unfixed problem in a public
pull request or issue; see [docs/security-model.md](docs/security-model.md).

Add a credit under **Unreleased** in [CHANGELOG.md](CHANGELOG.md) for everyone
whose work contributed to the change. Include reports, design, documentation,
testing and review as well as code. Give each person's preferred public name or
handle, say what they did, and link the public issue or pull request when one
exists. Ask privately before naming a private reporter. Respect requests for
an anonymous credit or no public acknowledgement.

Before merging, the maintainer checks the credits against the issue, commits
and reviews and adds anyone missed, including contributors without a commit.

Each push to `main` triggers a [README avatar](README.md#contributors) update.
Your profile appears when GitHub links your account to a commit on `main` as
an author or co-author.

## Releases

Move the unreleased changes and their credits into the release entry together.

The version is defined once, in `src/diarist/__init__.py`. Update it and
`CHANGELOG.md` together, run every check from a clean checkout, build with
`python -m build`, and smoke-test the wheel with `python -I
scripts/smoke_test.py` from a fresh virtual environment. Tags, GitHub releases
and any package-index upload are done by the maintainer.

The version also appears in `npm/package.json`, `web/package.json` (and its
lock file) and `packages/diarist-mcp/pyproject.toml`, which pins the matching
core version. To check a standalone executable locally, install Diarist and
PyInstaller in a virtual environment and run `python scripts/build_binary.py`;
it builds `dist/bin/diarist`, runs it end to end and writes the release archive
and its `.sha256`. Publishing a GitHub release starts two workflows: `Publish
to PyPI` and `Release executables`, which builds the executables on every
system and attaches them with `SHA256SUMS`. The one-line installers download
from the latest release, so publish it as soon as `main` carries the new
version.
