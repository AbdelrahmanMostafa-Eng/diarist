# Install the standalone Diarist executable on Windows. No Python needed.
#
#   irm https://diarist-agents.vercel.app/install.ps1 | iex
#
# Environment variables:
#   DIARIST_VERSION       a release such as 2.2.0 (default: the latest release)
#   DIARIST_INSTALL_DIR   where to put diarist.exe (default: %LOCALAPPDATA%\Programs\diarist)
#   DIARIST_DOWNLOAD_BASE a mirror of the release files (default: GitHub releases)
#   DIARIST_NO_PATH       set to 1 to leave the user PATH unchanged
#
# The archive is checked against the release's SHA256SUMS before anything is
# installed. The only other change is adding the install folder to the user PATH.
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$repo = 'https://github.com/AbdelrahmanMostafa-Eng/diarist'
$installDir = if ($env:DIARIST_INSTALL_DIR) { $env:DIARIST_INSTALL_DIR } else { Join-Path $env:LOCALAPPDATA 'Programs\diarist' }

function Say([string]$message) { [Console]::Error.WriteLine("diarist-install: $message") }

$arch = $env:PROCESSOR_ARCHITECTURE
if ($arch -ne 'AMD64' -and $arch -ne 'ARM64') {
  throw "Unsupported processor $arch. Use 'pipx install diarist' instead."
}
# ARM64 Windows runs the x64 build through its built-in emulation.
$archive = 'diarist-windows-amd64.zip'

if ($env:DIARIST_DOWNLOAD_BASE) {
  $base = $env:DIARIST_DOWNLOAD_BASE
} elseif ($env:DIARIST_VERSION) {
  $base = "$repo/releases/download/v$($env:DIARIST_VERSION.TrimStart('v'))"
} else {
  $base = "$repo/releases/latest/download"
}

$tmp = Join-Path ([IO.Path]::GetTempPath()) ("diarist-install-" + [Guid]::NewGuid())
New-Item -ItemType Directory -Path $tmp | Out-Null
try {
  [Net.ServicePointManager]::SecurityProtocol = [Net.ServicePointManager]::SecurityProtocol -bor [Net.SecurityProtocolType]::Tls12
  Say "downloading $archive"
  $zip = Join-Path $tmp $archive
  $sums = Join-Path $tmp 'SHA256SUMS'
  Invoke-WebRequest -UseBasicParsing -Uri "$base/$archive" -OutFile $zip
  Invoke-WebRequest -UseBasicParsing -Uri "$base/SHA256SUMS" -OutFile $sums

  $expected = $null
  foreach ($line in Get-Content -LiteralPath $sums) {
    $fields = $line -split '\s+', 2
    if ($fields.Count -eq 2 -and $fields[1].TrimStart('*') -eq $archive) { $expected = $fields[0].ToLowerInvariant() }
  }
  if (-not $expected) { throw "SHA256SUMS has no entry for $archive" }
  $actual = (Get-FileHash -Algorithm SHA256 -LiteralPath $zip).Hash.ToLowerInvariant()
  if ($expected -ne $actual) { throw "Checksum mismatch for $archive; nothing was installed" }
  Say 'checksum verified'

  $unpacked = Join-Path $tmp 'unpacked'
  Expand-Archive -LiteralPath $zip -DestinationPath $unpacked
  New-Item -ItemType Directory -Force -Path $installDir | Out-Null
  $target = Join-Path $installDir 'diarist.exe'
  Copy-Item -LiteralPath (Join-Path $unpacked 'diarist.exe') -Destination "$target.new" -Force
  Move-Item -LiteralPath "$target.new" -Destination $target -Force

  $version = & $target --version
  Say "installed $version to $target"

  $userPath = [Environment]::GetEnvironmentVariable('Path', 'User')
  $parts = @(if ($userPath) { $userPath -split ';' | Where-Object { $_ } })
  if ($parts -notcontains $installDir) {
    if ($env:DIARIST_NO_PATH -eq '1') {
      Say "add $installDir to your PATH to run diarist from any folder"
    } else {
      [Environment]::SetEnvironmentVariable('Path', (($parts + $installDir) -join ';'), 'User')
      $env:Path = "$env:Path;$installDir"
      Say "added $installDir to your user PATH (open a new terminal to use it)"
    }
  }
  Say 'get started: cd your-project; diarist init .; diarist record "First decision"'
} finally {
  Remove-Item -LiteralPath $tmp -Recurse -Force -ErrorAction SilentlyContinue
}
