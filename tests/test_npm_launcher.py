"""Exercise the packed launcher without a real pipx or package downloads."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
NODE = shutil.which("node")
NPM = shutil.which("npm.cmd" if os.name == "nt" else "npm")
pytestmark = pytest.mark.skipif(not NODE or not NPM, reason="requires Node.js and npm")


@pytest.fixture(scope="module")
def launcher(tmp_path_factory: pytest.TempPathFactory) -> Path:
    dest = tmp_path_factory.mktemp("launcher")
    subprocess.run(
        [NPM, "pack", "--offline", "--ignore-scripts", "--pack-destination", dest],
        cwd=ROOT / "npm",
        check=True,
    )
    (tarball,) = dest.glob("*.tgz")
    subprocess.run(
        [
            NPM,
            "install",
            "--offline",
            "--ignore-scripts",
            "--no-audit",
            "--no-fund",
            "--prefix",
            ".",
            tarball.name,
        ],
        cwd=dest,
        check=True,
    )
    return dest / "node_modules" / "diarist" / "cli.cjs"


def run_launcher(launcher: Path, directory: Path) -> subprocess.CompletedProcess[str]:
    # Use the absolute Node path so PATH can contain only the test's executables.
    env = {"PATH": str(directory)}
    if os.name == "nt":
        env["SystemRoot"] = os.environ["SystemRoot"]
    return subprocess.run(
        [NODE, launcher, "--help"],
        cwd=directory,
        env=env,
        capture_output=True,
        text=True,
        timeout=15,
    )


def test_missing_pipx(launcher: Path, tmp_path: Path) -> None:
    result = run_launcher(launcher, tmp_path)
    assert result.returncode == 1
    assert result.stdout == ""
    assert result.stderr == "Diarist requires pipx on PATH. Install it from https://pipx.pypa.io/\n"


def test_pipx_failure(launcher: Path, tmp_path: Path) -> None:
    # The launcher calls `pipx run ...`. Let Node act as pipx and execute a script
    # named `run`, since a .cmd stub would require a shell on Windows.
    if os.name == "nt":
        shutil.copyfile(NODE, tmp_path / "pipx.exe")
    else:
        (tmp_path / "pipx").symlink_to(NODE)
    (tmp_path / "run").write_text(
        'console.error("pipx initialization failed"); process.exitCode = 37;\n', encoding="utf-8"
    )

    result = run_launcher(launcher, tmp_path)
    assert result.returncode == 37
    assert result.stdout == ""
    assert result.stderr == "pipx initialization failed\n"
