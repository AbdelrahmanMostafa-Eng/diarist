#!/bin/sh
# Install the standalone Diarist executable on Linux or macOS. No Python needed.
#
#   curl -fsSL https://diarist-agents.vercel.app/install.sh | sh
#
# Environment variables:
#   DIARIST_VERSION       a release such as 2.2.0 (default: the latest release)
#   DIARIST_INSTALL_DIR   where to put the executable (default: ~/.local/bin)
#   DIARIST_DOWNLOAD_BASE a mirror of the release files (default: GitHub releases)
#
# The archive is checked against the release's SHA256SUMS before anything is
# installed. Nothing outside DIARIST_INSTALL_DIR is changed, and no shell
# profile is edited.
set -eu

repo="https://github.com/AbdelrahmanMostafa-Eng/diarist"
install_dir="${DIARIST_INSTALL_DIR:-$HOME/.local/bin}"

say() { printf '%s\n' "diarist-install: $*" >&2; }
fail() { say "error: $*"; exit 1; }

case "$(uname -s)" in
  Linux) os=linux ;;
  Darwin) os=macos ;;
  *) fail "unsupported system $(uname -s). Use 'pipx install diarist' instead." ;;
esac
case "$(uname -m)" in
  x86_64 | amd64) arch=x86_64 ;;
  aarch64 | arm64) if [ "$os" = macos ]; then arch=arm64; else arch=aarch64; fi ;;
  *) fail "unsupported processor $(uname -m). Use 'pipx install diarist' instead." ;;
esac

if [ -n "${DIARIST_DOWNLOAD_BASE:-}" ]; then
  base="$DIARIST_DOWNLOAD_BASE"
elif [ -n "${DIARIST_VERSION:-}" ]; then
  base="$repo/releases/download/v${DIARIST_VERSION#v}"
else
  base="$repo/releases/latest/download"
fi
archive="diarist-$os-$arch.tar.gz"

if command -v curl >/dev/null 2>&1; then
  fetch() { curl -fsSL --proto '=https,file' --proto-redir '=https' -o "$2" "$1"; }
elif command -v wget >/dev/null 2>&1; then
  fetch() { wget -q -O "$2" "$1"; }
else
  fail "curl or wget is required"
fi
if command -v sha256sum >/dev/null 2>&1; then
  digest() { sha256sum "$1" | cut -d ' ' -f 1; }
elif command -v shasum >/dev/null 2>&1; then
  digest() { shasum -a 256 "$1" | cut -d ' ' -f 1; }
else
  fail "sha256sum or shasum is required to verify the download"
fi

tmp="$(mktemp -d)"
trap 'rm -rf "$tmp"' EXIT INT TERM

say "downloading $archive"
fetch "$base/$archive" "$tmp/$archive" || fail "could not download $base/$archive"
fetch "$base/SHA256SUMS" "$tmp/SHA256SUMS" || fail "could not download $base/SHA256SUMS"

expected="$(awk -v name="$archive" '{ sub(/\r$/, "") } $2 == name || $2 == "*" name { print $1 }' "$tmp/SHA256SUMS")"
[ -n "$expected" ] || fail "SHA256SUMS has no entry for $archive"
actual="$(digest "$tmp/$archive")"
[ "$expected" = "$actual" ] || fail "checksum mismatch for $archive; nothing was installed"
say "checksum verified"

mkdir -p "$tmp/unpacked"
tar -xzf "$tmp/$archive" -C "$tmp/unpacked" diarist
mkdir -p "$install_dir"
# Replace atomically so a running copy is never half-written.
cp "$tmp/unpacked/diarist" "$install_dir/.diarist.new"
chmod 755 "$install_dir/.diarist.new"
mv -f "$install_dir/.diarist.new" "$install_dir/diarist"

say "installed $("$install_dir/diarist" --version) to $install_dir/diarist"
case ":$PATH:" in
  *":$install_dir:"*) ;;
  *) say "add $install_dir to your PATH, for example: export PATH=\"$install_dir:\$PATH\"" ;;
esac
say "get started: cd your-project && diarist init . && diarist record \"First decision\""
