"""Refresh the linked GitHub avatars in the repository README."""

import json
import subprocess
from html import escape
from pathlib import Path

README = Path(__file__).resolve().parents[1] / "README.md"
START = "<!-- contributors:start -->"
END = "<!-- contributors:end -->"


def avatar_row(pages: list[list[dict]]) -> str:
    avatars = {}
    for page in pages:
        for account in page:
            # Exclude the workflow's own commits from the contributor row.
            if account["login"] == "github-actions[bot]":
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

    endpoint = "repos/{owner}/{repo}/contributors?per_page=100"
    data = subprocess.check_output(
        ["gh", "api", "--paginate", "--slurp", endpoint], cwd=README.parent
    )
    row = avatar_row(json.loads(data))
    before, _, rest = original.partition(START)
    after = rest.partition(END)[2]
    updated = f"{before}{START}\n{row}\n{END}{after}"
    if updated != original:
        README.write_text(updated, encoding="utf-8")


if __name__ == "__main__":
    main()
