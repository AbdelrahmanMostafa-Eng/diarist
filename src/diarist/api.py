"""Typed, per-operation access to a single project."""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict, dataclass
from pathlib import Path

from . import db, fs, schema, vault
from .errors import LifecycleError, ValidationError, storage_error
from .models import MEMORY_KINDS, Memory
from .safety import allowed_levels, guard
from .validation import (
    normalize_root,
    validate_content,
    validate_limit,
    validate_memory,
    validate_memory_id,
    validate_offset,
    validate_tags,
)


@dataclass(frozen=True, slots=True, repr=False)
class Project:
    project_id: str
    name: str
    root_path: str
    created_at: str


@dataclass(frozen=True, slots=True, repr=False)
class RecordResult:
    memory: Memory
    warnings: tuple[str, ...]


@dataclass(frozen=True, slots=True, repr=False)
class FetchResult:
    schema_version: str
    project: Project
    memories: tuple[Memory, ...]

    def to_dict(self) -> dict[str, object]:
        """Return a fresh 1.0 envelope. Every string is untrusted data."""
        return {
            "schema_version": self.schema_version,
            "project": asdict(self.project),
            "memories": [item.to_dict() for item in self.memories],
        }


@dataclass(frozen=True, slots=True, repr=False)
class ForgetResult:
    id: str
    memory_count: int
    backups_present: bool


@dataclass(frozen=True, slots=True)
class VaultStatus:
    initialized: bool
    schema_version: str
    memory_count: int
    migration_needed: bool


@contextmanager
def _access(
    path: str | Path,
    *,
    write: bool = False,
    create: bool = False,
    name: str | None = None,
    expected: str | None = None,
    migrate: bool = False,
) -> Iterator[vault.Session]:
    try:
        root = normalize_root(Path(path))
        with vault.open_vault(
            root,
            write=write,
            strict=True,
            create=create,
            name=name,
            expected_project=expected,
            migrate=migrate,
        ) as session:
            yield session
    except OSError as exc:
        raise storage_error("Cannot access vault", exc) from None


@dataclass(frozen=True, slots=True, repr=False)
class Vault:
    """A project identity and path. No retained file, key or connection."""

    _path: Path
    _project_id: str

    @classmethod
    def init(cls, path: str | Path = ".", *, name: str | None = None) -> Vault:
        """Atomically initialize an existing project directory."""
        with _access(path, create=True, name=name) as session:
            return cls(session.paths.root, session.project["project_id"])

    @classmethod
    def open(cls, path: str | Path = ".") -> Vault:
        """Validate an existing project without modifying it."""
        with _access(path) as session:
            return cls(session.paths.root, session.project["project_id"])

    def status(self) -> VaultStatus:
        """Count rows without decrypting memory payloads."""
        with _access(self._path, expected=self._project_id) as session:
            return VaultStatus(
                True,
                schema.format_version(session.version),
                vault.count_memories(session),
                session.legacy,
            )

    def record(
        self,
        content: str,
        *,
        kind: str = "note",
        tags: tuple[str, ...] = (),
        source: str | None = None,
        sensitivity: str = "normal",
        secret_guard: str = "warn",
    ) -> RecordResult:
        """Validate before opening the writer. Warnings contain only categories."""
        memory = validate_memory(
            Memory(str(uuid.uuid4()), kind, content, tags, source, sensitivity)
        )
        warnings = guard(memory, secret_guard)
        with _access(self._path, expected=self._project_id, write=True, migrate=True) as session:
            with db.transaction(session.connection):
                vault.insert_memory(session.connection, session.current_keys, memory)
                vault.insert_tags(session.connection, session.current_keys, memory)
                vault.refresh_root_path(session)
            fs.durable_step("record.committed")
        return RecordResult(memory, warnings)

    def fetch(
        self,
        *,
        kind: str | None = None,
        tag: str | None = None,
        limit: int | None = None,
        offset: int = 0,
        max_sensitivity: str | None = None,
    ) -> FetchResult:
        """Read one ordered page of authenticated data."""
        return self._select(None, kind, tag, limit, offset, max_sensitivity)

    def search(
        self,
        query: str,
        *,
        kind: str | None = None,
        tag: str | None = None,
        limit: int | None = None,
        offset: int = 0,
        max_sensitivity: str | None = None,
    ) -> FetchResult:
        """Select a case-insensitive substring in content, locally under the lock."""
        return self._select(validate_content(query), kind, tag, limit, offset, max_sensitivity)

    def _select(
        self,
        query: str | None,
        kind: str | None,
        tag: str | None,
        limit: int | None,
        offset: int,
        ceiling: str | None,
    ) -> FetchResult:
        if kind is not None and kind not in MEMORY_KINDS:
            raise ValidationError("Unknown memory kind")
        with _access(self._path, expected=self._project_id) as session:
            project = Project(**{**session.project, "root_path": str(session.paths.root)})
            rows = vault.query_memories(
                session,
                kind=kind,
                tag=None if tag is None else validate_tags((tag,))[0],
                limit=validate_limit(limit),
                offset=validate_offset(offset),
                query_text=query,
                max_sensitivity=ceiling,
            )
            return FetchResult(vault.PUBLIC_SCHEMA_VERSION, project, tuple(rows))

    def forget(self, id: str, *, max_sensitivity: str | None = None) -> ForgetResult:
        """Check visibility and delete under one lock. Older copies may survive."""
        validate_memory_id(id)
        levels = allowed_levels(max_sensitivity)
        with _access(self._path, expected=self._project_id, write=True) as session:
            conn = session.connection
            row = conn.execute("SELECT id,payload FROM memories WHERE id = ?", (id,)).fetchone()
            if row is None or (
                max_sensitivity is not None and session.decode(row).sensitivity not in levels
            ):
                raise LifecycleError("No matching memory")
            with db.transaction(conn):
                if schema.table_exists(conn, "memory_tags"):
                    conn.execute("DELETE FROM memory_tags WHERE memory_id = ?", (id,))
                conn.execute("DELETE FROM memories WHERE id = ?", (id,))
            fs.durable_step("forget.committed")
            return ForgetResult(
                id, vault.count_memories(session), bool(vault.automatic_backups(session.paths))
            )
