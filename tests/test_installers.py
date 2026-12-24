"""The one-line installers verify the release checksum before installing."""

import hashlib
import io
import os
import platform
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent

pytestmark = pytest.mark.skipif(
    os.name == "nt" or shutil.which("curl") is None, reason="POSIX installer with curl"
)


def _archive_name() -> str:
    os_name = "macos" if sys.platform == "darwin" else "linux"
    machine = platform.machine().lower()
    arch = {"amd64": "x86_64", "arm64": "aarch64"}.get(machine, machine)
    if os_name == "macos" and arch == "aarch64":
        arch = "arm64"
    return f"diarist-{os_name}-{arch}.tar.gz"


def _release(folder: Path, checksum: str | None = None, *, listed: bool = True) -> Path:
    """A fake release: an archive whose 'diarist' prints a version, and SHA256SUMS."""
    folder.mkdir()
    script = b"#!/bin/sh\necho 'diarist 9.9.9'\n"
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w:gz") as tf:
        info = tarfile.TarInfo("diarist")
        info.size, info.mode = len(script), 0o755
        tf.addfile(info, io.BytesIO(script))
    name = _archive_name()
    (folder / name).write_bytes(data.getvalue())
    digest = checksum or hashlib.sha256(data.getvalue()).hexdigest()
    entry = f"{digest}  {name}\n" if listed else f"{digest}  other.tar.gz\n"
    (folder / "SHA256SUMS").write_text(entry)
    return folder


def _install(release: Path, target: Path) -> subprocess.CompletedProcess[str]:
    env = {
        **os.environ,
        "DIARIST_DOWNLOAD_BASE": release.as_uri(),
        "DIARIST_INSTALL_DIR": str(target),
    }
    return subprocess.run(
        ["sh", str(ROOT / "install.sh")], env=env, capture_output=True, text=True, timeout=60
    )


def test_installs_a_verified_executable(tmp_path):
    target = tmp_path / "bin"
    result = _install(_release(tmp_path / "release"), target)
    assert result.returncode == 0, result.stderr
    assert "checksum verified" in result.stderr
    assert "installed diarist 9.9.9" in result.stderr
    installed = target / "diarist"
    assert subprocess.run([str(installed)], capture_output=True, text=True).stdout == (
        "diarist 9.9.9\n"
    )
    assert installed.stat().st_mode & 0o777 == 0o755
    assert sorted(p.name for p in target.iterdir()) == ["diarist"]

    # Running it again replaces the executable in place.
    assert _install(tmp_path / "release", target).returncode == 0


@pytest.mark.parametrize(
    ("checksum", "listed", "message"),
    [
        ("0" * 64, True, "checksum mismatch"),
        (None, False, "has no entry"),
    ],
)
def test_refuses_an_unverified_archive(tmp_path, checksum, listed, message):
    target = tmp_path / "bin"
    result = _install(_release(tmp_path / "release", checksum, listed=listed), target)
    assert result.returncode == 1
    assert message in result.stderr
    assert not target.exists()


def test_reports_a_missing_release(tmp_path):
    result = _install(tmp_path / "nothing-here", tmp_path / "bin")
    assert result.returncode == 1
    assert "could not download" in result.stderr
    assert not (tmp_path / "bin").exists()
