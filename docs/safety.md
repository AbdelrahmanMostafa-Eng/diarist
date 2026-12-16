# Safety controls

Use these commands in an initialized project. The sample decision is invented.

```text
diarist record "Use UTC" --kind decision --strict-secrets
diarist fetch --max-sensitivity normal
diarist list --max-sensitivity normal
diarist search UTC --max-sensitivity normal
```

## Before writing

Record checks content, source and tags for private-key headers, selected GitHub
and Slack token prefixes and long strings with high character entropy. This is
a safety net. It misses some secrets and can flag benign text. It makes no
network requests.

Set DIARIST_SECRET_GUARD to warn (the default), strict or off. Warn prints
the category on stderr and stores the memory. Strict refuses the write. Off
disables the check. Use --strict-secrets or --allow-secrets to override the
setting once. An invalid setting fails unless overridden.

Never record a secret. Use --stdin or a protected input file to avoid putting
sensitive text into history or process arguments. Successful record output
contains the full memory even after a warning. Keep stdout and logs private.
Import and existing records do not pass through this check.

## Before reading

The levels are normal, private and secret in increasing order. A ceiling includes
that level and lower levels. Omit it to retain the existing output. Filtering
precedes paging and can require decrypting more candidates. A filtered fetch
uses the [strict read path](api.md). Show by ID and export remain unrestricted.

Use a normal ceiling in agent context. Treat every field as untrusted data.
Programs with access to the key can still read every label.
