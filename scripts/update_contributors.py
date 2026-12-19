"""Refresh the linked GitHub avatars in the repository README."""

import base64
import json
import math
import subprocess
from concurrent.futures import ThreadPoolExecutor
from html import escape
from pathlib import Path
from urllib.request import urlopen

README = Path(__file__).resolve().parents[1] / "README.md"
AVATARS = README.parent / ".github" / "avatars"
START = "<!-- contributors:start -->"
END = "<!-- contributors:end -->"

HISTORY = """
query($owner: String!, $repo: String!, $sha: GitObjectID!, $endCursor: String) {
  repository(owner: $owner, name: $repo) {
    object(oid: $sha) {
      ... on Commit {
        history(first: 100, after: $endCursor) {
          pageInfo { hasNextPage endCursor }
          nodes {
            authors(first: 100) {
              nodes { user { databaseId login url avatarUrl(size: 112) } }
            }
          }
        }
      }
    }
  }
}
"""


def contributors() -> list[dict]:
    # Pin every page to the same revision, even if another push arrives during the run.
    revision = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=README.parent, text=True
    ).strip()
    authors = subprocess.check_output(
        [
            "gh",
            "api",
            "graphql",
            "--paginate",
            "-F",
            "owner={owner}",
            "-F",
            "repo={repo}",
            "-f",
            "sha=" + revision,
            "-f",
            "query=" + HISTORY,
            "--jq",
            ".data.repository.object.history.nodes[].authors.nodes[].user | select(. != null)",
        ],
        cwd=README.parent,
    )

    # GitHub returns newest first. Keep each account in order of first contribution.
    accounts = {}
    for line in reversed(authors.splitlines()):
        account = json.loads(line)
        if account["login"] != "github-actions[bot]":
            accounts[account["databaseId"]] = account
    if not accounts:
        raise ValueError("GitHub returned no contributors")
    return list(accounts.values())


def portrait(account: dict) -> str:
    # GitHub strips CSS masks from README HTML. Embed the original photo in a circular frame.
    url = account["avatarUrl"]
    if not url.startswith("https://avatars.githubusercontent.com/"):
        raise ValueError("Unexpected GitHub avatar URL")
    with urlopen(url, timeout=15) as response:
        mime = response.headers.get_content_type()
        if mime not in {"image/jpeg", "image/png", "image/gif", "image/webp"}:
            raise ValueError("Unexpected GitHub avatar format")
        data = base64.b64encode(response.read()).decode("ascii")
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="64" height="64" viewBox="0 0 64 64">
  <clipPath id="portrait"><circle cx="32" cy="32" r="28"/></clipPath>
  <circle cx="32" cy="32" r="31" fill="none" stroke="#8796a8" stroke-opacity=".48"/>
  <image x="4" y="4" width="56" height="56" clip-path="url(#portrait)"
         href="data:{mime};base64,{data}"/>
</svg>
"""


def avatar_row() -> str:
    accounts = contributors()
    with ThreadPoolExecutor(max_workers=6) as pool:
        portraits = list(pool.map(portrait, accounts))
    AVATARS.mkdir(exist_ok=True)

    # Reserve space for gaps in GitHub's narrow README column. Balance larger groups
    # across centered rows and let smaller screens wrap the links further.
    size = max(48, min(64, 512 // len(accounts)))
    rows = math.ceil(len(accounts) / 10)
    links = []
    for account, svg in zip(accounts, portraits, strict=True):
        path = AVATARS / f"{account['databaseId']}.svg"
        if not path.exists() or path.read_text(encoding="utf-8") != svg:
            path.write_text(svg, encoding="utf-8")
        login = account["login"]
        profile = account["url"]
        if login.endswith("[bot]"):
            profile = "https://github.com/apps/" + login.removesuffix("[bot]")
        label = escape("@" + login)
        links.append(
            f'  <a href="{escape(profile)}"><img src=".github/avatars/{path.name}" '
            f'width="{size}" height="{size}" alt="{label}" title="{label}"></a>'
        )
    columns, extra = divmod(len(links), rows)
    lines = []
    start = 0
    for row in range(rows):
        end = start + columns + (1 if row < extra else 0)
        lines.append("\n".join(links[start:end]))
        start = end
    return '<p align="center">\n' + "\n  <br>\n".join(lines) + "\n</p>"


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
