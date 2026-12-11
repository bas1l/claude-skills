# Anonymity rule

Commits and pushes must not carry data that identifies the machine or exposes a credential. The names and emails of the user and the collaborators are allowed.

## Allowed

- The user's and collaborators' names and emails: the configured git identity, authors already on the remote branches, emails listed in `.mailmap`, and emails listed in the repository's `.anonymity-allow` file.
- Placeholder addresses such as `someone@example.com`, and platform noreply addresses.
- Relative paths and placeholder paths (`<name>`, `someone`).

## Blocked

- Absolute machine paths: drive paths, `/home/<name>`, `/Users/<name>`, network share paths.
- API keys, tokens, passwords, private keys (found by gitleaks).
- Secret files by name: `.env` and `.env.*` (an empty `.env.example` is fine), `*.pem`, `*.key`, `*.p12`, `id_rsa*`, `credentials.json`, `.claude/settings.local.json`.
- Private network addresses and names: `10.x.x.x`, `172.16.x.x` to `172.31.x.x`, `192.168.x.x`, and hosts ending in `.home`, `.lan`, `.local`, `.internal`.
- Any email not in the allowed list.

A stricter rule of the repository itself (its own hook or continuous integration) always wins over this one.

## Where it runs

- The plugin's PreToolUse hook scans before Claude runs `git commit` or `git push` through the shell tools. Other commands are not touched.
- Where the user has installed them, git hooks scan every commit and push from a plain terminal. Install per repository only with the user's agreement: `anon-scan install`. It refuses when the repository has its own hooks setup. `anon-scan uninstall` removes it.
- gitleaks must be installed. Without it the operation is blocked, with the install command in the message.

## When something is found

1. Stop. Do not retry the command and do not work around the block.
2. Show the user the masked findings exactly as printed (file and line, kind, at most the first characters).
3. Ask which of three: fix, allow, abort.
   - Fix: edit the content (use a placeholder or an environment variable), then retry.
   - Allow: only with the user's approval. For a text finding add a line to `.anonymity-allow` (an email, a text fragment, or `path: <prefix>`), or put the marker `anon-allow` on the line. For a secret finding put the marker `gitleaks:allow` on the line.
   - Abort: leave everything as it is.
4. Never use `--no-verify`, never delete or unstage files, never rewrite history to hide a finding.
5. If the content was already pushed, say so plainly: the secret must be revoked or rotated, because removing it from history does not make it safe.
