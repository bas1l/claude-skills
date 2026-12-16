# claude-skills

Global Claude Code setup: skills, hooks, global `CLAUDE.md`, and the PowerShell `cc` launcher.

## New machine

Requires PowerShell 7 (`pwsh`), Git with SSH access to this repo, and Python >= 3.12 (the hooks use only the standard library; session-colocate needs 3.12).

```powershell
git clone git@github.com:bas1l/claude-skills.git $HOME\.claude\skills
pwsh -File $HOME\.claude\skills\setup\install.ps1          # add -Python <path> to pick the interpreter
```

Then open a new terminal and restart Claude Code.

## Updating

```powershell
git -C $HOME\.claude\skills pull
pwsh -File $HOME\.claude\skills\setup\install.ps1          # only needed if setup/ changed
```

Changes to skills, the TL;NR and session-colocate hook scripts, the global `CLAUDE.md` and `cc` apply on pull. Changes to `setup/claude/commands`, `setup/claude/hooks` or `setup/settings.hooks.json` apply only after the installer runs again. It is idempotent and backs up every file it changes as `<file>.bak-<timestamp>`.

## How to set up / update on a new PC: plugins and MCP servers

`setup/plugins-mcp.json` lists the plugin marketplaces, the user-scope plugins (with their enabled state) and the user-scope MCP servers this setup expects. Step 6 of `install.ps1` runs `setup/plugins-mcp.ps1`, which makes the PC match it: missing marketplaces, plugins and MCP servers are added; ones the manifest does not list are uninstalled; matching ones are left alone. Any failing `claude` command stops the run.

```powershell
git clone git@github.com:bas1l/claude-skills.git $HOME\.claude\skills    # or: git -C $HOME\.claude\skills pull
pwsh -File $HOME\.claude\skills\setup\install.ps1                         # steps 1-6
pwsh -File $HOME\.claude\skills\setup\plugins-mcp.ps1 -DryRun             # only print the plugin/MCP plan
```

Then restart Claude Code. Asking Claude Code to "fetch the latest version of the skills repo" does the pull and the install itself (rule in `setup/claude/CLAUDE.md`).

**Environment variables.** No secret is stored in the manifest. Each `env` and `headers` value of an MCP server is written as `{{env:MCP_<SERVER>_<KEY>}}`, and the installer stops, naming every unset variable, before changing anything. Set them at user scope, e.g. `[Environment]::SetEnvironmentVariable('MCP_FOO_AUTHORIZATION', 'Bearer ...', 'User')`, then open a new terminal. The current manifest needs none: its only MCP server, `consensus`, signs in with OAuth on first use.

**Refreshing the manifest.** After installing or removing a plugin, marketplace or MCP server, run

```powershell
pwsh -File $HOME\.claude\skills\setup\plugins-mcp.ps1 -Mode Capture          # rewrite setup/plugins-mcp.json
pwsh -File $HOME\.claude\skills\setup\plugins-mcp.ps1 -Mode Capture -DryRun  # only check it is current (exit 1 if not)
```

review the diff and commit it. Capture stops if an MCP server's URL or arguments look like they carry a credential inline.

**What it does not manage.**

- claude.ai connectors (Gmail, Google Drive, Google Calendar, Canva, Claude Docs): account-level, nothing to install. They appear on any PC signed in to the account.
- Plugins and MCP servers at project or local scope: they belong to a repo (`.mcp.json`, `.claude/settings.json`), not the PC.
- `@builtin` plugins, shipped with Claude Code.
- `@skills-dir` plugins (a folder in this repo with `.claude-plugin/plugin.json`, such as `dev/`): Claude Code loads them from the skills directory, so there is nothing to install or capture.
- Plugin option values (`claude plugin configure`); none are set today.
- The `claude-code-playground-mods` marketplace is a local folder. If it is missing, the installer clones `https://github.com/anthropics/claude-code-playground` to `~/claude-mods/claude-code-playground` first, which needs read access to that repo.

## Layout

| Path | What | How it reaches Claude Code |
|---|---|---|
| `<skill>/SKILL.md` | Global skills | Directly: this repo *is* `~/.claude/skills` |
| `dev/` | The `dev` plugin: planning and git workflow; see [The `dev` plugin](#the-dev-plugin) | Directly, as a skills-directory plugin |
| `scientific-writing/` | The `scientific-writing` plugin: co-writing a journal article in linked section pairs. Skills `scientific-writing:figures`, `:methods-results`, `:discussion-sota`, `:intro-conclusion`, `:abstract-title` and the coordinator `scientific-writing` (stage order, team mode, review chain, citation verification); shared rules, one iteration loop and the review-chain scripts at plugin level; retired-skill material parked in `parked/` | Directly, as a skills-directory plugin |
| `hooks/tldr-gate/` | TL;NR summary rules (UserPromptSubmit), log-only check (Stop), and a summary added on screen when a long reply has none (MessageDisplay) | Referenced in place by `settings.json` |
| `hooks/session-colocate/` | SessionStart hook: moves the session's `%TEMP%` dir (scratchpad, tasks) next to its transcript and leaves a junction ([README](hooks/session-colocate/README.md)) | Run by `hooks/session-start-launcher/` |
| `hooks/orca-worktree-junction/` | SessionStart hook (startup only): inside an Orca linked worktree, makes the worktree's project folder a junction into the main project's `worktrees\<name>\` folder by running the `orca-worktree-conversations` setup script | Run by `hooks/session-start-launcher/` |
| `orca-worktree-conversations/` | Setup and teardown scripts that make an Orca worktree's transcripts land in the main repo's conversation folder ([README](orca-worktree-conversations/README.md)) | Called by `hooks/orca-worktree-junction/` |
| `hooks/session-start-launcher/` | The single SessionStart entry: runs `orca-worktree-junction` (only when `source` is `startup`) and then `session-colocate`, one after the other, with the same stdin JSON; exit codes, stderr and stdout are combined (see the script's docstring) | Referenced in place by `settings.json` |
| `hooks/manager-guard/` | Keeps the main conversation to delegating (PreToolUse), with a per-prompt reminder and an on/off switch (UserPromptSubmit); see [Manager guard](#manager-guard) | Referenced in place by `settings.json` |
| `hooks/compute-guard/` | PreToolUse hook (Bash, PowerShell): denies heavy local modelling commands and prints the compute-runner command; see [Compute guard](#compute-guard) | Referenced in place by `settings.json` |
| `hooks/upkeep_status/` | SessionStart hook: one warning line when an upkeep run failed | Referenced in place by `settings.json` |
| `hooks/convo-guard/` | Conversation-search guard: denies access to other project folders' transcripts (PreToolUse) unless the user's own message asks for a wider search such as "all folders", which sets a per-message flag (UserPromptSubmit) | Referenced in place by `settings.json` |
| `hooks/job-watch/` | Watchdog for long background jobs: `job-watch.ps1` registers and watches jobs; the hook surfaces unhealthy or finished jobs once (UserPromptSubmit) and blocks a stop while a job is unhealthy or unwatched (Stop, SubagentStop) ([README](hooks/job-watch/README.md)) | Referenced in place by `settings.json` |
| `hooks/subagent-model/` | PreToolUse hook (Agent): assigns a model tier to a subagent call that names none, by rules only ([README](hooks/subagent-model/README.md)) | Referenced in place by `settings.json` |
| `hooks/keepwarm-12h/` | SessionStart hook: re-patches every installed cache-tax plugin version so keepwarm is always on with a rolling 12-hour window | Referenced in place by `settings.json` |
| `hooks/msg-clock/` | Time stamp on every message: prompt time (UserPromptSubmit) and reply time with turn duration (Stop), shown as a notice the model never sees | Referenced in place by `settings.json` |
| `hooks/status-trigger/` | UserPromptSubmit hook: an "eta" ping as the whole prompt always runs the `status-update` skill | Referenced in place by `settings.json` |
| `hooks/voice-latch-trigger/` | UserPromptSubmit hook: an exact "voice on" / "voice off" prompt runs the voice-latch helper directly | Referenced in place by `settings.json` |
| `upkeep/` | The `upkeep` plugin and the scheduled upkeep of this setup ([README](upkeep/README.md)): the passes and their code, plus the skills `upkeep:daily-brief`, `upkeep:weekly-rollup` and `upkeep:upkeep-review` in `upkeep/skills/` | Skills: directly, as a skills-directory plugin. Tasks: registered only with `install.ps1 -RegisterUpkeep` |
| `setup/claude/CLAUDE.md` | Global instructions | `~/.claude/CLAUDE.md` is a one-line `@import` of it |
| `setup/claude/guidance/` | Guidance read on demand ([which Claude Code feature for which purpose](setup/claude/guidance/claude-code-features.md)) | Pointer in `setup/claude/CLAUDE.md`, read in place |
| `setup/claude/hooks/` | Hook scripts that run from `~/.claude/hooks/` (`forbid_i_drive.py` and its tests) | Copied to `~/.claude/hooks/` (their state flags live there) |
| `setup/settings.hooks.json` | Hook registrations and `cleanupPeriodDays` | Merged into `~/.claude/settings.json`, which keeps its other keys; the top-level keys listed in the template are replaced, and in each listed event only this repo's own hook entries (other programs' entries are kept) |
| `setup/plugins-mcp.json` | Marketplaces, user-scope plugins and MCP servers | Reconciled by `setup/plugins-mcp.ps1` (installer step 6), which also captures it |
| `setup/pwsh/cc.ps1` | `cc` launcher | Dot-sourced from `$PROFILE` |
| `synced/` | Built-in skills that Claude Code syncs itself | Git-ignored |

Edit files in this repo, not the copies under `~/.claude`: the installer overwrites those copies (after backing them up).

## The `dev` plugin

`dev/` holds the programming workflow as one plugin. It loads with no install, because it sits in the skills directory (`.claude-plugin/plugin.json`); `/dev` shows the routing table and each step is `/dev:<step>`:

| Stage | Steps |
|---|---|
| Idea | `/dev:interview`, `/dev:idea`, `/dev:critique` |
| Plan to pull request | `/dev:plan-create`, `/dev:plan-overview`, `/dev:arch-diff`, `/dev:plan-implement`, `/dev:plan-review`, `/dev:plan-commit`, `/dev:plan-pr`, `/dev:plan-finish` |
| Branches | `/dev:wrap-up`, `/dev:publish-main` |

The steps that commit, push or open pull requests (`/dev:plan-implement`, `/dev:plan-commit`, `/dev:plan-pr`, `/dev:plan-finish`, `/dev:wrap-up`, `/dev:publish-main`) run only when the user types them. The earlier unprefixed skill names are gone; there are no aliases. Project-specific rules (commit scopes, base branches, constraints) go in a short "Dev workflow" section of each project's `CLAUDE.md`. `dev/NOTICE.md` carries the licence notice for material adapted from a third-party skill; keep it.

**Anonymity scan.** `dev/hooks/hooks.json` runs `dev/bin/anon-scan` before every `git commit` and `git push` that Claude runs (Bash and PowerShell tools). It blocks absolute machine paths, API keys, tokens and passwords, secret files by name (`.env*`, `*.pem`, `*.key`, `credentials.json`), private addresses and host names, and email addresses that are not the configured git identity, an author already on the remote, in `.mailmap`, or in `.anonymity-allow`. Findings are printed masked. On a finding: fix the content, or allow it, or abort; never bypass the hook.

- To allow a finding: add a line to `.anonymity-allow` at the repository root (an email address, a `path: <prefix>` line, or a text fragment), or mark the line itself with `anon-allow` (`pii-allow` also works; for a secret finding use `gitleaks:allow`).
- **gitleaks is required.** The secret scan uses it. Without it, commits and pushes are blocked with the install command (`winget install Gitleaks.Gitleaks` on Windows). Version 8.30.1 or later; open a new terminal after installing so `gitleaks` resolves.
- **Optional, per repository:** `dev/bin/anon-scan install` writes `pre-commit` and `pre-push` git hooks so the same scan also covers commits made from a plain terminal. Run it only in a repository where you want that; it refuses when `core.hooksPath` is set, when a hook file already exists, or when the repository has its own `.githooks/`, as this one does. `dev/bin/anon-scan uninstall` removes only hooks it wrote.
- In this repository both guards run on every commit, `.githooks/` and the plugin's; the stricter one decides.

## Manager guard

`hooks/manager-guard/manager_guard.py` enforces the manager-only section of `setup/claude/CLAUDE.md`. On the main thread (hook input without `agent_id`) it denies Bash, PowerShell, Read, Edit, Write, NotebookEdit, Grep, Glob, WebFetch, WebSearch, Monitor and the Claude in Chrome tools, and tells the agent to delegate. Subagents and all other tools are unaffected. In Code Mode, `REPL` stays open and the calls inside it are checked.

- **Switch, per session:** type `manager off`, `manager on` or `manager status` as the whole prompt. Task notifications and peer messages arrive wrapped, so they cannot match; scheduling the phrase (CronCreate, ScheduleWakeup) is denied.
- **Exempt:** headless `claude -p` (`CLAUDE_CODE_ENTRYPOINT=sdk-cli`) and any session started with `CLAUDE_MANAGER_GUARD=off`. Set that variable for worker sessions that another program starts as top-level sessions.
- **Failure:** on bad input or a crash the guard writes to stderr and lets the call through, so it cannot lock you out.
- **Limit:** the off-state is a file under `~/.claude/state/manager-guard/`, which a subagent could technically write.

Register without the other install steps: `pwsh -File $HOME\.claude\skills\setup\install.ps1 -SettingsOnly $HOME\.claude\settings.json`. Tests: `python -m pytest hooks/manager-guard`.

## Compute guard

`hooks/compute-guard/compute_guard.py` keeps heavy modelling work off the PC when the private runner (`private-compute-server/`, git-ignored, holds the host data) is configured. It denies, in Bash and PowerShell, for main thread and subagents alike: Python scripts, `-c` code or stdin that import build123d, OCP, cadquery, trimesh or manifold3d (directly or through local modules, two levels), in a project with `config/compute.json` or `cad/params.py` or under a `cad` folder; pytest on such tests; headless `orca-slicer` (`--slice`, `--outputdir`, `--export-*`). The denial text holds the exact runner command. Never blocked: the runner, ssh/scp, git, editors, Blender, `python -c` without those imports or that only prints a library version, imports that occur only in comments or strings, GUI OrcaSlicer, pytest elsewhere, and `scripts/view_step.py` (the cad-modeling display-only viewer template) while its content equals the template (normalised sha256; a renamed build script does not match). Workflow: build on the runner, pull the STEP, view it locally. `cad/assembly.py` stays denied. The denial text does not name the override; it only says the user can lift the guard. No `server.json` in the runner folder = no-op.

- **Server unreachable:** the call is still denied, with a message to ask the user; nothing runs locally by itself.
- **Override (user only):** set `COMPUTE_GUARD=off` in the environment of the Claude Code session, or create `~/.claude/state/compute-guard/off`. Agents must not set either.
- **Failure:** a crash or bad input logs to stderr and `~/.claude/state/compute-guard/guard.log` and lets the call through.
- **Limit:** it reads command text and script imports only. It cannot see a script built at run time, a program started from inside another script, an interpreter given by an unusual wrapper, or a project it cannot match (no marker, not under `cad`).
- **Install:** the registration is in `setup/settings.hooks.json`, so a normal `install.ps1` run adds it. To register only this hook, merge its PreToolUse entry by hand (backup first). **Undo:** remove that entry from `~/.claude/settings.json` (or run `python hooks/compute-guard/install_hook.py --remove`). Tests: `python -m pytest hooks/compute-guard`.

## `cc` launcher

`cc [compound] [extra claude flags]`. The compound is any mix of these tokens, in any order and without spaces:

| Token | Meaning | Default |
|---|---|---|
| `2` | Account B (`CLAUDE_CONFIG_DIR=~/.claude-account-2`) | Account A |
| `o` / `h` / `s` | Opus / Haiku / Sonnet | Sonnet |
| `dsp` | `--dangerously-skip-permissions` | off |

```text
cc          Account A, Sonnet
cc o        Account A, Opus
cc dsp      Account A, Sonnet, skip permissions
cc dspo     Account A, Opus, skip permissions
cc 2hdsp    Account B, Haiku, skip permissions
cc dsp -c   Account A, Sonnet, skip permissions, continue the last session
```

## Public repository — no personal data

This repository is public. Never commit personal data. Git hooks (`.githooks/`, enabled by `setup/install.ps1` via `core.hooksPath`) and the `pii-guard` GitHub workflow both run `.githooks/pii-scan.sh` and block:

- real email addresses, except `*@users.noreply.github.com`, `noreply@github.com`, `noreply@anthropic.com`, `git@github.com` and `*@example.com/.org/.invalid`;
- absolute machine paths (`X:\...`, `X:/...`, `/Users/<name>`, `/home/<name>`), except `C:\Program Files*`, `C:\WINDOWS` and placeholders (`someone`, `x`, `<...>`); <!-- pii-allow -->
- the global git identity email (`git config --global user.email`) and any term listed one per line in `.githooks/denylist.local` (gitignored, case-insensitive, fixed strings; create it per machine, for example with your name);
- commits whose author or committer email is not a noreply address (use `git config user.email "<id>+<login>@users.noreply.github.com"` in this repo); the pre-push hook refuses them.

A deliberate, harmless line (a test fixture, a documented example) is exempted by putting `pii-allow` on it. Never use `--no-verify`; fix the content instead.
