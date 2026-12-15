# Doctor

Run these commands in a project directory.

```text
diarist doctor
diarist doctor --json
```

Both commands report the runtime, storage location, likely locking behavior,
permissions, Git exposure and pending migration. JSON findings contain code,
severity, message and fix. An error or incomplete required inspection exits 1.
Warnings alone exit 0. Usage errors exit 2 and Ctrl+C exits 130.

Doctor uses an existing shared lock and reads schema metadata. It never opens
the key for its contents, decrypts records or repairs the vault. A persistent
lock file is normal. Never delete it to clear contention. Old temporary
directories can belong to a slow writer. Check for active processes first.

A mount type is a clue. A local lock cannot establish that a second machine
honors it. Container mounts and WSL can hide the backing storage. Unknown
storage, unavailable Git and conditional ignore coverage need manual review.
Use a local disk and keep live vaults off NFS and SMB.

For a missing lock, check the project path first. The existing status command
can create a lock and apply Git protection on writable storage. See
[recovery](recovery.md) before inspecting an interrupted operation further.
The report includes a local path. Review it before sharing.
