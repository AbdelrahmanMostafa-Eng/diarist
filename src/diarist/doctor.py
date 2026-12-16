"""Local metadata inspection with no key access or automatic repair."""

from __future__ import annotations

import os
import platform
import subprocess
from pathlib import Path

import cryptography

from . import fs, gitguard, schema, vault
from .errors import DiaristError, RecoveryRequiredError, VaultBusyError
from .output import emit_display, emit_json, safe_text


def diagnose(root: Path) -> list[dict[str, str]]:
    results = []

    def add(code: str, message: str, severity: str = "info", fix: str = "No action needed") -> None:
        visible = safe_text(message).encode("ascii", "backslashreplace").decode("ascii")
        results.append(dict(code=code, message=visible, severity=severity, fix=fix))

    add(
        "runtime",
        f"{platform.system()} {platform.release()}, Python {platform.python_version()}, "
        f"cryptography {cryptography.__version__}",
    )
    try:
        paths = vault.vault_paths(root)
        add("location", str(paths.storage))
        try:
            kind = fs.mount_info(paths.root)
        except (OSError, subprocess.SubprocessError):
            kind = "unknown"
        hints = []
        if "microsoft" in platform.release().lower() or "WSL_DISTRO_NAME" in os.environ:
            hints.append("possible WSL")
        if kind == "overlay" or "container" in os.environ:
            hints.append("possible container volume")
        if (
            kind.lower() not in {"ntfs", "refs", "apfs", "hfs", "ext4", "btrfs", "xfs", "tmpfs"}
            or hints
        ):
            add(
                "filesystem",
                ", ".join([kind, *hints]) + ". Lock reliability uncertain",
                "warning",
                "Use a local disk and never share a live vault across machines",
            )
        else:
            add("filesystem", kind + ". Local locking likely, not guaranteed")
        with vault.open_vault(paths, write=False, inspect_only=True) as view:
            add("lock", "Shared lock acquired. The persistent lock file is normal")
            if view.version != schema.CURRENT_VERSION:
                add(
                    "migration",
                    "Database migration pending",
                    "warning",
                    "Back up and run diarist migrate",
                )
            else:
                add("migration", "Database schema " + schema.format_version(view.version))
            for label, path in (
                ("directory", paths.storage),
                ("database", paths.db),
                ("lock_file", paths.lock),
                ("key", paths.key),
                ("pending", paths.pending_key),
            ):
                if label == "pending" and not fs.present(path):
                    continue
                if label != "directory":
                    fs.inspect_regular(path)
                if fs.permission_problem(path):
                    add(
                        label,
                        "Permissions may allow other accounts",
                        "error",
                        "Check ownership and run diarist verify --repair",
                    )
                else:
                    add(label, "Owner-only permissions")
            tracked = gitguard.tracked_vault_files(paths.root)
            if tracked:
                add(
                    "git",
                    "Vault files are tracked",
                    "error",
                    "Remove them from the index and review key exposure",
                )
            elif tracked is None:
                add(
                    "git",
                    "Git tracking unavailable",
                    "warning",
                    "Check the project before committing",
                )
            elif all(gitguard.ignored(paths.root, p) for p in (paths.key, paths.db, paths.lock)):
                add("git", "Vault files are ignored")
            else:
                add(
                    "git",
                    "Ignore coverage is incomplete",
                    "warning",
                    "Check the vault ignore rule before staging",
                )
            if any(
                vault.stale_dir(path)
                for path in vault.root_temp_dirs(paths.root)
                if not fs.is_link(path)
            ):
                add(
                    "temporary",
                    "Possibly abandoned temporary lock",
                    "warning",
                    "Check active writers before running diarist verify --repair",
                )
    except VaultBusyError:
        add("lock", "Vault is busy", "error", "Wait for the current writer to finish")
    except RecoveryRequiredError:
        add(
            "incomplete",
            "Missing lock or interrupted operation",
            "error",
            "Check the path and run diarist status on a writable copy",
        )
    except (DiaristError, OSError):
        add(
            "incomplete",
            "Inspection could not safely finish",
            "error",
            "Check the path, links, permissions and backup",
        )
    return results


def doctor(root: Path, *, as_json: bool) -> int:
    findings = diagnose(root)
    if as_json:
        emit_json({"findings": findings})
    else:
        for row in findings:
            emit_display("[{severity}] {code}  {message}. {fix}".format(**row))
    return int(any(row["severity"] == "error" for row in findings))
