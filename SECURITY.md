# Security policy

## Report a vulnerability

Email the maintainer privately at [abdelrahmanmostafa.eng@outlook.com](mailto:abdelrahmanmostafa.eng@outlook.com). Keep the details out of public issues, discussions and pull requests.

Include the Diarist version, operating system, affected command, what you observed and who could be affected. If an example helps, use a disposable project with invented data. Never send a vault, backup, key or decrypted memory.

The maintainer aims to acknowledge the report on receipt, confirm which versions are affected and agree on a disclosure plan with you. For a confirmed vulnerability, the aim is to ship a tested fix in the next security or patch release and let you know when it is available.

## Supported versions

Security fixes target the current Diarist release, [2.0.0 on PyPI](https://pypi.org/project/diarist/2.0.0/). Users of earlier Agent-Vault releases should follow the [upgrade instructions](README.md#upgrading-from-agent-vault). If the problem concerns an older vault or backup, include the version that created it.

## Security model

Diarist has not had an independent security review. The [security model](docs/security-model.md) explains what vault encryption protects, what is visible without the key and why a backup must be kept private.
