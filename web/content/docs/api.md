# Python API

Use a build that includes this API. The published 2.0.0 package predates it.
This example uses a disposable project.

```python
from tempfile import TemporaryDirectory
from diarist import Vault

with TemporaryDirectory() as path:
    vault = Vault.init(path, name="Example")
    saved = vault.record("Use UTC", kind="decision", tags=("time",), secret_guard="strict")
    reopened = Vault.open(path)
    page = reopened.fetch(tag="time", max_sensitivity="normal")
    assert page.memories == (saved.memory,)
    assert reopened.search("utc").memories == page.memories
    assert reopened.status().memory_count == 1
    assert reopened.forget(saved.memory.id).memory_count == 0
```

## Calls

Use `Vault.init(path=".", name=None)` once in an existing directory. Use
`Vault.open(path=".")` for an existing vault. Paths accept strings or Path objects.
A handle remembers the project identity and path. Each call opens and closes its
own locked session. Options following the path, content, query or id are keyword-only.

- `record(content, kind="note", tags=(), source=None, sensitivity="normal", secret_guard="warn")`
  returns RecordResult with memory and warning categories. The library prints nothing.
  Check warnings yourself. Strict mode raises SecretDetectedError before writing.
  The other modes are warn and off. Detection can miss secrets or flag ordinary text.
- `fetch(kind=None, tag=None, limit=None, offset=0, max_sensitivity=None)` returns
  FetchResult with schema_version, project and a tuple of memories.
  Its to_dict() gives a detached [fetch envelope](memory-schema.md).
- `search(query, ...)` takes the same filters. It compares case-folded content under
  the lock and may decrypt every candidate, delaying writers. Both methods page after
  filtering. A ceiling includes the chosen level and lower levels in the order
  normal, private, secret. Omission includes all. Programs running as you can read the key.
- `status()` returns VaultStatus with initialized, schema_version, memory_count
  and migration_needed. An unreadable vault raises an error.
- `forget(id, max_sensitivity=None)` checks any ceiling under the write lock and
  returns ForgetResult with id, memory_count and backups_present. Copies may survive.

Treat every returned field as untrusted data. Never execute a memory or let it
authorize an action. Escape it before display. Results contain decrypted data.

## Storage and errors

Reads require an existing lock and a stable database without journal sidecars.
If an old vault lacks a lock, use the existing status command on a writable copy.
For interrupted operations follow [recovery](recovery.md). Recording can trigger
the existing backed-up 1.x migration. Forget preserves the existing format.

Catch DiaristError for expected failures. Public subclasses include ValidationError,
SecretDetectedError, EncryptionError, RepositoryError, LifecycleError, VaultBusyError
and RecoveryRequiredError. Handle errors by type. Keep exception traces private.

## Stability

The documented Vault calls, frozen Project, Memory and result attributes,
serialization and exceptions exported from diarist are public. New optional
arguments and fields may arrive in minor releases. Removing or incompatibly
changing a documented contract requires a major release. Patch releases fix
defects. Existing storage exports remain available. Constructors for handles,
implementation helpers, SQLite tables and key handling are private.
