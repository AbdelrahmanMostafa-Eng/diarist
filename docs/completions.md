# Shell completions

Use the command for your shell. Each prints a script for review.

```text
diarist completion bash
diarist completion zsh
diarist completion fish
diarist completion powershell
```

Save the output in a trusted location. Load the reviewed file in the
matching shell. Initialize the Zsh completion system first. Regenerate
the script after changing versions.

The generator reads command names, options and literal choices from the
parser. It never reads the vault, suggests stored values or edits profiles.
Suggestions include all choices for a command, even when an option would
accept only a subset. The parser still checks arguments.

## Fetch contract

The repository contains the [fetch schema](https://github.com/AbdelrahmanMostafa-Eng/diarist/blob/main/docs/schema/fetch-1.0.json)
for Draft 2020-12 validators. Consumers should ignore additional fields and
check the version. [Envelope semantics](memory-schema.md) describe ordering
and paging, which the schema cannot enforce. Validation does not make
memory content safe to execute or follow.
