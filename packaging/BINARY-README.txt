Diarist - local, encrypted memory for AI agents
https://diarist-agents.vercel.app

This archive holds a single executable, "diarist" ("diarist.exe" on Windows).
It includes Python and everything Diarist needs; nothing else is required.

Put it in a folder on your PATH, then in a project folder run:

    diarist init . --name "My Project"
    diarist record "Use SQLite for local storage" --kind decision
    diarist fetch . --pretty
    diarist export memories.html --format html

The vault lives in .diarist/ inside the project. Its key is stored next to
the database, so anyone who can read that folder can read the memories.
Read the security model before storing anything sensitive:
https://github.com/AbdelrahmanMostafa-Eng/diarist/blob/main/docs/security-model.md

Check the download against the .sha256 file published with the release.
MIT license. See LICENSE.
