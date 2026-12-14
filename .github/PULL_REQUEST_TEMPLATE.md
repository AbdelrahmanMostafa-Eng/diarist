## Problem and change

What problem does this solve? Describe the change and link the issue if there is one.

## Compatibility and security

How does this affect existing vaults, backups, CLI output and callers? Describe any change to key handling, permissions or exposed data. If either impact is absent, say why. Use the [private reporting contact](https://github.com/AbdelrahmanMostafa-Eng/diarist/security/policy) for undisclosed vulnerabilities.

## Test evidence

List the commands you ran, the platform and the results. Identify any checks still pending.

- [ ] Ruff formatting and lint checks
- [ ] mypy for Linux, Windows and macOS
- [ ] Non-slow tests with at least 98% coverage
- [ ] Slow tests
- [ ] Generated CLI reference check
- [ ] Dependency audit with `pip-audit --skip-editable`
- [ ] Checked the issue, commits and reviews against the Unreleased changelog entry. Each contributor is credited for their work according to their disclosure preference.
- [ ] For changes to the docs or changelog, the [website checks](https://github.com/AbdelrahmanMostafa-Eng/diarist/blob/main/web/README.md#checks-run-in-ci)

The [contributor guide](https://github.com/AbdelrahmanMostafa-Eng/diarist/blob/main/CONTRIBUTING.md#required-checks) lists the commands.
