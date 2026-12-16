# Explicit access to a personal vault

Proposed for discussion. No implementation or migration is authorized.

## Decision

A developer repeats accessibility preferences across projects. Can they
reuse them while keeping personal context out of unfamiliar repositories?

## Goals and non-goals

Offer one optional personal store per OS account. Preserve the default
project behavior, current encryption and one-vault operation semantics.
Exclude implicit inheritance, cross-vault search, team sharing, automatic
copying and any repository-controlled choice of personal store.

## Options

- Keep an ordinary private project elsewhere and pass its path explicitly.
  This works today but every integration must manage that path.
- Add an explicit user scope. Resolve a private account data directory using
  trusted OS account information. Verify the owner, ancestry and permissions.
  Require explicit initialization and show the resolved scope before writes.
  This adds discovery rules on each OS.
- Combine both stores at fetch. This is convenient but discloses personal
  facts to every project and needs a new envelope for provenance, ordering
  and collisions. Reject this option.

## Threat model and semantics

Assume a checkout can contain malicious instructions, path aliases and
configuration. Never read user scope because of project text or a missing
project vault. Ignore repository settings for personal access. Reject a
project path combined with user scope and a personal directory aliased to
a project vault. Require client consent outside the repository. Do not
advertise the personal scope to a project MCP process. Same-account software
can still read both stores. Owner permissions cannot prevent this.

Every call selects one store. IDs belong to that store. Equal IDs in two
stores do not imply identity. A contradictory preference stays visible only
in its own scope. The caller decides precedence explicitly. A scoped delete,
rotation, backup or restore must have no effect on the other scope.

## Disk and compatibility

Reuse the vault directory layout under a separate private root, with a
fresh key, project identity and lock. No schema change or automatic migration.
Old binaries can use the explicit root if compatible. They cannot infer scope.
Keep the 1.0 envelope. Create a verified private backup before any manual
transfer. Roll back by ceasing personal access. Preserve the directory for
manual recovery. Never combine two transactions or acquire two locks.

## Verification and recommendation

Use disposable home directories on three systems. Exercise unset account
paths, redirected or shared homes, links, mixed permissions, simultaneous
writers, colliding IDs, duplicate names, missing project and user vaults,
old releases and restore into the wrong scope. Check that ordinary commands,
agent setup and project tool sessions never consult the personal root.

Medium confidence in explicit selection. Keep the existing explicit path
until trusted directory resolution and client consent are demonstrated
on all three platforms. Reconsider combined reads only with a reviewed
provenance contract and per-project authorization.
