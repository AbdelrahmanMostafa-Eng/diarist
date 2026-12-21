// @ts-check
/**
 * Focused checks for scripts/sync-content.mjs across LF and CRLF checkouts.
 *
 *   node tests/sync-content.mjs
 */
import { execFileSync } from "node:child_process";
import { mkdtempSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { syncContent } from "../scripts/sync-content.mjs";

/** @param {string} root @param {string} rel @param {string} text */
function write(root, rel, text) {
  const full = join(root, rel);
  mkdirSync(dirname(full), { recursive: true });
  writeFileSync(full, text, "utf8");
}

/** @param {string} root @param {"\n" | "\r\n"} eol @param {string} [contentVersion] */
function seedRepo(root, eol, contentVersion = "2.1.0") {
  const doc = `# Guide${eol}${eol}Line one.${eol}`;
  const changelog = `# Changelog${eol}${eol}## Unreleased${eol}`;
  const versionJson = `{${eol}  "version": "${contentVersion}"${eol}}${eol}`;
  write(root, "src/diarist/__init__.py", `__version__ = "2.1.0"${eol}`);
  write(root, "docs/guide.md", doc);
  write(root, "CHANGELOG.md", changelog);
  write(root, "web/content/docs/guide.md", doc);
  write(root, "web/content/CHANGELOG.md", changelog);
  write(root, "web/content/version.json", versionJson);
}

/** @type {string[]} */
const problems = [];

/** @param {string} name @param {string[]} actual @param {string[]} expected */
function expectStale(name, actual, expected) {
  if (JSON.stringify(actual) !== JSON.stringify(expected)) {
    problems.push(`${name}: got ${JSON.stringify(actual)}, expected ${JSON.stringify(expected)}`);
  }
}

const canonicalVersion = '{\n  "version": "2.1.0"\n}\n';
const base = mkdtempSync(join(tmpdir(), "sync-content-"));
try {
  // 1. Clean LF checkout passes read-only check.
  const lfRepo = join(base, "lf");
  seedRepo(lfRepo, "\n");
  expectStale("clean LF checkout", syncContent({ repo: lfRepo, check: true }), []);

  // 2. Clean CRLF checkout passes read-only check without rewriting version.json.
  const crlfRepo = join(base, "crlf");
  seedRepo(crlfRepo, "\r\n");
  const versionPath = join(crlfRepo, "web/content/version.json");
  const beforeBytes = readFileSync(versionPath);
  expectStale("clean CRLF checkout", syncContent({ repo: crlfRepo, check: true }), []);
  if (!readFileSync(versionPath).equals(beforeBytes)) {
    problems.push("clean CRLF checkout: --check modified web/content/version.json");
  }

  // 3. Wrong version fails under both LF and CRLF.
  const wrongLf = join(base, "wrong-lf");
  seedRepo(wrongLf, "\n", "2.0.0");
  expectStale("wrong version (LF)", syncContent({ repo: wrongLf, check: true }), ["version.json"]);

  const wrongCrlf = join(base, "wrong-crlf");
  seedRepo(wrongCrlf, "\r\n", "2.0.0");
  expectStale("wrong version (CRLF)", syncContent({ repo: wrongCrlf, check: true }), ["version.json"]);

  // 4. Changed doc or changelog fails.
  const changedDoc = join(base, "changed-doc");
  seedRepo(changedDoc, "\r\n");
  write(changedDoc, "docs/guide.md", "# Guide\r\n\r\nUpdated.\r\n");
  expectStale("changed doc", syncContent({ repo: changedDoc, check: true }), [join("docs", "guide.md")]);

  const changedChangelog = join(base, "changed-changelog");
  seedRepo(changedChangelog, "\r\n");
  write(changedChangelog, "CHANGELOG.md", "# Changelog\r\n\r\nNew entry.\r\n");
  expectStale("changed changelog", syncContent({ repo: changedChangelog, check: true }), ["CHANGELOG.md"]);

  // 5. Sync mode writes version.json with LF newlines.
  const writeRepo = join(base, "write");
  seedRepo(writeRepo, "\r\n", "2.0.0");
  syncContent({ repo: writeRepo, check: false, log: () => {} });
  const written = readFileSync(join(writeRepo, "web/content/version.json"), "utf8");
  if (written !== canonicalVersion) {
    problems.push(`write mode: unexpected version.json bytes ${JSON.stringify(written)}`);
  }

  // 6. The CLI rewrites a correct-version CRLF file to canonical LF in write mode.
  const cliRepo = join(base, "cli-write");
  seedRepo(cliRepo, "\r\n");
  const script = join("web", "scripts", "sync-content.mjs");
  write(cliRepo, script, readFileSync(new URL("../scripts/sync-content.mjs", import.meta.url), "utf8"));
  execFileSync(process.execPath, [join(cliRepo, script)], { cwd: cliRepo, timeout: 10_000 });
  const rewritten = readFileSync(join(cliRepo, "web/content/version.json"), "utf8");
  if (rewritten !== canonicalVersion) {
    problems.push("CLI write mode left a correct-version CRLF file without canonical LF newlines");
  }
} finally {
  rmSync(base, { recursive: true, force: true });
}

if (problems.length) {
  console.error(problems.join("\n"));
  process.exit(1);
}
console.log("sync-content: clean LF and CRLF checkouts pass read-only; wrong version and changed docs fail; sync writes LF version.json");
