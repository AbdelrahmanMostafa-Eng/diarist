import json

import pytest

from diarist import Vault
from diarist.output import render_json
from tests.helpers import BENIGN_EXAMPLES, run_cli, tree_digest


@pytest.mark.parametrize(
    ("mode", "flags", "status", "warn"),
    [
        ("warn", [], 0, True),
        ("strict", [], 1, False),
        ("off", [], 0, False),
        ("off", ["--strict-secrets"], 1, False),
        ("strict", ["--allow-secrets"], 0, False),
        ("unknown", [], 1, False),
        ("unknown", ["--allow-secrets"], 0, False),
        ("warn", ["--allow-secrets", "--strict-secrets"], 2, False),
    ],
)
def test_record_control(project, mode, flags, status, warn):
    before = tree_digest(project)
    canary = "ghp_" + "sample" * 4
    r = run_cli(
        "record",
        "--stdin",
        "--path",
        str(project),
        *flags,
        input_bytes=canary.encode(),
        env={"DIARIST_SECRET_GUARD": mode},
    )
    assert r.returncode == status
    assert canary not in r.stderr
    assert ("warning:" in r.stderr) == warn
    if status:
        assert not r.stdout and tree_digest(project) == before
    else:
        assert json.loads(r.stdout)["memory"]["content"] == canary


def test_scoped_views(project):
    v = Vault.open(project)
    for level in ("normal", "private", "normal", "secret"):
        v.record("marker", sensitivity=level)
    state = v.fetch()
    assert run_cli("fetch", str(project)).stdout == render_json(state.to_dict()) + "\n"
    args = ["--max-sensitivity", "normal", "--limit", "1", "--offset", "1"]
    rows = [m for m in state.memories if m.sensitivity == "normal"]
    for command in (
        ["fetch", str(project)],
        ["list", str(project)],
        ["search", "marker", "--path", str(project)],
    ):
        r = run_cli(*command, *args)
        assert r.returncode == 0 and rows[1].id in r.stdout
        assert all(m.id not in r.stdout for m in state.memories if m != rows[1])


def test_benign_examples_cli(project):
    for example in BENIGN_EXAMPLES:
        content = example["content"]
        r = run_cli(
            "record",
            "--stdin",
            "--path",
            str(project),
            input_bytes=content.encode("utf-8"),
            env={"DIARIST_SECRET_GUARD": "strict"},
        )
        assert r.returncode == 0
        assert r.stderr == ""
        assert json.loads(r.stdout)["memory"]["content"] == content
