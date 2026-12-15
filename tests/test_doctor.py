import json
import os

import pytest

from diarist import fs, gitguard, vault
from diarist.doctor import diagnose
from tests.helpers import copy_fixture, hold_vault_lock, run_cli, tree_digest


def test_no_writes_keys_or_recovery(project, monkeypatch):
    def denied(*args, **kwargs):
        pytest.fail("unexpected key access, decryption or write")

    for name in (
        "load_key",
        "derive_keys",
        "decrypt",
        "decrypt_payload",
        "recover",
        "protect_storage",
    ):
        monkeypatch.setattr(vault, name, denied)
    monkeypatch.setattr(fs, "durable_step", denied)
    (project / ".diarist" / ".gitignore").unlink()
    before = tree_digest(project)
    assert not any(r["severity"] == "error" for r in diagnose(project))
    for args in ([], ["--json"]):
        r = run_cli("doctor", str(project), *args)
        assert r.returncode == 0 and not r.stderr
        if args:
            assert all(x["fix"] for x in json.loads(r.stdout)["findings"])
        else:
            assert "Shared lock acquired" in r.stdout
    assert tree_digest(project) == before


def test_display_and_changed_file(project, monkeypatch):
    monkeypatch.setattr(fs, "mount_info", lambda root: "sample\u200b\u202e\x1b")
    message = diagnose(project)[2]["message"]
    assert message.isascii() and "\x1b" not in message
    assert r"\u200b" in message and r"\u202e" in message
    inspect = fs.inspect_regular

    def changed(path):
        if path.name == "context.key":
            (project / "alias").hardlink_to(path)
        inspect(path)

    monkeypatch.setattr(fs, "inspect_regular", changed)
    assert diagnose(project)[-1]["severity"] == "error"


def test_incomplete_and_busy(project, tmp_path, monkeypatch):
    monkeypatch.setenv("DIARIST_LOCK_TIMEOUT", "0")
    storage = project / ".diarist"
    with hold_vault_lock(storage):
        assert diagnose(project)[-1]["code"] == "lock"
    (tmp_path / "link").hardlink_to(storage / "context.db")
    assert diagnose(project)[-1]["severity"] == "error"
    (storage / ".operation.lock").unlink()
    assert run_cli("doctor", str(project), "--json").returncode == 1
    assert not (storage / ".operation.lock").exists()
    assert diagnose(tmp_path / "absent")[-1]["severity"] == "error"
    with pytest.raises(vault.ValidationError):
        with vault.open_vault(project, write=True, inspect_only=True):
            pytest.fail("opened for write")


def test_environment_and_git(tmp_path, monkeypatch):
    root = copy_fixture("schema-1.1", tmp_path / "old")
    assert (
        fs.linux_mount(root, "1 2 3 / " + str(root).replace(" ", r"\040") + " rw - cifs src rw")
        == "cifs"
    )
    monkeypatch.setenv("WSL_DISTRO_NAME", "test")
    monkeypatch.setattr(fs, "mount_info", lambda path: "overlay")
    monkeypatch.setattr(fs, "permission_problem", lambda path: "broad")
    stale = root / ".diarist.tmp-0123456789abcdef"
    stale.mkdir()
    os.utime(stale, (0, 0))
    for tracked, ignored, severity in (
        (["test"], False, "error"),
        ([], True, "info"),
        ([], False, "warning"),
        (None, None, "warning"),
    ):
        monkeypatch.setattr(gitguard, "tracked_vault_files", lambda root, t=tracked: t)
        monkeypatch.setattr(gitguard, "ignored", lambda root, path, i=ignored: i)
        result = {f["code"]: f["severity"] for f in diagnose(root)}
        assert result["migration"] == "warning" and result["directory"] == "error"
        assert result["git"] == severity and result["filesystem"] == "warning"


def test_git_check(project, monkeypatch):
    from types import SimpleNamespace

    for code, expected in ((0, True), (1, False), (128, None)):
        monkeypatch.setattr(gitguard, "_git", lambda *args, c=code: SimpleNamespace(returncode=c))
        assert gitguard.ignored(project, project / "entry") is expected

    def fail(root):
        raise OSError()

    monkeypatch.setattr(fs, "mount_info", fail)
    assert diagnose(project)[2]["severity"] == "warning"
