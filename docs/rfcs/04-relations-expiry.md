# Superseding decisions and expiring reminders

Proposed for discussion. No implementation or migration is authorized.

## Decision

An agent retrieves an obsolete deployment decision and a reminder whose
deadline passed. Should the vault distinguish historical evidence from
current guidance without silently deleting either?

## Goals and exclusions

Represent one optional predecessor and one optional expiry instant.
Preserve history, explicit deletion, label filtering and reproducible
queries. Exclude automatic deletion, cross-project references, mutable
history, natural language dates and an implicit change to fetch.

## Options and behavior

Tags work today but cannot authenticate a typed link or validate time.
A separate relation table makes traversal cheap and exposes a graph.
Prefer optional fields sealed in the payload. A complete scan costs time
and holds the lock longer. Measure before considering an index.

Require a same-vault, existing predecessor at creation. Reject self-links,
cycles and links across sensitivity labels. Multiple successors represent
a disagreement. Return all visible tips. Never pick a winner by timestamp.
An explicit current view hides a predecessor once superseded, even if its
successor later expires. Expiry is inclusive at the recorded UTC instant.
Use one caller-specified or captured UTC instant for the whole query.
Do visibility checks before computing the graph, then filter and page.
Keep default fetch complete, including expired and superseded rows.

## Threat model

A malicious writer may hide context through false links or clock choices.
Treat relationships as untrusted statements. Require explicit confirmation
for supersession. An untrusted clock cannot authorize deletion. Use bounded
iterative graph validation. Reject inconsistent imports atomically.
Deleting a predecessor leaves a dangling reference in its successors.
Deleting the last successor can revive an obsolete predecessor if only links
are stored. Require a sealed superseded marker on the predecessor in the
same transaction and never infer revival. No marker may reveal a hidden ID.

## Format, migration and rollback

This needs explicit approval for a new internal schema. Gate every writer
and prove 1.0.0, 1.1.0 and 2.0.0 refuse the result before rollout. If any
binary writes through the gate, stop. Verify and back up under the lock,
then migrate payload validation and version in one transaction. Old rows
start with no links, no expiry and an unset marker. Verify decoded memories,
index and counts before commit. Preserve IDs, timestamps and the key.
Keep public 1.0 additions optional. Version export and restore validators
together. Downgrade by restoring the private backup separately and
reconciling later writes. Never strip relations silently.

## Tests and recommendation

Test tied and offset times, equality at expiry, a clock jumping backwards,
cycles, long chains, two concurrent successors, deletion in either order,
missing targets, hidden labels, conflicting imports and old archive restore.
Kill after backup, during migration and at commit. Compare every old field.
Measure scans and verify old binaries refuse reads and writes cleanly.

Low confidence in combining the two features. Start with an opt-in expiry
view only after format approval. Reconsider relations once users agree on
branching and permanent supersession and the deletion rules survive restore.
