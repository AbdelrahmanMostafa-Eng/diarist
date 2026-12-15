# A read-only local viewer

Proposed for discussion. No implementation or migration is authorized.

## Decision

People reviewing a project need to browse memories without a terminal.
Is temporary browser access worth extending the plaintext boundary?

## Goals and exclusions

Offer one short-lived, explicitly started process in a separate package.
Open one project through the public API and enforce a fixed normal ceiling
by default. Exclude editing, repair, migration, key access in the browser,
remote access, telemetry, background startup and any network change in core.

## Options

A static export is simple but leaves decrypted files. A native desktop
viewer avoids a listening port but requires platform-specific distribution.
A loopback viewer can reuse a browser and ship a small local interface.
It must defend against hostile websites, extensions and other local clients.
Prefer the native option if the browser boundary cannot be tested.

## Threat model and proposed controls

Bind only a numeric loopback address on an ephemeral port. Abort if that
fails. Never listen on wildcard or accept forwarded host information.
Check the exact Host on every request and exact Origin on browser API
requests. Reject cross-origin reads and preflight requests. A loopback
address alone does not authenticate the user.

Require a one-use, short-lived pairing secret delivered through the
controlling terminal. Keep it out of process arguments, URLs, cookies,
logs and persistent browser storage. Exchange it for a memory-only session
credential. Expire on idle or explicit exit. Serve only bundled assets and
an authenticated read API with fixed routes and bounded pages. No arbitrary
paths or file downloads. Return generic errors and suppress access logs.

Use text nodes for every stored field. Never interpret HTML, Markdown,
links or instructions. Escape terminal and direction controls. Prohibit
framing, inline code, external resources and caching. Limit connections
to the viewer itself. Exclude service workers. A browser extension, screen
capture or other code running as the user may still see plaintext. Keep
the browser out of shared sessions.

## Disk and compatibility

No format change, migration or browser-side database. Use a strict read
operation per page, release the lock before rendering and refuse any
recovery state. Show a safe CLI action for unsupported vaults. Support
only versions accepted by the public reader. A page may become stale
between calls. Stop the process and remove the optional package to roll
back. Closing a tab cannot guarantee erasure of browser memory.

## Test plan and recommendation

Use disposable profiles and vaults on all supported systems. Verify bound
interfaces, host and origin refusal, missing and expired credentials,
session isolation, no external requests, no secrets in URLs or logs and
absence of vault writes. Exercise hostile text, keyboard navigation,
screen readers, concurrent rotation, interrupted startup and idle exit.
Compare hashes, permissions and modification times before and after.

Medium confidence in read-only scope, low confidence in browser isolation.
Defer shipping until an independent review validates pairing and origin
checks. Prefer a native renderer if plaintext remains in a browser profile.
