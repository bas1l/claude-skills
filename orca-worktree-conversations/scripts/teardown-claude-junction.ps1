<#
.SYNOPSIS
  Remove ONLY the worktree's conversation-folder junction; the target and its
  conversations are kept. Meant for the Orca `scripts.archive` hook.
.DESCRIPTION
  Inputs: ORCA_WORKTREE_PATH (set by Orca; otherwise derived from git in the
  current directory); CLAUDE_CONFIG_DIR (default ~/.claude).
  Never deletes conversation files: it does a non-recursive delete of the reparse
  point itself, leaves a real folder alone, and verifies the target survives.
#>
[CmdletBinding()]
param(
  [string]$WorktreePath = $env:ORCA_WORKTREE_PATH,
  [string]$ClaudeConfigDir = $(if ($env:CLAUDE_CONFIG_DIR) { $env:CLAUDE_CONFIG_DIR } else { Join-Path $HOME '.claude' })
)
$ErrorActionPreference = 'Stop'
try {
  if (-not $WorktreePath) { $WorktreePath = (& git rev-parse --show-toplevel).Trim() }
  if (-not $WorktreePath) { throw 'Cannot determine worktree path.' }
  $WorktreePath = [System.IO.Path]::GetFullPath($WorktreePath).TrimEnd('\','/')
  $name = [regex]::Replace($WorktreePath, '[^A-Za-z0-9]', '-')
  if ($name.Length -gt 200) { throw "Encoded name is $($name.Length) chars (>200); refusing to guess the hash." }
  $link = Join-Path (Join-Path $ClaudeConfigDir 'projects') $name

  if (-not (Test-Path -LiteralPath $link)) { Write-Host "Nothing to do: $link does not exist."; exit 0 }
  $item = Get-Item -LiteralPath $link -Force
  if (-not ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
    Write-Host "Not a link (real folder), leaving it alone: $link"; exit 0
  }
  $target = @($item.Target)[0]
  # Non-recursive delete of a reparse point removes the link only.
  [System.IO.Directory]::Delete($link, $false)
  if (Test-Path -LiteralPath $link) { throw "Link still present: $link" }
  if ($target -and -not (Test-Path -LiteralPath $target)) { throw "TARGET MISSING after unlink: $target" }
  Write-Host "OK: removed link $link; target kept: $target"
  exit 0
}
catch {
  Write-Error "teardown-claude-junction FAILED: $($_.Exception.Message)"
  exit 1
}
