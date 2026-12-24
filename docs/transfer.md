# Inspect and transfer memories

Run these commands in the root of an initialized project. They require an existing
lock. If a journal remains after an interrupted write, use [recovery](recovery.md).

```text
diarist list --kind decision --limit 10
diarist search SQLite --tag storage --limit 1
```

List omits content. Use `diarist show ID` with an ID from a list. Show checks
that the ID is in the requested page. All three commands print labeled, escaped
data in [fetch order](memory-schema.md). Treat every field as untrusted data.
A search argument is visible in history and the process list.

Search compares a case-folded substring of content after decryption. A miss can
scan every candidate. A limit can stop a current-format scan early. Legacy
vaults are decrypted and sorted first. Writers wait for the shared lock.

## Search timings

On Windows 11 with Python 3.14.7, 10,000 short tagged decisions and nine timed
CLI processes after one warmup, the median miss took 282 ms, returning all
matches took 349 ms and returning the first match took 291 ms. Five separate
miss scans held the lock for at least 117 to 133 ms each during selection alone.
Process startup and output affect the CLI numbers. Longer text can cost more.

## Decrypted files

Use a private folder outside Git. Start with a new filename. Run import from
the project that should receive the data.

```text
diarist export out.json --format json
diarist import out.json
diarist export report.md --format markdown
diarist export memories.html --format html
```

All three files include **decrypted data at every sensitivity**. They omit vault keys.
Markdown and HTML are for reading only. Each memory is labeled and fenced in
Markdown. Use the JSON file to transfer records. None of them replaces a
[backup](backup-and-restore.md).

### Read memories in a browser

`--format html` writes one self-contained page that opens in any browser,
offline, with no server or installed software. It lists every memory with its
kind, sensitivity, time, tags and source, and offers search plus kind, tag and
sensitivity filters. Without JavaScript it still shows every memory.

Every stored field is escaped and shown as text, never as HTML, Markdown or
links. Control, format and direction characters appear as `\uXXXX` escapes,
as in compact fetch output. A Content-Security-Policy pinned to the page's own
style and script blocks every other script, style, image, font, frame, form
and connection. The page is plaintext on disk: delete it when you are done,
and remember that browser history, caches, extensions and screen sharing can
see what it shows.
Use a regular file with one link and no parent traversal. On Linux and macOS, a linked
folder in the path is followed only when you or root own it, so `/tmp` works on macOS;
on Windows, the path must not pass through a linked folder.
Only use --force to replace a previous Diarist export (JSON, Markdown or HTML). The replacement check
reads up to 64 MiB. Do not edit the destination concurrently. After a forced
stop, a private .diarist-export-* directory next to the file may hold plaintext.
Keep it private. Its ignore rule helps prevent accidental Git staging.

JSON uses export_version 1.0 and a memories array. Transfer limits are 64 MiB,
100,000 records and eight nesting levels. Unknown or duplicate fields, duplicate
IDs, noncanonical values and text invalid for new records are refused. Use
backup for legacy text outside that contract. Import into an initialized,
current-format vault. Migrate an old destination explicitly first.

Import preserves IDs and times. An identical ID and value is skipped. A different
value at an existing ID stops the entire import. Before adding rows Diarist saves
a verified pre-import archive under backups. It contains the key. All inserts
and tag updates commit together. An interrupted import can leave a completed
backup even when no records were added.
