# PreToolUse hook: deny any tool call whose input names a path on the I: drive (I:\ or I:/, any case). pii-allow
# Global user rule (see ~/.claude/CLAUDE.md, "Forbidden drive"). Reads the hook JSON from stdin.
$raw = [Console]::In.ReadToEnd()
try { $o = $raw | ConvertFrom-Json } catch { exit 0 }
$text = ($o.tool_input | ConvertTo-Json -Depth 20 -Compress)
# Windows PowerShell 5.1 escapes ' & < > as \uXXXX; undo that so the patterns below see the real characters.
$text = $text -replace '\\u0027', "'" -replace '\\u0026', '&' -replace '\\u003c', '<' -replace '\\u003e', '>'
# JSON escapes backslashes, so I:\ appears as I:\\ ; also match I:/ and /i/ style mounts. pii-allow
# Bare drive reference (cd I:, ls i:; ...): I: right after a space/quote, followed by end, quote, ; | & ) or backtick.
if ($text -match '(?i)(^|[^a-z0-9])i:(\\\\|/)' -or $text -match '(?i)(^|[\s"''=(])i:(["''`;|&)]|\s*(&&|;|\|)|$)' -or $text -match '(?i)(^|[\s"''=(])/(mnt/)?i/') {
    $out = @{ hookSpecificOutput = @{ hookEventName = 'PreToolUse'; permissionDecision = 'deny';
        permissionDecisionReason = 'The I: drive is strictly forbidden (global user rule). Do not access it; tell the user instead.' } }
    $out | ConvertTo-Json -Depth 5 -Compress
}
exit 0
