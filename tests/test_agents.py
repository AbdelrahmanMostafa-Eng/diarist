import json
from pathlib import Path

import pytest

from diarist import ValidationError, fs
from diarist.agents import TARGETS, setup
from tests.helpers import run_cli
from tests.test_crash_safety import crash_points, drive

GOLDEN = json.loads((Path(__file__).parent / "golden" / "agents.json").read_text())


@pytest.mark.parametrize("agent", TARGETS)
def test_each_agent(tmp_path, agent):
    def edit(write=False, remove=False):
        return setup(tmp_path, agent, write=write, remove=remove)

    preview = edit()
    assert not list(tmp_path.iterdir())
    expected = GOLDEN[agent]
    assert preview == dict(action="preview", offset=0, **expected)
    file = tmp_path / expected["file"]
    assert edit(write=True)["action"] == "write"
    assert file.read_bytes() == expected["insert"].encode()
    assert edit(write=True)["action"] == "unchanged"
    edit(remove=True)
    assert not file.exists()
    assert edit(remove=True)["action"] == "unchanged"
    for data in (b"", b"old", b"\xef\xbb\xbf# Existing\r\nuse me\r\n", b"a\nb\r\n"):
        file.write_bytes(data)
        proposed = edit()
        edit(write=True)
        assert file.read_bytes() == data + proposed["insert"].encode()
        if b"\r\n" in data:
            assert b"\n" not in file.read_bytes()[len(data) :].replace(b"\r\n", b"")
        edit(remove=True)
        assert file.read_bytes() == data


def test_refusals(tmp_path):
    protected = tmp_path / ".diarist"
    protected.mkdir()
    with pytest.raises(ValidationError):
        setup(protected, "copilot", write=True, remove=False)
    assert not list(protected.iterdir())
    p = tmp_path / "AGENTS.md"
    for data in (b"\xff", b"text\x00", b"<!-- diarist begin", b"---\n", b"~~~", b"x" * 32768):
        p.write_bytes(data)
        with pytest.raises(ValidationError):
            setup(tmp_path, "codex", write=True, remove=False)
        assert p.read_bytes() == data
    p.write_bytes(b"user")
    (tmp_path / "other").hardlink_to(p)
    with pytest.raises(ValidationError):
        setup(tmp_path, "codex", write=True, remove=False)
    (tmp_path / "AGENTS.override.md").touch()
    for agent in ("codex", "unknown"):
        with pytest.raises(ValidationError):
            setup(tmp_path, agent, write=True, remove=False)
    junie = tmp_path / ".junie"
    junie.mkdir()
    (junie / "AGENTS.md").touch()
    assert setup(tmp_path, "junie", write=False, remove=False)["file"] == ".junie/AGENTS.md"
    assert setup(tmp_path, "cline", write=False, remove=True)["action"] == "unchanged"


def test_alternative_and_unclosed_context(tmp_path):
    (tmp_path / ".cline" / "rules").mkdir(parents=True)
    with pytest.raises(ValidationError):
        setup(tmp_path, "cline", write=True, remove=False)
    assert not (tmp_path / ".clinerules").exists()
    p = tmp_path / "AGENTS.md"
    p.write_bytes(b"~~~~\n~~~\n")
    with pytest.raises(ValidationError):
        setup(tmp_path, "codex", write=True, remove=False)
    p.write_bytes(b"~~~~\n~~~\n~~~~~\n")
    assert setup(tmp_path, "codex", write=False, remove=False)["action"] == "preview"


def test_cli_and_crashes(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    assert "untrusted" in run_cli("prompt").stdout
    assert json.loads(run_cli("agent-setup").stdout)["action"] == "preview"
    args = ["agent-setup", "--agent", "copilot", "--write"]
    for n, step in enumerate(crash_points(args)):
        folder = tmp_path / str(n)
        folder.mkdir()
        monkeypatch.chdir(folder)
        assert drive("crash", *args, step=step).returncode == 86
        assert run_cli(*args).returncode == 0
        path = folder / GOLDEN["copilot"]["file"]
        assert path.read_bytes() == GOLDEN["copilot"]["insert"].encode()
        assert (
            drive("crash", *args[:-1], "--remove", step=("instructions.removed", 1)).returncode
            == 86
        )
        assert not path.exists()


def test_concurrent_change(tmp_path, monkeypatch):
    p = tmp_path / "AGENTS.md"
    p.write_bytes(b"old")

    def swap(step):
        if step == "external.staged":
            p.write_bytes(b"changed")

    monkeypatch.setattr(fs, "durable_step", swap)
    with pytest.raises(ValidationError):
        setup(tmp_path, "cursor", write=True, remove=False)
    assert p.read_bytes() == b"changed"
