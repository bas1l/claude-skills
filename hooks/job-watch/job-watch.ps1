#Requires -Version 7
<#
.SYNOPSIS
  Job registry and watchdog for long-running background jobs.

.DESCRIPTION
  register | unregister | list | ack | check | watch   (see README.md in this folder)

  State lives in $env:CLAUDE_JOB_WATCH_DIR, default $HOME\.claude\job-watch :
    jobs\<name>.json   one file per registered job (config + state)
    done\              archive of finished jobs
    alerts.log         one line per new alert
  Exit codes: 0 healthy / none / done, 2 unhealthy job, 1 internal error, 3 unknown job (watch).
  Errors are never swallowed; the only soft failure is the toast, which is logged and warned.
#>
[CmdletBinding()]
param(
    [Parameter(Position = 0, Mandatory)]
    [ValidateSet('register', 'unregister', 'list', 'ack', 'check', 'watch', 'watch-all')]
    [string] $Command,
    [Parameter(Position = 1)] [string] $Name,

    # register
    [string] $Owner = '',                 # free text: which session / agent owns the job
    [string] $Heartbeat,                  # file, or folder (newest file inside counts)
    [string] $ProcessName = '',           # e.g. Rscript (no .exe)
    [string] $CmdlineRegex = '',          # regex on the process command line
    [int]    $MinProcesses = 1,
    [double] $NoProcessMinutes = 10,      # also the launch grace before a missing heartbeat is an alert
    [double] $StallMinutes = 45,
    [double] $EarlyMinutes = 3,           # alive for no longer than this, then gone: immediate alert
    [string] $DoneRegex = '^JOB DONE\b',
    [string] $FailedRegex = '^JOB FAILED\b',
    [string] $DoneFile = '',
    [string] $ResumeHint = '',
    [switch] $Force,                      # register: replace an existing job (resets its state)

    # check / watch
    [switch] $Json,                       # check: machine-readable result list
    [switch] $StopMode,                   # check: for the Stop hooks (no done handling, marks stop-blocked and acks what it shows)
    [switch] $AckShown,                   # check: for the prompt hook: acknowledge every alert it returns, so each is shown once
    [string[]] $OwnerAny,                 # check -StopMode: only jobs whose owner text contains one of these
    [double] $PollSeconds = 30
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version 3
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)

$Base = if ($env:CLAUDE_JOB_WATCH_DIR) { $env:CLAUDE_JOB_WATCH_DIR } else { Join-Path $HOME '.claude\job-watch' }
$JobsDir = Join-Path $Base 'jobs'
$DoneDir = Join-Path $Base 'done'
$WatchDir = Join-Path $Base 'watchers'
$NoticeDir = Join-Path $Base 'notices'
$AlertLog = Join-Path $Base 'alerts.log'
foreach ($d in $Base, $JobsDir, $DoneDir, $WatchDir, $NoticeDir) { if (-not (Test-Path -LiteralPath $d)) { [void](New-Item -ItemType Directory -Path $d) } }

# ---------------------------------------------------------------- helpers
function ToDate($v) {
    if ($null -eq $v -or $v -eq '') { return $null }
    if ($v -is [datetime]) { return $v.ToLocalTime() }
    return [datetime]::Parse([string]$v, [Globalization.CultureInfo]::InvariantCulture, [Globalization.DateTimeStyles]::RoundtripKind).ToLocalTime()
}
function Iso([datetime]$d) { return $d.ToString('o') }
function Hm($d) { return $d.ToString('HH:mm:ss') }
function Mins($a, $b) { return [math]::Round(($a - $b).TotalMinutes, 2) }

function Assert-Name([string]$n) {
    if (-not $n) { throw 'job name required' }
    if ($n -notmatch '^[A-Za-z0-9._-]+$') { throw "invalid job name '$n' (allowed: letters, digits, . _ -)" }
}
function Job-Path([string]$n) { Assert-Name $n; return (Join-Path $JobsDir "$n.json") }

function Enter-Lock([double]$waitSeconds = 20) {
    $path = Join-Path $Base '.lock'
    $deadline = (Get-Date).AddSeconds($waitSeconds)
    while ($true) {
        try { return [IO.File]::Open($path, 'OpenOrCreate', 'ReadWrite', 'None') }
        catch [IO.IOException] {
            if ((Get-Date) -gt $deadline) { throw "job-watch: could not take lock $path within $waitSeconds s" }
            Start-Sleep -Milliseconds 100
        }
    }
}

function Read-Job([string]$path) {
    return (Get-Content -LiteralPath $path -Raw -Encoding utf8 | ConvertFrom-Json -AsHashtable)
}
function Write-Job([string]$path, $job) {
    $tmp = "$path.tmp"
    $job | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath $tmp -Encoding utf8NoBOM
    Move-Item -LiteralPath $tmp -Destination $path -Force
}

# WMI through System.Management: about 0.06 s, against about 0.5 s for the first Get-CimInstance.
$script:ProcCache = @{}
function Query-Procs([string]$where) {
    if (-not $script:ProcCache.ContainsKey($where)) {
        $searcher = [System.Management.ManagementObjectSearcher]::new("SELECT ProcessId, Name, CommandLine FROM Win32_Process $where")
        $rows = foreach ($o in $searcher.Get()) { [pscustomobject]@{ ProcessId = [int]$o['ProcessId']; Name = [string]$o['Name']; CommandLine = [string]$o['CommandLine'] } }
        $searcher.Dispose()
        $script:ProcCache[$where] = @($rows)
    }
    return $script:ProcCache[$where]
}

function Get-Matching($job) {
    if ($job.cmdline_regex) {
        $q = if ($job.process_name) { Query-Procs "WHERE Name='$($job.process_name).exe'" } else { Query-Procs '' }
        return @($q | Where-Object {
                $_.ProcessId -ne $PID -and $_.CommandLine -and
                $_.CommandLine -match $job.cmdline_regex -and $_.CommandLine -notmatch 'job-watch\.ps1'
            })
    }
    return @(Get-Process -Name $job.process_name -ErrorAction SilentlyContinue | Where-Object { $_.Id -ne $PID })
}

# Newest file of the heartbeat path -> @{File; Time} ; Time is $null when nothing exists yet.
function Get-Beat($job) {
    $p = $job.heartbeat
    if (-not (Test-Path -LiteralPath $p)) { return @{ File = $p; Time = $null; Why = 'path missing' } }
    $it = Get-Item -LiteralPath $p -Force
    if ($it.PSIsContainer) {
        $f = Get-ChildItem -LiteralPath $p -File -Recurse -Force | Sort-Object LastWriteTimeUtc -Descending | Select-Object -First 1
        if (-not $f) { return @{ File = $p; Time = $null; Why = 'folder empty' } }
    } else { $f = $it }
    return @{ File = $f.FullName; Time = $f.LastWriteTime; Why = '' }
}

function Get-Tail([string]$file, [int]$n) {
    if (-not $file -or -not (Test-Path -LiteralPath $file -PathType Leaf)) { return @() }
    return @(Get-Content -LiteralPath $file -Tail $n -Encoding utf8 | Where-Object { $_.Trim() })
}

function Send-Toast([string]$title, [string]$body) {
    if ($env:JOB_WATCH_TOAST -eq '0') { return 'disabled' }
    if ($env:JOB_WATCH_TOAST -eq 'dry') { return 'dry-run' }   # tests: take the toast path, show nothing
    $ps = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
    # Detached: Windows PowerShell 5.1 start-up plus the toast took seconds under load, while the registry lock was held.
    try {
        [void](Start-Process -FilePath $ps -WindowStyle Hidden -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$(Join-Path $PSScriptRoot 'toast.ps1')`"", '-Title', "`"$($title -replace '"', "'")`"", '-Body', "`"$($body -replace '"', "'")`""))
    } catch {
        [Console]::Error.WriteLine("job-watch: toast failed (alert still logged): $($_.Exception.Message)")
        return "FAILED($($_.Exception.Message))"
    }
    return 'started'
}

# Acknowledge the job's last alert (what `ack` does); early/noproc alerts also restart the fleet judgement.
function Set-Acked($job) {
    $job.acknowledged_alert_id = $job.state.last_alert_id
    if ($job.state.last_alert_id -match '^(early|noproc):') { $job.state.first_ok_at = $null; $job.state.last_ok_at = $null; $job.state.no_proc_since = $null }
}

# ---------------------------------------------------------------- one job, one pass
function Eval-Job([string]$path, [datetime]$now) {
    $job = Read-Job $path
    $st = $job.state
    $name = $job.name
    $started = ToDate $job.started
    $res = [ordered]@{ name = $name; owner = $job.owner; status = 'healthy'; finished = $false; kind = ''; alertId = ''; line = ''; resume_hint = $job.resume_hint }

    # --- observe processes
    $procs = @(Get-Matching $job)
    $count = $procs.Count
    $min = [int]$job.min_processes
    if ($count -ge $min) {
        if (-not $st.first_ok_at) { $st.first_ok_at = Iso $now }
        $st.last_ok_at = Iso $now
        $st.no_proc_since = $null
    } elseif (-not $st.no_proc_since) {
        $st.no_proc_since = if ($st.first_ok_at) { Iso $now } else { Iso $started }
    }

    # --- observe heartbeat
    $beat = Get-Beat $job
    $beatTime = $beat.Time
    $tail = @(Get-Tail $beat.File 50)
    $fresh = ($null -ne $beatTime) -and ($beatTime -ge $started.AddSeconds(-1))   # ignore markers left by an earlier run

    # --- done marker. The default markers also match behind a short prefix such as a timestamp
    # ("2026-12-14T22:45:24 JOB DONE ..."): the anchored form missed it and a finished job was reported as died early.
    $doneRe = if ($job.done_regex -eq '^JOB DONE\b') { '^(?:.{0,40}?\s)?JOB DONE\b' } else { $job.done_regex }
    $failRe = if ($job.failed_regex -eq '^JOB FAILED\b') { '^(?:.{0,40}?\s)?JOB FAILED\b' } else { $job.failed_regex }
    $doneLine = $null
    if ($fresh -and $doneRe) { $doneLine = $tail | Where-Object { $_ -match $doneRe } | Select-Object -Last 1 }
    if (-not $doneLine -and $job.done_file -and (Test-Path -LiteralPath $job.done_file)) {
        if ((Get-Item -LiteralPath $job.done_file).LastWriteTime -ge $started.AddSeconds(-1)) { $doneLine = "done file $($job.done_file)" }
    }
    if ($doneLine) {
        if ($StopMode) { $res.finished = $true; Write-Job $path $job; return [pscustomobject]$res }       # Stop hooks never consume a done report
        # A done line that reports a non-zero exit code is a failure, not a success.
        $exitN = $null
        if ($doneLine -match '(?i)\bexit(?:\s*code)?\s*[:=]?\s*(-?\d+)') { $exitN = [int]$Matches[1] }
        $res.status = 'done'
        if ($null -ne $exitN -and $exitN -ne 0) {
            $res.kind = 'failed'
            $res.line = "JOB FAILED [$name] exit ${exitN}: $($doneLine -replace '\bJOB DONE\b', 'finished') (ran $(Mins $now $started) min, owner: $($job.owner); resume: $($job.resume_hint))"
        } else {
            $res.kind = 'done'
            $res.line = "JOB DONE [$name] $doneLine (ran $(Mins $now $started) min, owner: $($job.owner))"
        }
        if (-not $Json) {
            # Printed to a watcher or a manual check, perhaps in a subagent: the prompt hook of that session repeats it once.
            [ordered]@{ session = [string]$env:CLAUDE_CODE_SESSION_ID; line = $res.line } | ConvertTo-Json |
                Set-Content -LiteralPath (Join-Path $NoticeDir "$name.$($now.ToString('yyyyMMdd-HHmmss')).json") -Encoding utf8NoBOM
        }
        Move-Item -LiteralPath $path -Destination (Join-Path $DoneDir "$name.$($now.ToString('yyyyMMdd-HHmmss')).json") -Force
        return [pscustomobject]$res
    }

    # --- health rules, in priority order
    $cands = [Collections.Generic.List[object]]::new()
    $beatTicks = if ($beatTime) { $beatTime.Ticks } else { 0 }
    if ($fresh -and $failRe -and ($tail | Where-Object { $_ -match $failRe })) {
        $cands.Add(@{ k = 'failed'; text = 'job wrote its FAILED line'; key = $beatTicks; since = $beatTime })
    }
    if ($st.first_ok_at -and $count -lt $min) {
        $okSpan = Mins (ToDate $st.last_ok_at) (ToDate $st.first_ok_at)
        if ($okSpan -le $job.early_minutes) {
            $cands.Add(@{ k = 'early'; text = "processes died $okSpan min after first being seen alive ($count of $min needed running)"; key = (ToDate $st.first_ok_at).Ticks; since = (ToDate $st.last_ok_at) })
        }
    }
    if ($st.no_proc_since) {
        $low = Mins $now (ToDate $st.no_proc_since)
        if ($low -ge $job.no_process_minutes) {
            $cands.Add(@{ k = 'noproc'; text = "only $count of $min needed processes for $low min"; key = (ToDate $st.no_proc_since).Ticks; since = (ToDate $st.no_proc_since) })
        }
    }
    if ($null -eq $beatTime -and (Mins $now $started) -ge $job.no_process_minutes) {
        $cands.Add(@{ k = 'nohb'; text = "heartbeat $($beat.Why): $($job.heartbeat)"; key = $started.Ticks; since = $started })
    }
    $effBeat = if ($beatTime -and $beatTime -gt $started) { $beatTime } else { $started }
    if ((Mins $now $effBeat) -ge $job.stall_minutes -and ($null -ne $beatTime -or (Mins $now $started) -ge $job.stall_minutes)) {
        $cands.Add(@{ k = 'stall'; text = "no heartbeat for $(Mins $now $effBeat) min (limit $($job.stall_minutes)); $count process(es) alive"; key = $beatTicks; since = $effBeat })
    }
    $kind = if ($cands.Count) { $cands[0].k } else { $null }
    $reasons = @($cands | ForEach-Object { $_.text })
    $key = if ($cands.Count) { $cands[0].key } else { '' }
    $since = if ($cands.Count) { $cands[0].since } else { $null }

    if (-not $kind) { Write-Job $path $job; return [pscustomobject]$res }

    # --- unhealthy
    $id = "${kind}:${key}"
    $beatText = if ($beatTime) { "$(Hm $beatTime) ($(Mins $now $beatTime) min ago) in $($beat.File)" } else { "none ($($beat.Why))" }
    $logText = if ($tail.Count) { (($tail | Select-Object -Last 3 | ForEach-Object { if ($_.Length -gt 160) { $_.Substring(0, 160) } else { $_ } }) -join ' | ') } else { '(no log lines)' }
    $res.kind = $kind; $res.alertId = $id
    $res.line = "JOB ALERT [$name] $($reasons -join '; '); since $(Fmt-Since $since); last heartbeat $beatText; last log: $logText; owner: $($job.owner); resume: $($job.resume_hint)"

    if ($st.last_alert_id -ne $id) {                                     # a new alert: log + toast once
        $toast = Send-Toast "Job stalled or crashed: $name" ($reasons -join '; ')
        Add-Content -LiteralPath $AlertLog -Encoding utf8NoBOM -Value "$(Iso $now) id=$id toast=$toast | $($res.line)"
        $st.last_alert_id = $id
    }
    if ($job.acknowledged_alert_id -eq $id) { $res.status = 'acked' }
    else {
        $res.status = 'unhealthy'
        if ($StopMode) {
            $match = $true
            if ($script:OwnerAnyGiven) {
                $match = $false
                foreach ($t in $script:OwnerAnyList) { if ($t -and ([string]$job.owner).IndexOf($t, [StringComparison]::OrdinalIgnoreCase) -ge 0) { $match = $true } }
            }
            if ($match -and $st.stop_blocked_id -ne $id) { $res.status = 'stopblock'; $st.stop_blocked_id = $id; Set-Acked $job }   # shown by this block: once
        } elseif ($AckShown) { Set-Acked $job }                          # shown by the prompt hook: once
    }
    Write-Job $path $job
    return [pscustomobject]$res
}
# A watcher announces itself with watchers\<pid>.json; the Stop/prompt hooks read these (and check the pid is alive).
function Enter-Watcher([string]$scope) {
    $f = Join-Path $WatchDir "$PID.json"
    [ordered]@{ pid = $PID; scope = $scope; started = Iso (Get-Date) } | ConvertTo-Json | Set-Content -LiteralPath $f -Encoding utf8NoBOM
    return $f
}
function Fmt-Since($d) { if ($d) { return $d.ToString('yyyy-MM-dd HH:mm') } else { return 'unknown' } }

function Invoke-Pass([string]$Only, [double]$LockWait = 20) {
    $lock = Enter-Lock $LockWait
    try {
        $now = Get-Date
        $script:ProcCache = @{}
        $out = [Collections.Generic.List[object]]::new()
        foreach ($f in (Get-ChildItem -LiteralPath $JobsDir -Filter *.json -File | Sort-Object Name)) {
            if ($Only -and $f.BaseName -ne $Only) { continue }
            $out.Add((Eval-Job $f.FullName $now))
        }
        $script:PassResults = $out.ToArray()
    } finally { $lock.Dispose() }
}

$script:OwnerAnyGiven = $PSBoundParameters.ContainsKey('OwnerAny')
$script:OwnerAnyList = @($OwnerAny | ForEach-Object { $_ -split ',' })

# ---------------------------------------------------------------- commands
switch ($Command) {
    'register' {
        $path = Job-Path $Name
        if (-not $Heartbeat) { throw '-Heartbeat is required' }
        if (-not $ProcessName -and -not $CmdlineRegex) { throw 'give -ProcessName and/or -CmdlineRegex' }
        if ($ProcessName) {
            $ProcessName = $ProcessName -replace '\.exe$', ''
            if ($ProcessName -notmatch '^[A-Za-z0-9._-]+$') { throw "invalid -ProcessName '$ProcessName'" }
        }
        foreach ($re in $CmdlineRegex, $DoneRegex, $FailedRegex) { if ($re) { [void][regex]::new($re) } }
        if (-not $PSBoundParameters.ContainsKey('MinProcesses')) { throw '-MinProcesses is required: set it to the real number of worker processes (a lower value lets a short test run or one stray process count as the job)' }
        if ($MinProcesses -lt 1) { throw '-MinProcesses must be >= 1' }
        if (-not $Owner) { throw '-Owner is required (which session or agent owns this job)' }
        if (-not $ResumeHint) { throw '-ResumeHint is required (how to restart the job)' }
        $lock = Enter-Lock
        try {
            if ((Test-Path -LiteralPath $path) -and -not $Force) { throw "job '$Name' already registered (use -Force to replace and reset its state)" }
            $job = [ordered]@{
                name = $Name; owner = $Owner
                heartbeat = [IO.Path]::GetFullPath($Heartbeat)
                process_name = $ProcessName; cmdline_regex = $CmdlineRegex
                min_processes = $MinProcesses; no_process_minutes = $NoProcessMinutes
                stall_minutes = $StallMinutes; early_minutes = $EarlyMinutes
                done_regex = $DoneRegex; failed_regex = $FailedRegex; done_file = $DoneFile
                started = Iso (Get-Date); resume_hint = $ResumeHint
                acknowledged_alert_id = ''
                state = [ordered]@{ first_ok_at = $null; last_ok_at = $null; no_proc_since = $null; last_alert_id = ''; stop_blocked_id = '' }
            }
            Write-Job $path $job
        } finally { $lock.Dispose() }
        Write-Output "registered [$Name]"
    }
    'unregister' {
        $path = Job-Path $Name
        if (-not (Test-Path -LiteralPath $path)) { throw "job '$Name' is not registered" }
        $lock = Enter-Lock
        try { Remove-Item -LiteralPath $path } finally { $lock.Dispose() }
        Write-Output "unregistered [$Name]"
    }
    'list' {
        $rows = foreach ($f in (Get-ChildItem -LiteralPath $JobsDir -Filter *.json -File | Sort-Object Name)) {
            $j = Read-Job $f.FullName
            [pscustomobject]@{ Name = $j.name; Owner = $j.owner; Started = (ToDate $j.started).ToString('MM-dd HH:mm'); Heartbeat = $j.heartbeat
                               Process = "$($j.process_name) $($j.cmdline_regex)".Trim(); Min = $j.min_processes
                               LastAlert = $j.state.last_alert_id; Acked = ($j.acknowledged_alert_id -ne '' -and $j.acknowledged_alert_id -eq $j.state.last_alert_id) }
        }
        if ($Json) { $rows | ConvertTo-Json -AsArray } elseif ($rows) { $rows | Format-Table -AutoSize | Out-String -Width 250 } else { Write-Output 'no jobs registered' }
    }
    'ack' {
        $path = Job-Path $Name
        if (-not (Test-Path -LiteralPath $path)) { throw "job '$Name' is not registered" }
        $lock = Enter-Lock
        try {
            $job = Read-Job $path
            if (-not $job.state.last_alert_id) { throw "job '$Name' has no alert to acknowledge" }
            Set-Acked $job
            Write-Job $path $job
        } finally { $lock.Dispose() }
        Write-Output "acknowledged [$Name] alert $($job.acknowledged_alert_id)"
    }
    'check' {
        # A hook must not hang on a busy registry: after 4 s it skips this check (the next prompt or stop repeats it).
        try { Invoke-Pass '' -LockWait 4; $res = $script:PassResults }
        catch { if ($_.Exception.Message -like '*could not take lock*') { if ($Json) { '[]' }; exit 0 } else { throw } }
        $bad = @($res | Where-Object { $_.status -in 'unhealthy', 'stopblock' })
        if ($Json) { $res | ConvertTo-Json -AsArray -Depth 4 }
        else { foreach ($r in $res) { if ($r.status -in 'unhealthy', 'stopblock', 'done') { Write-Output $r.line } } }
        exit $(if ($bad.Count) { 2 } else { 0 })
    }
    'watch' {
        # Exits 2 on a NEW unacknowledged alert, 0 on completion or unregistration, 3 if unknown.
        # Never exits on: a healthy job (incl. launch grace), an alert that is acknowledged, or an
        # unacknowledged alert that already existed when the watcher started (the arming agent is
        # taken to know it; the hooks keep nagging). A FAILED marker always exits.
        if (-not (Test-Path -LiteralPath (Job-Path $Name))) { Write-Output "job '$Name' is not registered"; exit 3 }
        Write-Output "watching [$Name] every $PollSeconds s"
        $ignore = $null
        $wf = Enter-Watcher $Name
        try { while ($true) {
            Invoke-Pass $Name; $r = $script:PassResults
            if ($r.Count -eq 0) { Write-Output "JOB GONE [$Name] was unregistered while being watched"; exit 0 }
            if ($r[0].status -eq 'done') { Write-Output $r[0].line; exit $(if ($r[0].kind -eq 'failed') { 2 } else { 0 }) }
            if ($r[0].status -eq 'unhealthy') {
                if ($null -eq $ignore) { $ignore = if ($r[0].kind -eq 'failed') { '' } else { $r[0].alertId }; if ($ignore) { Write-Output "note: [$Name] already has unacknowledged alert $ignore at start; not waking on it" } }
                if ($r[0].alertId -ne $ignore) { Write-Output $r[0].line; exit 2 }
            } elseif ($null -eq $ignore) { $ignore = '' }
            Start-Sleep -Seconds $PollSeconds
        } } finally { Remove-Item -LiteralPath $wf -Force -ErrorAction SilentlyContinue }
    }
    'watch-all' {
        # One watcher for every registered job, including jobs registered later. Same rules as
        # 'watch' per job; exits 0 as soon as any job finishes (its DONE line is only printed here,
        # the job is then archived) and when no job is left; exit 2 on a new unacknowledged alert.
        Write-Output "watching all jobs every $PollSeconds s"
        $ignore = @{}
        $wf = Enter-Watcher '*'
        try { while ($true) {
            Invoke-Pass ''; $rs = $script:PassResults
            if ($rs.Count -eq 0) { Write-Output 'no registered jobs left'; exit 0 }
            $done = @($rs | Where-Object { $_.status -eq 'done' })
            if ($done.Count) { foreach ($d in $done) { Write-Output $d.line }; exit $(if (@($done | Where-Object { $_.kind -eq 'failed' }).Count) { 2 } else { 0 }) }
            $new = @()
            foreach ($r in $rs) {
                if ($r.status -ne 'unhealthy') { continue }
                if (-not $ignore.ContainsKey($r.name)) { $ignore[$r.name] = if ($r.kind -eq 'failed') { '' } else { $r.alertId } }
                if ($r.alertId -ne $ignore[$r.name]) { $new += $r.line }
            }
            foreach ($r in $rs) { if ($r.status -ne 'unhealthy' -and -not $ignore.ContainsKey($r.name)) { $ignore[$r.name] = '' } }
            if ($new.Count) { $new | ForEach-Object { Write-Output $_ }; exit 2 }
            Start-Sleep -Seconds $PollSeconds
        } } finally { Remove-Item -LiteralPath $wf -Force -ErrorAction SilentlyContinue }
    }
}
