# Encrypted exchange between independent vaults

Proposed for discussion. No implementation or migration is authorized.

## Decision

A developer works offline on two computers and needs decisions made on
either one. Should a separate, opt-in package exchange encrypted events
without a Diarist account or hosted service?

## Goals and exclusions

Keep one authoritative local vault and one local lock per device. Run only
on explicit request. Send only ciphertext as application data. Never send
the live database, index, project path, name, key, log or backup. A storage
provider still observes object names, sizes, timing and client addresses.
Use opaque random names and encrypted manifests. Exclude team permissions,
background jobs and automatic resolution of conflicting content.

## Options

- A Git remote offers history and familiar review of object counts. Old
  encrypted objects can persist across clones. Use a dedicated repository
  with generic commit metadata and no project checkout.
- A shared directory needs no protocol adapter. Treat partial files,
  duplicates and reordered listings as normal. Publish complete immutable
  objects and verify them before use.
- An S3-compatible bucket supports independent object transfer. Credential
  scope, retention and listing behavior need per-provider qualification.
- Decline sync and transfer backups manually. This is simpler but archives
  contain the key and cannot reconcile divergent edits.

Sharing one live SQLite directory over NFS or SMB remains unsupported.
A remote never participates in locking or transaction recovery.

## Threat model and conflicts

Assume storage can withhold, replay, truncate, reorder or substitute data.
Use reviewed authenticated encryption from cryptography and a separate
random exchange key. Authenticate the vault namespace, device, epoch,
operation ID, causal parents and payload together. Reject wrong namespaces,
unknown epochs, duplicate IDs with unequal contents and invalid sizes.
Do not trust a provider clock. Remember the last accepted heads locally.
Hiding a branch from a fresh device is still possible.

Enroll by transferring the exchange key and checking a checkpoint over
an independent trusted channel. Never derive it from storage credentials.
Every holder can forge events. Before supporting untrusted team members
require a separately reviewed device identity design. On loss, revoke
storage access, issue a new epoch and distribute fresh keys to retained
devices. Previous ciphertext remains accessible with old keys.

Unrelated inserts commute. Identical events replay once. Preserve divergent
values as conflicts and require an explicit resolution with both parents.
A delete creates an authenticated tombstone. It suppresses older copies.
A concurrent edit stays quarantined until the owner resolves it. Retain
tombstones until all enrolled devices acknowledge their heads. Retire a
lost device explicitly and require a fresh enrollment before rejoining.

## Security model delta

Relative to [the local model](../security-model.md), the following changes
apply only to the optional package.

- Network exposure expands to the chosen adapter during exchange. Core stays
  offline. Local account access now also exposes exchange credentials.
- Metadata leakage gains traffic analysis. The provider receives no clear
  application fields. Backup and plaintext handling rules still apply.
- Deletion gains delayed propagation and retained ciphertext. Rollback
  detection gains a local checkpoint, with no global completeness guarantee.
- Lost exchange keys prevent recovery from remote objects. Existing local
  recovery still requires a local key or private archive.

Unchanged guarantees include local payload confidentiality without the key,
authentication and row identity, index checks, Git ignore behavior, file
permissions, link rejection, archive checks, terminal escaping, serialized
local operations and crash recovery. No extra protection against privileged
users, compromised endpoints, committed keys, physical remnants or disclosure
by agents. Sensitivity remains metadata. No independent review is implied.

## Format, migration and rollback

A detached journal alone misses deletes from older clients and can diverge
on a crash. Prefer a separately approved internal schema with an outbox,
heads and tombstones committed alongside local writes. Keep network state
outside core. On explicit enrollment, lock, verify, create a verified private
backup and seed an initial snapshot in one migration transaction. Require
older readers to refuse the new format. Keep the public fetch envelope.
Disable transfer without removing local data. To downgrade, restore the
pre-enrollment backup separately and reconcile later local edits first.

## Evidence and recommendation

Test two offline devices, simultaneous deletes, interrupted publication,
invalid authentication, replay, key loss, revocation, pruning with a missing
device, rollback after restore and network capture for each adapter. Kill at
every commit and checkpoint. Require identical converged data or an explicit
conflict and no plaintext on storage.

Medium confidence in the event model. Defer implementation until deletion,
device trust and the format change receive separate approval. A demonstrated
crash-safe account of every local change without a schema change would make
a detached journal preferable.
