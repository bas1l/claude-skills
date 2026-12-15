<#
.SYNOPSIS
  Find a past Claude Code conversation of the CURRENT project by a literal string in its last few messages.
.DESCRIPTION
  Scope: only ~/.claude/projects/<current directory encoded>/*.jsonl, modified within the window.
  Looks only at the last -Last user/assistant messages that carry text (tail read, not a full parse).
  The current session is excluded: -Exclude, else $env:CLAUDE_CODE_SESSION_ID.
.EXAMPLE
  pwsh -NoProfile -File find-conversation.ps1 -Search 'claude --continue'
#>
param(
    [Parameter(Mandatory)][string]$Search,
    [int]$Days = 1,                 # 1 = modified today (since local midnight); 2 = today and yesterday; ...
    [datetime]$Since,               # overrides -Days: modified on or after this date
    [int]$Last = 10,                # number of last user/assistant text messages inspected per session
    [string[]]$Exclude = @(),       # session ids to skip (default: current session from the environment)
    [string]$Cwd = (Get-Location).Path,
    [int]$RunningSeconds = 120      # modified more recently than this = "looks still running"
)
$ErrorActionPreference = 'Stop'
if (-not $Exclude -and $env:CLAUDE_CODE_SESSION_ID) { $Exclude = @($env:CLAUDE_CODE_SESSION_ID) }

$configDir = if ($env:CLAUDE_CONFIG_DIR) { $env:CLAUDE_CONFIG_DIR } else { Join-Path $HOME '.claude' }
$enc = $Cwd.TrimEnd('\','/') -replace '[^A-Za-z0-9]', '-'
$dir = Join-Path $configDir "projects/$enc"
if (-not (Test-Path -LiteralPath $dir)) { Write-Output "No transcript folder for this directory: $dir"; exit 0 }

$cutoff = if ($PSBoundParameters.ContainsKey('Since')) { $Since.Date } else { (Get-Date).Date.AddDays(-($Days - 1)) }
$files = Get-ChildItem -LiteralPath $dir -Filter *.jsonl -File |
    Where-Object { $_.LastWriteTime -ge $cutoff -and ($Exclude -notcontains $_.BaseName) } |
    Sort-Object LastWriteTime -Descending

function Get-Text($o) {
    $c = $o.message.content
    if ($c -is [string]) { return $c }
    $parts = foreach ($b in @($c)) { if ($b.type -eq 'text' -and $b.text) { $b.text } }
    return ($parts -join "`n")
}
function Read-Bytes($path, [long]$start, [int]$count) {
    $fs = [IO.File]::Open($path, 'Open', 'Read', 'ReadWrite')
    try { $buf = New-Object byte[] $count; $fs.Seek($start, 'Begin') | Out-Null
          $n = $fs.Read($buf, 0, $count); return [Text.Encoding]::UTF8.GetString($buf, 0, $n) }
    finally { $fs.Dispose() }
}
function Get-Lines($path, [long]$len, [bool]$tail, [int]$size) {
    $size = [int][Math]::Min($size, $len)
    $start = if ($tail) { $len - $size } else { 0 }
    $lines = (Read-Bytes $path $start $size) -split "`n"
    if ($tail -and $start -gt 0) { $lines = $lines | Select-Object -Skip 1 }   # first line is partial
    if (-not $tail -and $size -lt $len) { $lines = $lines | Select-Object -SkipLast 1 }
    return $lines
}
function Get-Msgs($lines) {   # text messages, file order
    foreach ($l in $lines) {
        if ($l -notmatch '"type":"(user|assistant)"') { continue }
        try { $o = $l | ConvertFrom-Json } catch { continue }
        if ($o.type -notin 'user','assistant' -or $o.isSidechain) { continue }
        $t = Get-Text $o
        if ($t -and $t.Trim()) { [pscustomobject]@{ Role = $o.type; Text = $t } }
    }
}
function One-Line([string]$s, [int]$max) {
    $s = ($s -replace '\s+', ' ').Trim()
    if ($s.Length -gt $max) { $s.Substring(0, $max - 3) + '...' } else { $s }
}
function Get-FirstPrompt($path, [long]$len) {
    foreach ($size in 262144, 4194304) {
        $m = @(Get-Msgs (Get-Lines $path $len $false $size) | Where-Object { $_.Role -eq 'user' })
        $real = $m | Where-Object { $_.Text -notmatch '^\s*<' } | Select-Object -First 1
        if ($real) { return One-Line $real.Text 140 }
        if ($m.Count) { return One-Line $m[0].Text 140 }
        if ($size -ge $len) { break }
    }
    return '(no user prompt found)'
}
function Get-LastMsgs($path, [long]$len, [int]$n) {
    $size = 262144
    while ($true) {
        $m = @(Get-Msgs (Get-Lines $path $len $true $size))
        if ($m.Count -ge $n -or $size -ge $len) { return @($m | Select-Object -Last $n) }
        $size *= 4
    }
}

$now = Get-Date
$hits = @(); $all = @()
foreach ($f in $files) {
    $len = $f.Length
    $first = Get-FirstPrompt $f.FullName $len
    $age = ($now - $f.LastWriteTime).TotalSeconds
    $row = [pscustomobject]@{ Id = $f.BaseName; Time = $f.LastWriteTime; First = $first; Running = ($age -lt $RunningSeconds); Age = [int]$age; Sentence = $null }
    $all += $row
    $msgs = Get-LastMsgs $f.FullName $len $Last
    [array]::Reverse($msgs)   # newest message first
    foreach ($m in $msgs) {
        $i = $m.Text.IndexOf($Search, [StringComparison]::OrdinalIgnoreCase)
        if ($i -ge 0) {
            $s = [Math]::Max(0, $i - 100)
            $row.Sentence = "[$($m.Role)] " + (One-Line $m.Text.Substring($s, [Math]::Min($m.Text.Length - $s, $Search.Length + 220)) 260)
            break
        }
    }
    if ($row.Sentence) { $hits += $row }
}

$scope = "project folder $enc, modified since $($cutoff.ToString('yyyy-MM-dd')), last $Last messages, excluded: $(if ($Exclude) { $Exclude -join ',' } else { 'none' })"
Write-Output "Search: '$Search'  ($scope)"
function Show($r, [bool]$withMatch) {
    $run = if ($r.Running) { "looks still running (written $($r.Age) s ago)" } else { 'not running (no write for over ' + $RunningSeconds + ' s)' }
    Write-Output "- Session $($r.Id)  modified $($r.Time.ToString('yyyy-MM-dd HH:mm:ss'))  $run"
    Write-Output "    First prompt: $($r.First)"
    if ($withMatch) { Write-Output "    Match: $($r.Sentence)" }
}
if ($hits.Count) {
    Write-Output "$($hits.Count) matching session(s), newest first:"
    foreach ($r in $hits) { Show $r $true }
} else {
    Write-Output "No match. $($all.Count) session(s) in the window, newest first:"
    foreach ($r in $all) { Show $r $false }
}
Write-Output ''
Write-Output 'Resume a session:  claude --resume <session id>'
Write-Output 'A session that is still running cannot be resumed; attach to it with:  claude agents'
