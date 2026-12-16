# Key sources for CI and personal devices

Proposed for discussion. No implementation or migration is authorized.

## Decision

Containers need keys after restart, while laptop users may want a second
barrier if a project directory leaks. Decide whether to support external
key providers and how a user could recover a backup without the original host.

## Goals and boundaries

Keep today's adjacent key as the default. Choose exactly one provider at
enrollment. Fail closed when it is absent, locked or wrong. Never probe a
project for a provider executable, prompt in unattended jobs, accept a key
as a command argument or silently create a replacement. Exclude escrow,
remote key servers and custom cryptography.

## Options and threats

- A CI secret injected into an environment variable is easy to automate.
  Child processes, diagnostics and untrusted build steps may read it.
  Restrict it to one trusted job. Prefer an ephemeral private mounted key
  if the runner can supply one. Never expose either to unreviewed builds.
- A passphrase can unlock a wrapped random master key. Use a reviewed
  memory-hard derivation from cryptography with independent random salt,
  bounded stored parameters and authenticated wrapping. Require an offline
  guessing review and measured resource limits on every supported system.
  Change a passphrase by rewrapping. Weak passphrases remain a risk.
- An optional, separately installed OS keychain adapter can store a random
  wrapping key indexed by vault identity. It adds unlock prompts, platform
  maintenance and a recovery problem on device loss. Refuse insecure fallback
  stores. Same-account software may still obtain plaintext.

A copied database without the provider should remain unusable. Administrators,
malicious jobs, memory dumps and a compromised unlocked account remain threats.
Validate the existing fingerprint before using any supplied master key.

## Disk, rotation and recovery

External mode must remove dependence on a plaintext context.key. A new
internal version would identify the provider and authenticated wrapper.
Store no external secret in metadata. For environment mode, accept a
wrapping key so a local master rotation need not edit the parent environment.
Do not support direct replacement of a live environment master during rotation.

Under the exclusive lock verify the old vault, create and test a private
pre-migration backup and check the new provider twice. Commit the wrapper,
version and fingerprint transactionally. Retire the adjacent key only after
a successful reopen. An interrupted transition must resume explicitly,
without falling back to the old provider. Warn that old keys and backups
survive. Require older readers to refuse the new version.

Keep rotate-key as full master rotation with re-encryption and reindexing.
Commit the new wrapped master in the same transaction. Provider rotation is
a separate operation. Require a separately versioned archive that carries
only wrapped material and names the required provider. Refuse legacy
self-contained backup creation in external mode. Verify a recovery copy
on another host before retiring a provider. Rollback restores the original
private archive to a new location and loses subsequent changes unless copied.

## Tests and recommendation

Test wrong, missing and locked providers, malicious parameters, no terminal,
child environment isolation, clean diagnostics, restore on a second host,
lost credentials, interrupted rotation and refusal by every old binary.
Verify no raw keys in new archives or staging files.

High confidence in retaining the default. Defer external mode until users
accept a backup that requires a second secret. Evidence of unattended
cross-platform recovery and an independently reviewed wrapper would justify
starting with the environment provider.
