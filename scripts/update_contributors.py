"""Refresh the linked GitHub avatars in the repository README."""

import json
import subprocess
from html import escape
from pathlib import Path

README = Path(__file__).resolve().parents[1] / "README.md"
START = "<!-- contributors:start -->"
END = "<!-- contributors:end -->"


def avatar_row() -> str:
    # Pin every page to the same revision, even if another push arrives during the run.
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=README.parent, text=True
    ).strip()
    endpoint = "repos/{owner}/{repo}/commits?per_page=100&sha=" + revision
    authors = subprocess.check_output(
        [
            "gh",
            "api",
            "--paginate",
            endpoint,
            "--jq",
            ".[].author | select(. != null) | {id, login, html_url, avatar_url}",
        ],
        cwd=README.parent,
    )

    # GitHub returns newest first. Keep each account in order of first contribution.
    avatars = {}
    for line in reversed(authors.splitlines()):
        account = json.loads(line)
        if account["id"] in avatars or account["login"] == "github-actions[bot]":
            continue
        label = escape("@" + account["login"])
        profile = escape(account["html_url"])
        image = escape(account["avatar_url"].split("?")[0])
        avatars[account["id"]] = (
            f'  <a href="{profile}"><img src="{image}?s=96" width="48" height="48" '
            f'alt="{label}" title="{label}"></a>'
        )
    if not avatars:
        raise ValueError("GitHub returned no contributors")
    return "\n".join(["<p>", *avatars.values(), "</p>"])


def main() -> None:
    original = README.read_text(encoding="utf-8")
    if (
        original.count(START) != 1
        or original.count(END) != 1
        or original.index(START) > original.index(END)
    ):
        raise ValueError("Expected a single pair of contributor markers in README.md")

    row = avatar_row()
    before, _, rest = original.partition(START)
    after = rest.partition(END)[2]
    updated = f"{before}{START}\n{row}\n{END}{after}"
    if updated != original:
        README.write_text(updated, encoding="utf-8")


if __name__ == "__main__":
    main()
