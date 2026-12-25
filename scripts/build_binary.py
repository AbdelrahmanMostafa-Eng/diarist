"""Build a standalone ``diarist`` executable and smoke-test it.

The executable bundles Python, Diarist and its dependencies, so it runs on a
computer without Python. Run from the repository root in an environment with
Diarist and PyInstaller installed:

    python scripts/build_binary.py            # build into dist/bin, then test
    python scripts/build_binary.py --check    # only test an existing build

The archive name encodes the system and machine, for example
``diarist-linux-x86_64.tar.gz`` or ``diarist-windows-amd64.zip``. It has no
version, so ``releases/latest/download/<name>`` always finds the newest one.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import sys
import tarfile
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "dist" / "bin"
EXE = "diarist.exe" if os.name == "nt" else "diarist"


def version() -> str:
    sys.path.insert(0, str(ROOT / "src"))
    import diarist

    return diarist.__version__


def target() -> str:
    system = {"darwin": "macos", "win32": "windows"}.get(sys.platform, sys.platform)
    machine = platform.machine().lower() or "unknown"
    return f"{system}-{machine}"


def build() -> Path:
    work = Path(tempfile.mkdtemp(prefix="diarist-pyinstaller-"))
    subprocess.run(
        [
            sys.executable,
            "-m",
            "PyInstaller",
            "--onefile",
            "--noconfirm",
            "--clean",
            "--name",
            "diarist",
            "--distpath",
            str(OUT),
            "--workpath",
            str(work / "build"),
            "--specpath",
            str(work),
            "--paths",
            str(ROOT / "src"),
            "--collect-submodules",
            "diarist",
            str(ROOT / "packaging" / "entry.py"),
        ],
        check=True,
    )
    return OUT / EXE


def run(exe: Path, *args: str, stdin: str | None = None) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(
        [str(exe), *args], input=stdin, capture_output=True, text=True, timeout=120
    )
    if result.returncode != 0:
        raise SystemExit(f"{' '.join(args)} failed ({result.returncode}): {result.stderr}")
    return result


def smoke(exe: Path) -> None:
    """Exercise the bundled executable end to end in a throwaway project."""
    assert run(exe, "--version").stdout.strip() == f"diarist {version()}"
    with tempfile.TemporaryDirectory() as tmp:
        project = Path(tmp) / "project"
        project.mkdir()
        run(exe, "init", str(project), "--name", "Smoke")
        run(exe, "record", "--stdin", "--kind", "decision", "--path", str(project), stdin="ok")
        fetched = json.loads(run(exe, "fetch", str(project)).stdout)
        assert [m["content"] for m in fetched["memories"]] == ["ok"], fetched
        run(exe, "verify", str(project))
        page = Path(tmp) / "memories.html"
        run(exe, "export", str(page), "--format", "html", "--path", str(project))
        assert "Diarist memories" in page.read_text(encoding="ascii")
        archive = Path(tmp) / "backup.zip"
        run(exe, "backup", str(archive), "--path", str(project))
        run(exe, "doctor", str(project))
    print(f"{exe} passed the smoke test")


def package(exe: Path) -> Path:
    name = f"diarist-{target()}"
    readme = ROOT / "packaging" / "BINARY-README.txt"
    if os.name == "nt":
        archive = OUT / f"{name}.zip"
        with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.write(exe, EXE)
            zf.write(ROOT / "LICENSE", "LICENSE")
            zf.write(readme, "README.txt")
    else:
        archive = OUT / f"{name}.tar.gz"
        with tarfile.open(archive, "w:gz") as tf:
            tf.add(exe, EXE)
            tf.add(ROOT / "LICENSE", "LICENSE")
            tf.add(readme, "README.txt")
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    (OUT / f"{archive.name}.sha256").write_text(f"{digest}  {archive.name}\n")
    print(f"{archive.name} {digest}")
    return archive


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true", help="Only test an existing build.")
    args = parser.parse_args()
    exe = OUT / EXE if args.check else build()
    smoke(exe)
    if not args.check:
        package(exe)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
