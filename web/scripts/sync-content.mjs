// @ts-check
/**
 * Copy the repository's documentation and one-line installers into
 * web/content so the site is built and served from the same files as the repository (and so a Vercel build rooted at web/
 * needs nothing outside it).
 *
 * Generated version.json always uses LF newlines to match the Git index.
 * Comparison normalizes CRLF to LF so clean Windows checkouts pass --check
 * read-only while wrong versions or changed documents still fail.
 *
 *   node scripts/sync-content.mjs          # copy
 *   node scripts/sync-content.mjs --check  # fail if web/content is stale
 */
import { existsSync, mkdirSync, readFileSync, readdirSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const WEB = dirname(dirname(fileURLToPath(import.meta.url)));
const REPO = dirname(WEB);
const CONTENT = join(WEB, "content");

/** @param {string} text */
function normalizeNewlines(text) {
  return text.replaceAll("\r\n", "\n");
}

/**
 * @param {string} [repo]
 * @returns {Map<string, string>} target file name -> content
 */
export function sources(repo = REPO) {
  const files = new Map();
  for (const name of readdirSync(join(repo, "docs")).sort()) {
    if (name.endsWith(".md")) {
      files.set(join("docs", name), readFileSync(join(repo, "docs", name), "utf8"));
    }
  }
  files.set("CHANGELOG.md", readFileSync(join(repo, "CHANGELOG.md"), "utf8"));
  // The one-line installers are served from the site root (/install.sh, /install.ps1).
  for (const name of ["install.sh", "install.ps1"]) {
    if (existsSync(join(repo, name))) files.set(name, readFileSync(join(repo, name), "utf8"));
  }
  const init = readFileSync(join(repo, "src", "diarist", "__init__.py"), "utf8");
  const match = init.match(/__version__ = "([^"]+)"/);
  if (!match) throw new Error("version not found in src/diarist/__init__.py");
  files.set("version.json", JSON.stringify({ version: match[1] }, null, 2) + "\n");
  return files;
}

/**
 * @param {{ repo?: string; content?: string; check?: boolean; log?: (msg: string) => void }} [options]
 * @returns {string[]}
 */
export function syncContent(options = {}) {
  const repo = options.repo ?? REPO;
  const contentDir = options.content ?? join(repo, "web", "content");
  const check = options.check ?? false;
  const log = options.log ?? console.log;
  /** @type {string[]} */
  const stale = [];
  for (const [name, expected] of sources(repo)) {
    const target = join(contentDir, name);
    const current = existsSync(target) ? readFileSync(target, "utf8") : null;
    const matches = check && current !== null
      ? normalizeNewlines(current) === normalizeNewlines(expected)
      : current === expected;
    if (matches) {
      continue;
    }
    if (check) {
      stale.push(name);
    } else {
      mkdirSync(dirname(target), { recursive: true });
      writeFileSync(target, expected);
      log(`synced ${name}`);
    }
  }
  return stale;
}

const isMain = process.argv[1] !== undefined && resolve(process.argv[1]) === fileURLToPath(import.meta.url);
if (isMain) {
  const check = process.argv.includes("--check");
  const stale = syncContent({ repo: REPO, content: CONTENT, check });
  if (check && stale.length) {
    console.error(`web/content is stale (${stale.join(", ")}); run npm run sync`);
    process.exit(1);
  }
}
