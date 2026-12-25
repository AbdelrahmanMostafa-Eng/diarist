"""Capture the terminal session shown on the website's home page.

    python web/scripts/capture_session.py            # writes web/content/session.json
    python web/scripts/capture_session.py --check    # validates the committed capture

Every line of the session is what the real CLI (``python -m diarist`` from this
repository) printed, on standard output or standard error, in a fresh Git
project inside a temporary directory. Nothing is typed in or shortened by hand.
Ids, times and the temporary path differ on every run; the check compares
everything else.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
OUTPUT = REPO / "web" / "content" / "session.json"
PROJECT = "checkout-service"
STEPS: list[list[str]] = [
    ["init", ".", "--name", "Checkout Service"],
    [
        "record",
        "Use SQLite for the local memory store: one file to back up, no server to run.",
        "--kind",
        "decision",
        "--tag",
        "storage",
    ],
    ["recall"],
    ["export", "~/memories.html", "--format", "html"],
]
UUID = re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}")
TIME = re.compile(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ")


def typed(args: list[str]) -> str:
    """The command as a person types it; the shell expands a leading ``~/``."""
    words = ["diarist"]
    for arg in args:
        rest = arg[2:] if arg.startswith("~/") else None
        expands = rest is not None and shlex.quote(rest) == rest
        words.append(f"~/{rest}" if expands else shlex.quote(arg))
    return " ".join(words)


def run(args: list[str], cwd: Path, home: Path) -> dict[str, Any]:
    """Run the CLI as a shell would, with ``home`` as the home directory."""
    env = dict(os.environ, PYTHONPATH=str(REPO / "src"), HOME=str(home))
    expanded = [str(home / arg[2:]) if arg.startswith("~/") else arg for arg in args]
    result = subprocess.run(
        [sys.executable, "-m", "diarist", *expanded],
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    if result.returncode != 0:
        raise SystemExit(f"diarist {' '.join(args)} failed: {result.stderr}")
    return {
        "command": typed(args),
        "stderr": result.stderr.splitlines(),
        "stdout": result.stdout.splitlines(),
    }


def capture(work: Path) -> dict[str, Any]:
    project = work / PROJECT
    project.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=project, check=True)
    version = run(["--version"], project, work)["stdout"][0]
    return {
        "captured_with": version,
        "root_path": str(project.resolve()),
        "steps": [run(step, project, work) for step in STEPS],
    }


def shape(data: dict[str, Any]) -> dict[str, Any]:
    """Everything in a capture that does not change from run to run."""
    root = str(data["root_path"])

    def steady(line: str) -> str:
        return TIME.sub("TIME", UUID.sub("ID", line.replace(root, "ROOT")))

    return {
        "captured_with": data["captured_with"],
        "steps": [
            {
                "command": step["command"],
                "stderr": [steady(line) for line in step["stderr"]],
                "stdout": [steady(line) for line in step["stdout"]],
            }
            for step in data["steps"]
        ],
    }


def capture_fresh() -> dict[str, Any]:
    # Each invocation owns its directory, including concurrent captures.
    with tempfile.TemporaryDirectory(prefix="dx-") as temporary:
        return capture(Path(temporary))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    if args.check:
        committed = json.loads(OUTPUT.read_text("utf-8"))
        if shape(committed) != shape(capture_fresh()):
            print(
                "web/content/session.json does not match a fresh capture from this CLI; "
                "run python web/scripts/capture_session.py",
                file=sys.stderr,
            )
            return 1
        print("session.json matches a fresh capture")
        return 0
    OUTPUT.write_text(json.dumps(capture_fresh(), indent=2, ensure_ascii=False) + "\n", "utf-8")
    print(f"captured {len(STEPS)} commands")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
