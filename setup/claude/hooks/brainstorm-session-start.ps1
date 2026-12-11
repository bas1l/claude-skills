# SessionStart hook — nudges the dev plugin's idea stage on new-generation openers.
# Its stdout is injected into the session context. The condition is evaluated by the model
# against the user's first message; it self-gates, so it is harmless on resume/compact.
Write-Output @'
[brainstorm trigger] If the user's FIRST substantive request this session is about creating, generating, or building something NEW (a feature, script, document, tool, analysis, or plan) AND the idea is not already fully specified, offer to mature it first, before planning or coding:
  - `/dev:interview` — a structured, question-led walk through the idea that widens it and stress-tests whether the stated goal is the one they really want.
  - `/dev:idea` — afterwards, if they want it scored for plan-readiness and sharpened into a brief.
Skip entirely (do not offer) when the request is a fix, a question, a trivial edit, or already carries a complete specification. Never let it become ceremony on a well-formed ask.
'@
