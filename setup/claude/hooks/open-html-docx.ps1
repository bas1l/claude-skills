# PostToolUse hook: after Claude writes a .html or .docx with the Write tool, open it for the user.
# HTML opens in Brave only (Chrome and Vivaldi are off limits for anything Claude triggers).
# If Brave is missing, the page is NOT opened in any other browser.
$ErrorActionPreference = 'SilentlyContinue'
try {
    $payload = [Console]::In.ReadToEnd() | ConvertFrom-Json
    $path = $payload.tool_input.file_path
    if ($payload.tool_name -eq 'Write' -and $path -and (Test-Path -LiteralPath $path)) {
        if ($path -match '\.html?$') {
            $brave = Join-Path $env:ProgramFiles 'BraveSoftware\Brave-Browser\Application\brave.exe'
            if (Test-Path -LiteralPath $brave) {
                $url = 'file:///' + ((Resolve-Path -LiteralPath $path).Path -replace '\', '/')
                Start-Process -FilePath $brave -ArgumentList @($url)
            } else {
                [Console]::Error.WriteLine("open-html-docx: Brave not found at $brave; page not opened (no other browser is used).")
            }
        } elseif ($path -match '\.docx$') {
            Start-Process -FilePath $path
        }
    }
} catch { }
exit 0
