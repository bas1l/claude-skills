# job-watch tests. Uses a temp registry (CLAUDE_JOB_WATCH_DIR) and dummy sleeping pwsh
# processes it starts itself; never touches the real registry or any other process.
#   pwsh -File tests\run_tests.ps1
$ErrorActionPreference = 'Stop'
$here = Split-Path -Parent $PSScriptRoot
$jw = Join-Path $here 'job-watch.ps1'
$hook = Join-Path $here 'job_watch_hook.py'
$tmp = Join-Path ([IO.Path]::GetTempPath()) "jobwatch-test-$([guid]::NewGuid().ToString('N').Substring(0,8))"
[void](New-Item -ItemType Directory -Path $tmp)
$bogus = Join-Path $tmp 'nope\pwsh.exe'
$env:CLAUDE_JOB_WATCH_DIR = Join-Path $tmp 'state'
$env:JOB_WATCH_TOAST = '0'
$env:CLAUDE_MANAGER_GUARD = 'off'          # section 12 turns the guard on
$env:CLAUDE_MANAGER_GUARD_DIR = Join-Path $tmp 'guard'
$env:CLAUDE_CODE_SESSION_ID = 'sess-1'
$marker = 'JWTESTMARK' + [guid]::NewGuid().ToString('N').Substring(0, 8)
$mine = New-Object System.Collections.Generic.List[int]
$fail = 0
function Check($ok, $what) { if ($ok) { Write-Host "PASS  $what" } else { Write-Host "FAIL  $what"; $script:fail++ } }
function JW { $o = & pwsh -NoProfile -File $jw @args 2>&1; return [pscustomobject]@{ Out = (($o | Out-String).Trim()); Code = $LASTEXITCODE } }
function New-Dummy($tag) {
    $p = Start-Process pwsh -PassThru -WindowStyle Hidden -ArgumentList '-NoProfile', '-Command', "Start-Sleep 300 # $marker$tag"
    $mine.Add($p.Id); return $p
}
function New-Watcher($args2) {
    $p = Start-Process pwsh -PassThru -WindowStyle Hidden -RedirectStandardOutput (Join-Path $tmp "w-$($mine.Count).out") -ArgumentList (@('-NoProfile', '-File', $jw) + $args2)
    $mine.Add($p.Id); return $p
}
function Kill-Dummy($p) { Stop-Process -Id $p.Id -Force; $p.WaitForExit() }
function Hook($mode, $obj) {
    $json = $obj | ConvertTo-Json -Compress
    $o = $json | & python $hook $mode 2>&1
    return [pscustomobject]@{ Out = (($o | Out-String).Trim()); Code = $LASTEXITCODE }
}
function Reg($name, $tag, $hb, [string[]]$more = @()) {
    if ($more -notcontains '-MinProcesses') { $more += @('-MinProcesses', '1') }
    $r = JW register $name -Owner "owner-$name" -Heartbeat $hb -ProcessName pwsh -CmdlineRegex "$marker$tag" -ResumeHint "restart $name" @more
    if ($r.Code -ne 0) { throw "register failed: $($r.Out)" }
}

try {
    # 1. empty registry: silent and fast
    $r = JW check;                     Check ($r.Code -eq 0 -and $r.Out -eq '') 'empty registry: check silent, exit 0'
    $sw = [Diagnostics.Stopwatch]::StartNew()
    $h1 = Hook prompt @{ prompt = 'hi' }; $h2 = Hook stop @{ stop_hook_active = $false }
    $sw.Stop()
    Check ($h1.Out -eq '' -and $h2.Out -eq '' -and $h1.Code -eq 0 -and $h2.Code -eq 0) 'empty registry: prompt and stop hooks print nothing'
    $h3 = Hook subagent-stop @{ session_id = 'e1'; agent_id = 'a9'; agent_type = 'worker' }
    $h4 = Hook prompt @{ prompt = 'hi'; session_id = 'e1' }
    Check ($h3.Out -eq '' -and $h4.Out -eq '' -and -not (Test-Path (Join-Path $env:CLAUDE_JOB_WATCH_DIR 'stopped'))) 'empty registry: subagent-stop and the next prompt are silent and leave no flag'
    Check ($sw.Elapsed.TotalSeconds -lt 1.0) "empty registry: both hooks together in $([math]::Round($sw.Elapsed.TotalSeconds,2)) s (< 1 s)"

    # 2. healthy job
    $hbA = Join-Path $tmp 'a.log'; Set-Content $hbA 'unit 1 finished'
    $pa = New-Dummy 'a'
    Reg 'jobA' 'a' $hbA
    $r = JW check;                     Check ($r.Code -eq 0 -and $r.Out -eq '') 'healthy job: no output, exit 0'
    $r = JW register jobA -Owner x -Heartbeat $hbA -ProcessName pwsh -MinProcesses 1 -ResumeHint x
    Check ($r.Code -ne 0 -and $r.Out -match 'already registered') 'duplicate register fails loudly'
    $r = JW list;                      Check ($r.Out -match 'jobA') 'list shows the job'
    $t = Hook prompt @{ prompt = 'hi' }; Check ($t.Out -match 'NO LIVE BACKGROUND WATCHER' -and $t.Out -notmatch 'JOB ALERT') 'healthy job without watcher: prompt hook only asks for a watcher'

    # 3. kill the process: early death, log line, exit 2 (toast tested separately)
    Kill-Dummy $pa
    $r = JW check
    Check ($r.Code -eq 2 -and $r.Out -match 'JOB ALERT \[jobA\]' -and $r.Out -match 'died' -and $r.Out -match 'resume: restart jobA' -and $r.Out -match 'unit 1 finished') 'killed process: alert line (reason, last log, resume hint), exit 2'
    $log = Join-Path $env:CLAUDE_JOB_WATCH_DIR 'alerts.log'
    Check ((Test-Path $log) -and ((Get-Content $log).Count -eq 1)) 'alerts.log has exactly one line'
    $r = JW check; Check ($r.Code -eq 2) 'alert repeats on next check until acked'
    Check ((Get-Content $log).Count -eq 1) 'repeat does not re-log or re-toast'

    # 3a. no watcher yet: stop hook demands one, prompt hook mentions it
    $t = Hook stop @{ stop_hook_active = $false }; $j = $t.Out | ConvertFrom-Json
    Check ($j.decision -eq 'block' -and $j.reason -match 'JOB ALERT \[jobA\]' -and $j.reason -match 'already acknowledged') 'stop hook: unhealthy job -> block once with the alert (the missing watcher was already asked for by the prompt hook)'
    $t = Hook stop @{ stop_hook_active = $false }; Check ($t.Out -eq '') 'missing watcher: blocks at most once per job (second stop silent)'
    $t = Hook stop @{ stop_hook_active = $true }; Check ($t.Out -eq '') 'missing watcher: stop_hook_active=true never blocks'
    $t = Hook prompt @{ prompt = 'hi' }; Check ($t.Out -eq '') 'prompt hook: watcher already asked for and the alert already shown by the stop block: silent'
    $wA = New-Watcher @('watch', 'jobA', '-PollSeconds', '1')
    Start-Sleep -Seconds 2
    Check (-not $wA.HasExited) 'watch started on an already-unacknowledged alert does not exit on it'
    $t = Hook prompt @{ prompt = 'hi' }; Check ($t.Out -eq '') 'with a live watcher the prompt hook stays silent'

    # 3b. hooks on the unhealthy job
    # a second dying job, shown through the prompt hook only
    $hbP = Join-Path $tmp 'p.log'; Set-Content $hbP 'x'
    $pp = New-Dummy 'p'; Reg 'jobP' 'p' $hbP
    [void](JW check); Kill-Dummy $pp
    $t = Hook prompt @{ prompt = 'hi' }
    $j = $t.Out | ConvertFrom-Json
    Check ($j.hookSpecificOutput.hookEventName -eq 'UserPromptSubmit' -and $j.hookSpecificOutput.additionalContext -match 'JOB ALERT \[jobP\]' -and -not $j.systemMessage) 'prompt hook: alert goes out through additionalContext only (one channel)'
    Check ($j.hookSpecificOutput.additionalContext -match 'already acknowledged' -and $j.hookSpecificOutput.additionalContext -notmatch ' ack ') 'prompt hook: tells the agent the alert is already acknowledged (no ack command)'
    $t = Hook prompt @{ prompt = 'hi' }; Check ($t.Out -eq '') 'prompt hook: the same alert is never injected twice (auto-acked)'
    $t = Hook stop @{ stop_hook_active = $false }; Check ($t.Out -eq '') 'stop hook: an alert already shown by the prompt hook does not block'
    $r = JW check; Check ($r.Code -eq 0) 'auto-acked alert: check is silent'
    [void](JW unregister jobP)
    $t = Hook stop @{ stop_hook_active = $true }; Check ($t.Out -eq '') 'stop hook: stop_hook_active=true never blocks'
    $t = Hook subagent-stop @{ agent_id = 'zzz'; agent_type = 'general-purpose' }
    Check ($t.Out -eq '') 'subagent-stop: unrelated agent is not blocked and nothing is printed (no additionalContext, which would keep it running)'
    $t = Hook prompt @{ prompt = 'hi' }; $j = $t.Out | ConvertFrom-Json
    Check ($j.hookSpecificOutput.additionalContext -match '^JOB-WATCH: Registered long jobs: jobA \(owner-jobA\)' -and $j.hookSpecificOutput.additionalContext.Length -lt 150) 'next prompt: one short line listing the registered jobs'
    $t = Hook prompt @{ prompt = 'hi' }; Check ($t.Out -eq '') 'the job list comes only on the first prompt after a subagent stopped'

    # 3c. ack suppresses
    $r = JW ack jobA;                  Check ($r.Code -eq 0) 'ack succeeds'
    $r = JW check;                     Check ($r.Code -eq 0 -and $r.Out -eq '') 'acked alert: check silent, exit 0'
    $t = Hook prompt @{ prompt = 'hi' }; Check ($t.Out -eq '') 'acked alert: prompt hook silent'
    Start-Sleep -Seconds 2; Check (-not $wA.HasExited) 'watch does not exit on an acknowledged alert'
    $r = JW unregister jobA;           Check ($r.Code -eq 0) 'unregister'
    Start-Sleep -Seconds 2; Check ($wA.HasExited -and $wA.ExitCode -eq 0) 'watch exits 0 when its job is unregistered'

    # 4. owner-matched subagent block
    $hbO = Join-Path $tmp 'o.log'; Set-Content $hbO 'x'
    Reg 'jobO' 'o' $hbO @('-NoProcessMinutes', '0.01')
    Start-Sleep -Seconds 1.5
    $t = Hook subagent-stop @{ agent_id = 'owner-jobO'; agent_type = 'general-purpose' }
    $j = $t.Out | ConvertFrom-Json
    Check ($j.decision -eq 'block' -and $j.reason -match 'jobO') 'subagent-stop: agent named in owner is blocked once; never-started job -> noproc alert'
    [void](JW unregister jobO)

    # 5. stale heartbeat while process alive
    $hbS = Join-Path $tmp 's.log'; Set-Content $hbS 'unit 7 finished'
    $ps = New-Dummy 's'
    Reg 'jobS' 's' $hbS @('-StallMinutes', '1')
    (Get-Item $hbS).LastWriteTime = (Get-Date).AddMinutes(-5)
    (Get-Item $hbS).LastWriteTime = (Get-Date).AddMinutes(-5)
    $r = JW check
    # started is "now", heartbeat older than start: stall counts from start, so not yet stale
    Check ($r.Code -eq 0) 'heartbeat older than registration counts from registration (no false alert)'
    $jobFile = Join-Path $env:CLAUDE_JOB_WATCH_DIR 'jobs\jobS.json'
    $jobj = Get-Content $jobFile -Raw | ConvertFrom-Json -AsHashtable
    $jobj.started = (Get-Date).AddMinutes(-10).ToString('o'); $jobj | ConvertTo-Json -Depth 6 | Set-Content $jobFile
    (Get-Item $hbS).LastWriteTime = (Get-Date).AddMinutes(-5)
    $r = JW check
    Check ($r.Code -eq 2 -and $r.Out -match 'no heartbeat for 5' -and $r.Out -match 'alive') 'stale heartbeat, process alive: stall alert'
    Add-Content $hbS 'unit 8 finished'
    $r = JW check;  Check ($r.Code -eq 0) 'fresh heartbeat clears the stall'
    Kill-Dummy $ps; [void](JW unregister jobS)

    # 6. FAILED line
    $hbF = Join-Path $tmp 'f.log'; Set-Content $hbF 'unit 1 finished'
    $pf = New-Dummy 'f'; Reg 'jobF' 'f' $hbF
    Add-Content $hbF 'JOB FAILED R crashed'
    $r = JW check; Check ($r.Code -eq 2 -and $r.Out -match 'FAILED line') 'FAILED line: immediate alert'
    Kill-Dummy $pf; [void](JW unregister jobF)

    # 7. done marker: reported once, unregistered
    $hbD = Join-Path $tmp 'd.log'; Set-Content $hbD 'unit 1 finished'
    $pd = New-Dummy 'd'; Reg 'jobD' 'd' $hbD
    Add-Content $hbD 'JOB DONE all 3 units'
    $r = JW check; Check ($r.Code -eq 0 -and $r.Out -match 'JOB DONE \[jobD\] JOB DONE all 3 units') 'done marker: reported, exit 0'
    $r = JW check; Check ($r.Code -eq 0 -and $r.Out -eq '') 'done job reported only once'
    $r = JW list;  Check ($r.Out -match 'no jobs registered') 'done job is unregistered'
    Kill-Dummy $pd

    # 7a. done line behind a timestamp (the false "early death" case), exit 0
    $hbD2 = Join-Path $tmp 'd2.log'; Set-Content $hbD2 'x'
    $pd2 = New-Dummy 'd2'; Reg 'jobD2' 'd2' $hbD2
    [void](JW check); Kill-Dummy $pd2
    Add-Content $hbD2 '2026-12-14T22:45:24 JOB DONE N=320,000 total 98 s'
    $r = JW check
    Check ($r.Code -eq 0 -and $r.Out -match '^JOB DONE \[jobD2\]' -and $r.Out -notmatch 'died|ALERT') 'process gone but the log has a timestamped JOB DONE: reported as done, not early death'
    # 7a2. same, with the process gone BEFORE the check and the job fast (early window)
    $hbD3 = Join-Path $tmp 'd3.log'; Set-Content $hbD3 'x'
    $pd3 = New-Dummy 'd3'; Reg 'jobD3' 'd3' $hbD3
    [void](JW check); Kill-Dummy $pd3; Add-Content $hbD3 '2026-12-14T22:45:24 JOB DONE quick'
    $t = Hook prompt @{ prompt = 'hi'; session_id = 'd3' }; $j = $t.Out | ConvertFrom-Json
    Check ($j.hookSpecificOutput.additionalContext -match 'JOB DONE \[jobD3\]' -and $t.Out -notmatch 'died') 'fast job, hook path: JOB DONE reported once, never an early-death alert'
    $t = Hook prompt @{ prompt = 'hi'; session_id = 'd3' }; Check ($t.Out -match 'jobA' -or $t.Out -eq '') 'done notice not repeated'

    # 7a3. done line with a non-zero exit code is a failure
    $hbX1 = Join-Path $tmp 'x1.log'; Set-Content $hbX1 'x'
    $px1 = New-Dummy 'x1'; Reg 'jobX1' 'x1' $hbX1
    Add-Content $hbX1 'JOB DONE pytest exit 1'
    $r = JW check
    Check ($r.Code -eq 0 -and $r.Out -match '^JOB FAILED \[jobX1\] exit 1' -and $r.Out -notmatch '^JOB DONE') 'done line with exit 1: reported as JOB FAILED'
    $hbX2 = Join-Path $tmp 'x2.log'; Set-Content $hbX2 'x'
    Reg 'jobX2' 'x1' $hbX2
    Add-Content $hbX2 'JOB DONE pytest exit 0'
    $r = JW check; Check ($r.Out -match '^JOB DONE \[jobX2\]') 'done line with exit 0: still JOB DONE'
    Kill-Dummy $px1

    # 7b. stale DONE line from an earlier run is ignored
    $hbE = Join-Path $tmp 'e.log'; Set-Content $hbE 'JOB DONE previous run'; (Get-Item $hbE).LastWriteTime = (Get-Date).AddHours(-1)
    $pe = New-Dummy 'e'; Reg 'jobE' 'e' $hbE
    $r = JW check; Check ($r.Code -eq 0 -and $r.Out -eq '') 'old DONE line from before registration is ignored'
    Kill-Dummy $pe; [void](JW unregister jobE)

    # 8. watch exits 2 when the job dies, and 0 on done
    $hbW = Join-Path $tmp 'w.log'; Set-Content $hbW 'unit 1 finished'
    $pw = New-Dummy 'w'; Reg 'jobW' 'w' $hbW
    $wp = Start-Process pwsh -PassThru -WindowStyle Hidden -RedirectStandardOutput (Join-Path $tmp 'watch.out') -ArgumentList '-NoProfile', '-File', $jw, 'watch', 'jobW', '-PollSeconds', '1'
    Start-Sleep -Seconds 3; Check (-not $wp.HasExited) 'watch keeps running while healthy'
    Kill-Dummy $pw
    $null = $wp.WaitForExit(20000)
    Check ($wp.HasExited -and $wp.ExitCode -eq 2 -and (Get-Content (Join-Path $tmp 'watch.out') -Raw) -match 'JOB ALERT \[jobW\]') 'watch exits 2 with the alert once the process dies'
    [void](JW unregister jobW)
    $r = JW watch nosuchjob; Check ($r.Code -eq 3) 'watch on unknown job: exit 3'

    # 8b. watch on a job still in launch grace, then FAILED marker; watch-all semantics
    $hbG = Join-Path $tmp 'g.log'; Set-Content $hbG 'x'
    Reg 'jobG' 'g' $hbG @('-NoProcessMinutes', '5')
    $wg = New-Watcher @('watch', 'jobG', '-PollSeconds', '1')
    $wall = New-Watcher @('watch-all', '-PollSeconds', '1')
    Start-Sleep -Seconds 3
    Check (-not $wg.HasExited -and -not $wall.HasExited) 'launch grace (no process yet): watch and watch-all keep running'
    $t = Hook stop @{ stop_hook_active = $false }; Check ($t.Out -eq '') 'watch-all counts as a watcher for every job (stop hook silent)'
    Add-Content $hbG 'JOB FAILED boom'
    $null = $wg.WaitForExit(15000); $null = $wall.WaitForExit(15000)
    Check ($wg.ExitCode -eq 2 -and $wall.ExitCode -eq 2) 'FAILED marker: watch and watch-all both exit 2'
    [void](JW unregister jobG)
    $wall2 = New-Watcher @('watch-all', '-PollSeconds', '1'); $null = $wall2.WaitForExit(10000)
    Check ($wall2.ExitCode -eq 0) 'watch-all with no registered jobs exits 0'
    $r = JW register jobNM -Owner o -Heartbeat $hbG -ProcessName pwsh -ResumeHint x
    Check ($r.Code -ne 0 -and $r.Out -match 'MinProcesses is required') 'register without -MinProcesses fails loudly'

    # 8c. early-death state is judged afresh after ack
    $hbR = Join-Path $tmp 'r.log'; Set-Content $hbR 'x'
    $pr = New-Dummy 'r'; Reg 'jobR' 'r' $hbR
    [void](JW check); Kill-Dummy $pr
    $r = JW check; Check ($r.Code -eq 2 -and $r.Out -match 'died') 'short first process: early alert (the known false-alarm case)'
    [void](JW ack jobR)
    $pr2 = New-Dummy 'r'; $r = JW check; Check ($r.Code -eq 0) 'after ack, the new fleet starts with a clean early-death clock'
    Kill-Dummy $pr2; $r = JW check; Check ($r.Code -eq 2 -and $r.Out -match 'died') 'new fleet dying early is a new alert'
    [void](JW unregister jobR)

    # 8d. a watcher that is killed hard stops counting as a watcher
    $hbK = Join-Path $tmp 'k.log'; Set-Content $hbK 'x'
    $pk = New-Dummy 'k'; Reg 'jobK' 'k' $hbK
    $wk = New-Watcher @('watch', 'jobK', '-PollSeconds', '1'); Start-Sleep -Seconds 2
    $t = Hook stop @{ stop_hook_active = $false }; Check ($t.Out -eq '') 'live watcher registered: stop hook silent'
    Stop-Process -Id $wk.Id -Force; $wk.WaitForExit()
    $t = Hook stop @{ stop_hook_active = $false }; $j = $t.Out | ConvertFrom-Json
    Check ($j.decision -eq 'block' -and $j.reason -match 'watch jobK') 'watcher killed hard (stale pid file): stop hook demands a new one'
    Kill-Dummy $pk; [void](JW unregister jobK)

    # 9. min_processes = 2: partial death
    $hbM = Join-Path $tmp 'm.log'; Set-Content $hbM 'x'
    $m1 = New-Dummy 'm'; $m2 = New-Dummy 'm'; Reg 'jobM' 'm' $hbM @('-MinProcesses', '2')
    $r = JW check; Check ($r.Code -eq 0) 'min_processes=2 with two alive: healthy'
    Kill-Dummy $m2
    $r = JW check; Check ($r.Code -eq 2 -and $r.Out -match '1 of 2') 'one of two workers dies early: immediate alert'
    Kill-Dummy $m1; [void](JW unregister jobM)

    # 10. toast: dry run by default (the toast code path is taken, nothing is displayed);
    #     a real toast only with JOB_WATCH_TEST_REAL_TOAST=1 (cannot verify it was seen)
    $realToast = $env:JOB_WATCH_TEST_REAL_TOAST -eq '1'
    $env:JOB_WATCH_TOAST = if ($realToast) { '1' } else { 'dry' }
    $wantToast = if ($realToast) { 'started' } else { 'dry-run' }
    $hbT = Join-Path $tmp 't.log'; Set-Content $hbT 'x'
    $pt = New-Dummy 't'; Reg 'jobT' 't' $hbT
    [void](JW check); Kill-Dummy $pt
    $r = JW check
    $last = (Get-Content (Join-Path $env:CLAUDE_JOB_WATCH_DIR 'alerts.log') | Select-Object -Last 1)
    Check ($last -match 'jobT' -and $last -match "toast=$wantToast") "new alert took the toast path (toast=$wantToast in alerts.log)"
    if (-not $realToast) { Write-Host 'NOTE  real toast not shown (set JOB_WATCH_TEST_REAL_TOAST=1 to show one)' }
    $env:JOB_WATCH_TOAST = '0'; [void](JW unregister jobT)

    # 10b. toast XML: silent by default; the alarm sound only with JOB_WATCH_TOAST_SOUND=on (XML printed, nothing shown)
    $toastPs = Join-Path $here 'toast.ps1'
    $saved = $env:JOB_WATCH_TOAST_SOUND
    $env:JOB_WATCH_TOAST_SOUND = $null
    $xmlOff = (& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $toastPs -Title 'T' -Body 'B' -XmlOnly) -join ''
    $env:JOB_WATCH_TOAST_SOUND = 'on'
    $xmlOn = (& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $toastPs -Title 'T' -Body 'B' -XmlOnly) -join ''
    $env:JOB_WATCH_TOAST_SOUND = $saved
    Check ($xmlOff -match "<audio silent='true'/>" -and $xmlOff -notmatch 'Notification\.Looping\.Alarm') 'toast XML is silent by default'
    Check ($xmlOn -match 'Notification\.Looping\.Alarm' -and $xmlOn -notmatch 'silent') 'toast XML keeps the alarm sound with JOB_WATCH_TOAST_SOUND=on'

    # 11. hook error path: visible, non-blocking
    $hbX = Join-Path $tmp 'x.log'; Set-Content $hbX 'x'
    Reg 'jobX' 'x' $hbX
    $env:JOB_WATCH_PWSH = $bogus
    $t = Hook prompt @{ prompt = 'hi' }
    $env:JOB_WATCH_PWSH = $null
    $j = ($t.Out -split "`n" | Where-Object { $_.StartsWith('{') } | Select-Object -First 1) | ConvertFrom-Json
    Check ($t.Code -eq 0 -and $j.systemMessage -match 'JOB-WATCH HOOK ERROR' -and -not $j.hookSpecificOutput) 'internal error: user-visible message only (never in the model context), exit 0 (non-blocking)'
    $env:JOB_WATCH_PWSH = $bogus
    $t2 = Hook prompt @{ prompt = 'hi' }
    $env:JOB_WATCH_PWSH = $null
    Check ($t2.Code -eq 0 -and -not ($t2.Out -split "`n" | Where-Object { $_.StartsWith('{') })) 'second error in the same session: logged, not shown again'
    Check ((Get-Content (Join-Path $env:CLAUDE_JOB_WATCH_DIR 'hook-errors.log')).Count -eq 2) 'both errors are in hook-errors.log'
    Check (Test-Path (Join-Path $env:CLAUDE_JOB_WATCH_DIR 'hook-errors.log')) 'internal error is logged to hook-errors.log'
    $t = Hook stop @{ stop_hook_active = 'not-bool' } ; Check ($t.Code -eq 0) 'odd input does not crash the hook'
    [void](JW unregister jobX)

    # 12. manager guard on: delegate texts, watcher asked for once per job, done notice for the watcher's session only
    $env:CLAUDE_MANAGER_GUARD = 'force'
    $hbQ = Join-Path $tmp 'q.log'; Set-Content $hbQ 'x'
    $pq = New-Dummy 'q'; Reg 'jobQ' 'q' $hbQ
    $t = Hook prompt @{ prompt = 'hi'; session_id = 'sess-1' }
    Check ($t.Out -match 'Have ONE subagent' -and $t.Out -match 'watch jobQ') 'guard on: prompt hook tells main to delegate the watcher'
    $t = Hook stop @{ stop_hook_active = $false; session_id = 'sess-1' }; Check ($t.Out -eq '') 'guard on: Stop does not block again for a watcher already asked for'
    $t = Hook stop @{ stop_hook_active = $false; session_id = 'sess-2' }; Check ($t.Out -eq '') 'guard on: another session is not asked again either (once per job)'
    $hbQ2 = Join-Path $tmp 'q2.log'; Set-Content $hbQ2 'x'; Reg 'jobQ2' 'q2' $hbQ2
    $t = Hook stop @{ stop_hook_active = $false; session_id = 'sess-1' }; $j = $t.Out | ConvertFrom-Json
    Check ($j.decision -eq 'block' -and $j.reason -match 'Have ONE subagent' -and $j.reason -match 'for job\(s\): jobQ2\.') 'guard on: a new job without watcher: Stop blocks once, only for that job'
    $t = Hook stop @{ stop_hook_active = $false; session_id = 'sess-1' }; Check ($t.Out -eq '') 'guard on: and not again'
    $env:CLAUDE_MANAGER_GUARD = 'off'
    $hbQ3 = Join-Path $tmp 'q3.log'; Set-Content $hbQ3 'x'; Reg 'jobQ3' 'q3' $hbQ3
    $t = Hook stop @{ stop_hook_active = $false; session_id = 'sess-1' }; Check ($t.Out -match 'Start each with run_in_background') 'guard off: first stop blocks with the direct command'
    $t = Hook stop @{ stop_hook_active = $false; session_id = 'sess-1' }; Check ($t.Out -eq '') 'guard off: and not again'
    [void](JW unregister jobQ3); [void](JW unregister jobQ2)
    $env:CLAUDE_MANAGER_GUARD = 'force'
    $wq = New-Watcher @('watch', 'jobQ', '-PollSeconds', '1'); Start-Sleep -Seconds 2
    Add-Content $hbQ 'JOB DONE fine'; $null = $wq.WaitForExit(15000)
    $t = Hook prompt @{ prompt = 'hi'; session_id = 'sess-2' }; Check ($t.Out -eq '') 'done notice is not given to another session'
    $t = Hook prompt @{ prompt = 'hi'; session_id = 'sess-1' }
    Check ($t.Out -match 'JOB DONE \[jobQ\]' -and $t.Out -notmatch ' ack ') 'done notice reaches the watcher session, without an ack command'
    $t = Hook prompt @{ prompt = 'hi'; session_id = 'sess-1' }; Check ($t.Out -eq '') 'done notice is given once'
    Kill-Dummy $pq
    $pz = New-Dummy 'z'; $hbZ = Join-Path $tmp 'z.log'; Set-Content $hbZ 'x'; Reg 'jobZ' 'z' $hbZ; [void](JW check)
    $wz = New-Watcher @('watch', 'jobZ', '-PollSeconds', '1'); Start-Sleep -Seconds 2
    Kill-Dummy $pz
    $t = Hook prompt @{ prompt = 'hi'; session_id = 'sess-1' }
    Check ($t.Out -match 'JOB ALERT \[jobZ\]' -and $t.Out -match 'Have a subagent investigate' -and $t.Out -notmatch '<name>') 'unhealthy job: alert text delegates the investigation'
    $t = Hook stop @{ stop_hook_active = $false; session_id = 'sess-1' }; Check ($t.Out -eq '') 'guard on: alert already shown by the prompt hook does not block the stop'
    [void](JW unregister jobZ); Stop-Process -Id $wz.Id -Force -ErrorAction SilentlyContinue
    $t = Hook subagent-stop @{ session_id = 'sess-1'; agent_id = 'a1'; agent_type = '' }
    $u = Hook prompt @{ prompt = 'hi'; session_id = 'sess-1' }; Check ($t.Out -eq '' -and $u.Out -eq '') 'internal agent (no type): no subagent-stopped message'
    $t = Hook subagent-stop @{ session_id = 'sess-1'; agent_id = 'a1'; agent_type = 'worker' }
    $u = Hook prompt @{ prompt = 'hi'; session_id = 'sess-2' }; Check ($u.Out -eq '') 'subagent-stopped line stays in its own session'
    $u = Hook prompt @{ prompt = 'hi'; session_id = 'sess-1' }; Check ($u.Out -match 'Registered long jobs' -or $u.Out -eq '') 'registered jobs: at most the short list'
    $r = JW list; Check ($r.Out -match 'no jobs registered') 'registry ends empty'
    # 13. empty registry again: stale flag, subagent-stop and prompt all silent
    $t = Hook subagent-stop @{ session_id = 'sess-9'; agent_id = 'a1'; agent_type = 'worker' }
    $u = Hook prompt @{ prompt = 'hi'; session_id = 'sess-9' }; Check ($t.Out -eq '' -and $u.Out -eq '') 'empty registry again: total silence'

    # 14. busy registry lock: the check gives up quickly instead of hanging
    $hbL = Join-Path $tmp 'l.log'; Set-Content $hbL 'x'; $pl = New-Dummy 'l'; Reg 'jobL' 'l' $hbL
    $lockf = [IO.File]::Open((Join-Path $env:CLAUDE_JOB_WATCH_DIR '.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
    $sw = [Diagnostics.Stopwatch]::StartNew(); $r = JW check -Json; $sw.Stop(); $lockf.Dispose()
    Check ($r.Code -eq 0 -and $r.Out -eq '[]' -and $sw.Elapsed.TotalSeconds -lt 12) "lock held by someone else: check -Json returns [] after $([math]::Round($sw.Elapsed.TotalSeconds,1)) s, no error"
    Kill-Dummy $pl; [void](JW unregister jobL)
}
finally {
    foreach ($id in $mine) { Stop-Process -Id $id -Force -ErrorAction SilentlyContinue }   # only processes this script started
    Remove-Item -Recurse -Force $tmp -ErrorAction SilentlyContinue
}
Write-Host "`n$fail failure(s)"
exit $(if ($fail) { 1 } else { 0 })
