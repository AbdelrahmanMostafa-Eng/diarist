"""Versioned plaintext transfer, independent of project paths and credentials."""

from __future__ import annotations

import json
import re
from pathlib import Path

from . import archive, db, fs, vault, viewer
from .errors import ValidationError
from .gitguard import exposed_to_git
from .lifecycle import check_backup_destination
from .models import Memory
from .output import emit_warning
from .validation import validate_memory_dict

MAX_BYTES = 64 * 1024 * 1024
MAX_ROWS = 100_000
_HEADER = "# Decrypted Diarist memories\n"
_FIELDS = {"id", "kind", "tags", "content", "source", "sensitivity", "created_at"}


class TransferError(ValidationError):
    """Input does not match the export contract."""


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    if len(result) != len(pairs):
        raise TransferError("Duplicate JSON key")
    return result


def _check_depth(data: bytes) -> None:
    depth = 0
    quoted = escaped = False
    for b in data:
        if escaped:
            escaped = False
        elif quoted and b == 92:
            escaped = True
        elif b == 34:
            quoted = not quoted
        elif not quoted and b in b"[{":
            depth += 1
            if depth > 8:
                raise TransferError("JSON nesting exceeds eight levels")
        elif not quoted and b in b"]}":
            depth -= 1


def decode(data: bytes) -> dict[str, Memory]:
    if len(data) > MAX_BYTES:
        raise TransferError("Transfer exceeds 64 MiB")
    _check_depth(data)
    try:
        document = json.loads(data.decode("utf8"), object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        raise TransferError("Invalid transfer JSON") from None
    if (
        not isinstance(document, dict)
        or set(document) != {"export_version", "memories"}
        or document["export_version"] != "1.0"
        or not isinstance(document["memories"], list)
        or len(document["memories"]) > MAX_ROWS
    ):
        raise TransferError("Expected a Diarist 1.0 export of at most 100000 memories")
    result = {}
    for item in document["memories"]:
        if not isinstance(item, dict) or set(item) != _FIELDS:
            raise TransferError("Unexpected memory fields")
        try:
            memory = validate_memory_dict(item)
        except ValidationError:
            raise TransferError("Invalid memory fields, kind or sensitivity") from None
        if memory.to_dict() != item or memory.id in result:
            raise TransferError("Duplicate ID or noncanonical memory")
        result[memory.id] = memory
    return result


def fenced_json(value: object) -> str:
    text = json.dumps(value, ensure_ascii=True)
    fence = chr(96) * max(3, 1 + max(map(len, re.findall(chr(96) + "+", text)), default=0))
    return f"{fence}json\n{text}\n{fence}"


def display(rows: tuple[Memory, ...], *, brief: bool = False, markdown: bool = False) -> str:
    lines = []
    for row in rows:
        fields = row.to_dict()
        if brief:
            del fields["content"]
        text = fenced_json(fields) if markdown else json.dumps(fields, ensure_ascii=True)
        lines.append("Untrusted memory data\n" + text)
    return "\n\n".join(lines)


def encode(rows: tuple[Memory, ...], *, markdown: bool = False) -> bytes:
    if markdown:
        return (_HEADER + "\n" + display(rows, markdown=True) + "\n").encode("ascii")
    data = json.dumps(
        {"export_version": "1.0", "memories": [m.to_dict() for m in rows]}, ensure_ascii=True
    ).encode("ascii")
    decode(data)
    return data


def export_file(
    root: Path, path: Path, *, markdown: bool = False, force: bool, html: bool = False
) -> int:
    emit_warning("Export contains decrypted memories. Keep the file private and outside Git.")
    with (
        fs.external_file(path) as target,
        vault.open_vault(root, write=False, strict=True) as session,
    ):
        check_backup_destination(target.path, session.paths)
        existing = target.info()
        if existing:
            if not force:
                raise TransferError("Export file exists. Use --force to replace an export")
            previous = target.read(MAX_BYTES)
            if not previous.startswith((_HEADER.encode(), viewer.HTML_HEADER.encode())):
                decode(previous)
        rows = tuple(vault.query_memories(session, kind=None, tag=None, limit=None, offset=0))
        data = viewer.render(rows) if html else encode(rows, markdown=markdown)
        if exposed_to_git(target.path):
            emit_warning("Git can include the decrypted file")
        target.publish(data, existing)
        return len(rows)


def import_file(root: Path, path: Path) -> dict[str, int]:
    with fs.external_file(path) as source:
        requested = decode(source.read(MAX_BYTES))
    with vault.open_vault(
        root, write=True, strict=True, migrate=False, maintenance=False
    ) as session:
        if session.legacy:
            raise TransferError("Run diarist migrate before importing into this vault")
        conn = session.connection
        missing = []
        for item in requested.values():
            row = conn.execute("SELECT id,payload FROM memories WHERE id=?", (item.id,)).fetchone()
            if row is None:
                missing.append(item)
            elif session.decode(row) != item:
                raise TransferError("Existing memory ID has different data")
        if missing:
            vault.protect_storage(session.paths)
            archive.write_internal_backup(session.paths, session.master, "pre-import")
            fs.durable_step("import.backup")
            with db.transaction(conn):
                for item in missing:
                    vault.insert_memory(conn, session.current_keys, item)
                    vault.insert_tags(conn, session.current_keys, item)
                vault.refresh_root_path(session)
            fs.durable_step("import.committed")
        return {"added": len(missing), "skipped": len(requested) - len(missing)}
