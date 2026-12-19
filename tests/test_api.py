"""Public behavior, including the strict session and label boundaries."""

import json
from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from diarist import (
    LifecycleError,
    RecoveryRequiredError,
    RepositoryError,
    SecretDetectedError,
    ValidationError,
    Vault,
    VaultBusyError,
    fs,
)
from tests.conftest import sql
from tests.helpers import BENIGN_EXAMPLES, copy_fixture, hold_vault_lock, run_cli, tree_digest


def test_consumer(tmp_path, capsys):
    v = Vault.init(str(tmp_path), name="Example")
    item = v.record("Use UTC", kind="decision", tags=("Time",), source="notes").memory
    page = Vault.open(tmp_path).fetch()
    assert page.memories == (item,)
    assert page.project.name == "Example"
    assert page.to_dict() == json.loads(run_cli("fetch", str(tmp_path)).stdout)
    assert v.status().memory_count == 1
    assert "Use UTC" not in repr(item)
    with pytest.raises(FrozenInstanceError):
        page.project.name = "Other"
    page.to_dict()["memories"].clear()
    assert page.memories == (item,)
    assert v.forget(item.id).memory_count == 0
    assert not any(capsys.readouterr())


def test_filters_before_paging(project):
    v = Vault.open(project)
    for level in ("secret", "normal", "private", "normal"):
        v.record("Straße", tags=("Café",), sensitivity=level)
    v.record("ignored")
    rows = v.fetch(tag="cafe\u0301").memories
    visible = [m for m in rows if m.sensitivity == "normal"]
    assert v.search("STRASSE", max_sensitivity="normal", offset=1, limit=1).memories == (
        visible[1],
    )
    assert v.fetch(tag="CAFÉ", max_sensitivity="normal", limit=1).memories == (visible[0],)
    hidden = next(m for m in rows if m.sensitivity == "secret")
    for mid in ("absent", hidden.id):
        with pytest.raises(LifecycleError, match="No matching memory"):
            v.forget(mid, max_sensitivity="private")
    assert v.forget(hidden.id, max_sensitivity="secret").memory_count == 4
    for opts in ({"kind": "other"}, {"max_sensitivity": "other"}, {"limit": False}):
        with pytest.raises(ValidationError):
            v.fetch(**opts)
    with pytest.raises(ValidationError):
        v.search(" ")


def test_reads_never_write(project, monkeypatch):
    v = Vault.open(project)
    storage = project / ".diarist"
    (storage / ".gitignore").unlink()
    before = tree_digest(project)
    assert not v.fetch().memories
    assert v.status().initialized
    assert tree_digest(project) == before
    monkeypatch.setenv("DIARIST_LOCK_TIMEOUT", "0")
    with hold_vault_lock(storage), pytest.raises(VaultBusyError):
        v.fetch()
    (storage / "context.db-journal").touch()
    with pytest.raises(RecoveryRequiredError):
        v.status()
    (storage / ".operation.lock").unlink()
    with pytest.raises(RecoveryRequiredError):
        v.fetch()
    assert not (storage / ".operation.lock").exists()


def test_legacy_snapshot(tmp_path):
    root = copy_fixture("schema-1.1", tmp_path / "old")
    before = tree_digest(root)
    v = Vault.open(root)
    assert v.status().migration_needed
    assert v.fetch().memories
    assert tree_digest(root) == before
    v.record("Migrated")
    assert not v.status().migration_needed


def test_replaced_project(project, monkeypatch):
    v = Vault.open(project)
    sql(project, "UPDATE project SET project_id='changed'")
    with pytest.raises(RepositoryError, match="Project changed"):
        v.record("do not store")

    def fail(path: Path):
        raise OSError("private detail")

    monkeypatch.setattr(fs, "present", fail)
    with pytest.raises(RepositoryError) as exc:
        v.status()
    assert "private detail" not in str(exc.value)


def test_guard_modes(project):
    v = Vault.open(project)
    marker = "-----BEGIN PRIVATE KEY-----"
    with pytest.raises(SecretDetectedError, match="private key") as exc:
        v.record(marker, secret_guard="strict")
    assert marker not in str(exc.value)
    with pytest.raises(ValidationError):
        v.record(marker, secret_guard="bad")
    assert v.status().memory_count == 0
    assert v.record(marker, secret_guard="off").warnings == ()
    assert v.record("sample", source="ghp_" + "a" * 20).warnings == ("GitHub token",)
    assert v.record("sample", tags=("xoxb-" + "x" * 16,)).warnings == ("Slack token",)
    assert v.record("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789").warnings
    for text in (
        "abcde123" * 8,
        "def f(value): return value + 1",
        "The project uses Python.",
        "00000000-0000-0000-0000-000000000000",
    ):
        assert not v.record(text).warnings


def test_benign_examples_api(project):
    v = Vault.open(project)
    for example in BENIGN_EXAMPLES:
        mem = v.record(example["content"], secret_guard="strict")
        assert mem.warnings == ()
        assert mem.memory.content == example["content"]
