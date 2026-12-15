<#
.SYNOPSIS
  Make a worktree's Claude Code conversation folder a junction into the main
  repo's conversation folder:  <projects>\<main-enc>\worktrees\<worktree-name>
.DESCRIPTION
  Purpose: sessions started in an Orca worktree write their transcripts under the
  main repo's conversation folder. Meant for the Orca `scripts.setup` hook.
  Inputs: ORCA_WORKTREE_PATH and ORCA_ROOT_PATH (set by Orca; otherwise derived
  from git in the current directory); CLAUDE_CONFIG_DIR (default ~/.claude).
  Never deletes or overwrites conversation files: an existing real folder is
  moved into the target first, any name collision aborts before anything moves,
  and only an empty folder is removed. Idempotent. Fails loudly (exit 1), also
  when the encoded name would exceed 200 characters.
#>
[CmdletBinding()]
param(
  [string]$WorktreePath = $env:ORCA_WORKTREE_PATH,
  [string]$MainRepoPath = $env:ORCA_ROOT_PATH,
  [string]$ClaudeConfigDir = $(if ($env:CLAUDE_CONFIG_DIR) { $env:CLAUDE_CONFIG_DIR } else { Join-Path $HOME '.claude' })
)
$ErrorActionPreference = 'Stop'

function Get-ClaudeProjectDirName([string]$Path) {
  $name = [regex]::Replace($Path, '[^A-Za-z0-9]', '-')
  if ($name.Length -gt 200) {
    throw "Encoded name is $($name.Length) chars (>200); Claude Code would truncate and hash it. Refusing to guess: $name"
  }
  return $name
}

try {
  if (-not $WorktreePath) { $WorktreePath = (& git rev-parse --show-toplevel).Trim() }
  if (-not $WorktreePath) { throw 'Cannot determine worktree path.' }
  $WorktreePath = [System.IO.Path]::GetFullPath($WorktreePath).TrimEnd('\','/')

  if (-not $MainRepoPath) {
    $common = (& git -C $WorktreePath rev-parse --path-format=absolute --git-common-dir).Trim()
    if ($LASTEXITCODE -ne 0 -or -not $common) { throw 'git rev-parse --git-common-dir failed.' }
    $common = [System.IO.Path]::GetFullPath($common).TrimEnd('\','/')
    if ((Split-Path $common -Leaf) -ne '.git') { throw "Common git dir '$common' does not end in .git (bare repo?)." }
    $MainRepoPath = Split-Path $common -Parent
  }
  $MainRepoPath = [System.IO.Path]::GetFullPath($MainRepoPath).TrimEnd('\','/')

  if ($MainRepoPath -ieq $WorktreePath) { throw 'This is the main checkout, not a linked worktree; nothing to do.' }

  $worktreeName = Split-Path $WorktreePath -Leaf
  $projects = Join-Path $ClaudeConfigDir 'projects'
  $link   = Join-Path $projects (Get-ClaudeProjectDirName $WorktreePath)
  $target = Join-Path (Join-Path (Join-Path $projects (Get-ClaudeProjectDirName $MainRepoPath)) 'worktrees') $worktreeName

  New-Item -ItemType Directory -Force -Path $target | Out-Null

  if (Test-Path -LiteralPath $link) {
    $item = Get-Item -LiteralPath $link -Force
    if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) {
      $cur = @($item.Target)[0]
      if ($cur -and ([System.IO.Path]::GetFullPath($cur).TrimEnd('\') -ieq $target)) {
        Write-Host "OK: junction already in place: $link -> $target"; exit 0
      }
      throw "Existing link $link points to '$cur', expected '$target'. Not touching it."
    }
    # Real folder: preflight collisions, then move contents into target.
    $children = @(Get-ChildItem -LiteralPath $link -Force)
    $clash = @($children | Where-Object { Test-Path -LiteralPath (Join-Path $target $_.Name) })
    if ($clash.Count) { throw "Name collision(s) in target, aborting before any move: $($clash.Name -join ', ')" }
    foreach ($c in $children) { Move-Item -LiteralPath $c.FullName -Destination $target }
    if (@(Get-ChildItem -LiteralPath $link -Force).Count -ne 0) { throw "Folder $link not empty after move; not removing." }
    [System.IO.Directory]::Delete($link, $false)   # empty dir only
    Write-Host "Migrated $($children.Count) item(s) from $link into $target"
  }

  New-Item -ItemType Junction -Path $link -Value $target | Out-Null
  Write-Host "OK: $link -> $target"
  exit 0
}
catch {
  Write-Error "setup-claude-junction FAILED: $($_.Exception.Message)"
  exit 1
}
