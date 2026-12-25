"""Read, export and import boundaries."""

import json
import os
import tempfile
from pathlib import Path

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from diarist import ValidationError, Vault, fs, transfer, validation
from diarist.models import MEMORY_KINDS, SENSITIVITY_LEVELS
from tests.conftest import make_memory
from tests.helpers import copy_fixture, run_cli, tree_digest
from tests.test_crash_safety import assert_verifies, crash_points, drive


def test_views(project, tmp_path):
    v = Vault.open(project)
    token = chr(96) * 6
    row = v.record("Straße\n" + token + "\u202e\u200b", tags=("time",), source="unit").memory
    for cmd in (
        ["list", str(project)],
        ["search", "STRASSE", "--path", str(project)],
        ["show", row.id, "--path", str(project)],
    ):
        result = run_cli(*cmd, "--kind", "note", "--tag", "TIME", "--limit", "1")
        assert result.returncode == 0, result.stderr
        assert row.id in result.stdout and "Untrusted" in result.stdout
        assert ("Stra" in result.stdout) == (cmd[0] != "list")
        assert "\u202e" not in result.stdout and "\u200b" not in result.stdout
    assert run_cli("show", row.id, "--path", str(project), "--offset", "1").returncode == 1
    path = tmp_path / "transfer.json"
    args = ["export", str(path), "--path", str(project), "--format", "json"]
    result = run_cli(*args)
    assert result.returncode == 0 and "decrypted" in result.stderr
    assert fs.permission_problem(path) is None
    assert run_cli(*args).returncode == 1
    assert run_cli("import", str(path), "--path", str(project)).returncode == 0
    assert run_cli(*args[:-1], "markdown", "--force").returncode == 0
    assert token + chr(96) + "json" in path.read_text("ascii")


@given(
    st.text(alphabet=st.characters(exclude_categories=("Cc", "Cs")), max_size=45),
    st.sampled_from(MEMORY_KINDS),
    st.sampled_from(SENSITIVITY_LEVELS),
)
@settings(max_examples=12, deadline=None)
def test_roundtrip(value, kind, sensitivity):
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder).resolve()
        v = Vault.init(root)
        row = v.record(
            "sample\n" + value, kind=kind, sensitivity=sensitivity, source="x", tags=("one", "two")
        ).memory
        path = root / "out.json"
        assert transfer.export_file(root, path, markdown=False, force=False) == 1
        v.forget(row.id)
        assert transfer.import_file(root, path) == {"added": 1, "skipped": 0}
        assert v.fetch().memories == (row,)
        before = tree_digest(root)
        assert transfer.import_file(root, path) == {"added": 0, "skipped": 1}
        assert tree_digest(root) == before
        assert len(list((root / ".diarist" / "backups").glob("pre-import-*"))) == 1


def test_invalid(project, tmp_path, monkeypatch):
    row = Vault.open(project).record("private canary").memory
    path = tmp_path / "input"
    before = tree_digest(project)
    for data in (
        b"{",
        b"\xff",
        b"[" * 10,
        b'{"x":1,"x":2}',
        b"[]",
        b'{"export_version":"1.0","memories":[{}]}',
    ):
        with pytest.raises(transfer.TransferError):
            transfer.decode(data)
    for changes in (
        {"kind": "unknown"},
        {"sensitivity": "unknown"},
        {"content": "conflict"},
        {"id": "../file"},
        {"source": "  x  "},
        {"extra": True},
    ):
        path.write_text(
            json.dumps(
                {
                    "export_version": "1.0",
                    "memories": [make_memory().to_dict(), row.to_dict() | changes],
                }
            )
        )
        with pytest.raises(transfer.TransferError) as exc:
            transfer.import_file(project, path)
        assert "canary" not in str(exc.value)
        assert tree_digest(project) == before
    with pytest.raises(transfer.TransferError):
        transfer.encode((row, row))
    monkeypatch.setattr(transfer, "MAX_BYTES", 1)
    with pytest.raises(transfer.TransferError):
        transfer.decode(b"{}")
    with pytest.raises(ValidationError):
        transfer.import_file(project, path)


def test_protected_paths(project, tmp_path, monkeypatch):
    path = tmp_path / "file"
    path.write_bytes(b"unrelated")
    with pytest.raises(ValidationError):
        transfer.export_file(project, path, markdown=False, force=True)
    other = tmp_path / "second"
    other.hardlink_to(path)
    for p in (
        other,
        project / ".." / "file",
        project / ".diarist" / "context.key",
        project,
        tmp_path / "name:stream",
        tmp_path / "missing",
    ):
        with pytest.raises((ValidationError, OSError)):
            transfer.import_file(project, p)
    assert path.read_bytes() == b"unrelated"
    race = tmp_path / "race"

    def replace(step):
        if step == "external.staged":
            race.write_bytes(b"winner")

    monkeypatch.setattr(fs, "durable_step", replace)
    with pytest.raises(ValidationError):
        transfer.export_file(project, race, markdown=False, force=False)
    assert race.read_bytes() == b"winner"


def test_old_target_and_backup_failure(project, tmp_path, monkeypatch):
    path = tmp_path / "file"
    path.write_bytes(transfer.encode((make_memory(),)))
    root = copy_fixture("schema-1.1", tmp_path / "old")
    before = tree_digest(root)
    with pytest.raises(transfer.TransferError, match="migrate"):
        transfer.import_file(root, path)
    assert tree_digest(root) == before

    def fail(*args):
        raise OSError()

    monkeypatch.setattr(transfer.archive, "write_internal_backup", fail)
    with pytest.raises(OSError):
        transfer.import_file(project, path)
    assert not Vault.open(project).fetch().memories


@pytest.mark.skipif(os.name == "nt", reason="POSIX symlink ownership")
def test_files_go_through_your_own_and_system_links(project, tmp_path, monkeypatch):
    """/tmp and /var are root-owned links on macOS, as restore already allows.

    A link owned by another account could redirect the decrypted file, so it is
    still refused, and the file itself must still not be a link.
    """
    real = tmp_path / "real"
    real.mkdir()
    alias = tmp_path / "alias"
    alias.symlink_to(real, target_is_directory=True)
    Vault.open(project).record("Use SQLite", kind="decision")
    assert transfer.export_file(project, alias / "memories.json", force=False) == 1
    assert (real / "memories.json").is_file()
    assert transfer.import_file(project, alias / "memories.json") == {"added": 0, "skipped": 1}
    (real / "link.json").symlink_to(real / "memories.json")
    with pytest.raises(ValidationError):
        transfer.import_file(project, alias / "link.json")
    monkeypatch.setattr(validation, "trusted_link", lambda path: False)
    with pytest.raises(ValidationError, match="owned by another user"):
        transfer.export_file(project, alias / "other.json", force=False)
    assert not (real / "other.json").exists()


@pytest.mark.parametrize("command", ["export", "import"])
def test_transfer_crashes(command, tmp_path):
    rows = (make_memory("first"), make_memory("second"))
    source = tmp_path / "data"
    source.write_bytes(transfer.encode(rows))

    def setup(n):
        dest = tmp_path / str(n)
        dest.mkdir()
        Vault.init(dest)
        if command == "export":
            return dest, ["export", str(dest / "file"), "--format", "json", "--path", str(dest)]
        return dest, ["import", str(source), "--path", str(dest)]

    _, args = setup("trace")
    for i, point in enumerate(crash_points(args)):
        for mode, code in (("crash", 86), ("interrupt", 130)):
            dest, args = setup(mode + str(i))
            assert drive(mode, *args, step=point).returncode == code
            assert_verifies(dest)
            before = json.loads(run_cli("fetch", str(dest)).stdout)["memories"]
            assert before in ([], [m.to_dict() for m in reversed(rows)])
            # A killed transaction can leave a cold journal even after verify.
            # Strict readers must not remove it. Exercise the documented recovery.
            if (dest / ".diarist" / "context.db-journal").exists():
                from diarist import RecoveryRequiredError

                with pytest.raises(RecoveryRequiredError):
                    Vault.open(dest)
                assert run_cli("verify", "--repair", str(dest)).returncode == 0
            assert len(Vault.open(dest).fetch().memories) in (0, 2)
            assert Vault.open(dest).fetch().to_dict()["memories"] == before
            if (dest / "file").exists():
                assert transfer.decode((dest / "file").read_bytes()) == {}
