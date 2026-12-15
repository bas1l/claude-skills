# Windows toast notification. Runs under Windows PowerShell 5.1 (powershell.exe) because
# PowerShell 7 cannot load the WinRT toast types. Called by job-watch.ps1; exits 1 with the
# error on stderr if the toast cannot be raised.
param(
    [Parameter(Mandatory)] [string] $Title,
    [Parameter(Mandatory)] [string] $Body
)
$ErrorActionPreference = 'Stop'
try {
[void][Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]
[void][Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom.XmlDocument, ContentType = WindowsRuntime]
if ($Body.Length -gt 220) { $Body = $Body.Substring(0, 217) + '...' }
$t = [Security.SecurityElement]::Escape($Title)
$b = [Security.SecurityElement]::Escape($Body)
$xml = New-Object Windows.Data.Xml.Dom.XmlDocument
$xml.LoadXml("<toast><visual><binding template='ToastGeneric'><text>$t</text><text>$b</text></binding></visual><audio src='ms-winsoundevent:Notification.Looping.Alarm' loop='false'/></toast>")
$toast = New-Object Windows.UI.Notifications.ToastNotification $xml
# Windows PowerShell's own app id: a registered id is required for the toast to be shown.
$appId = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe'
[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($appId).Show($toast)
} catch {
    # Started detached by job-watch.ps1: nobody reads stderr, so log the failure.
    $base = if ($env:CLAUDE_JOB_WATCH_DIR) { $env:CLAUDE_JOB_WATCH_DIR } else { Join-Path $HOME '.claude\job-watch' }
    Add-Content -LiteralPath (Join-Path $base 'hook-errors.log') -Value ("{0} job-watch toast failed: {1}" -f (Get-Date -Format s), $_.Exception.Message)
    exit 1
}
