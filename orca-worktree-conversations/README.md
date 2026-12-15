# orca-worktree-conversations

Makes Claude Code sessions started in an Orca worktree write their transcripts into the main repo's conversation folder, as a subfolder:

```
<claude config>\projects\<main-repo-encoded>\worktrees\<worktree-name>\
```

The worktree's own conversation folder (`<claude config>\projects\<worktree-encoded>`) becomes a Windows junction to that subfolder. "Encoded" is Claude Code's rule: every non-alphanumeric character of the path becomes `-`. The scripts refuse names over 200 characters instead of guessing Claude's hash.

Scripts (in `scripts/`):

- `setup-claude-junction.ps1`: creates the target and the junction. Idempotent; an existing real folder is moved into the target first; a name collision aborts before anything moves.
- `teardown-claude-junction.ps1`: removes only the junction, never the target.

Both read `ORCA_WORKTREE_PATH` (and setup `ORCA_ROOT_PATH`), which Orca sets; without them they use git in the current directory. `CLAUDE_CONFIG_DIR` overrides `~/.claude`.

## Use in a project

Orca reads `orca.yaml` from the repo's committed files, so commit it. Orca runs setup through `cmd` on Windows, where `%USERPROFILE%` expands:

```yaml
setupAgentStartupPolicy: wait-for-setup
scripts:
  setup: |
    pwsh -NoProfile -File "%USERPROFILE%\.claude\skills\orca-worktree-conversations\scripts\setup-claude-junction.ps1"
  archive: |
    pwsh -NoProfile -File "%USERPROFILE%\.claude\skills\orca-worktree-conversations\scripts\teardown-claude-junction.ps1"
```

`wait-for-setup` makes Orca hold the agent launch until setup has finished; with the default `start-immediately`, a session could write before the junction exists. Create worktrees with `orca worktree create --setup run` (or accept Orca's approval prompt for the changed script).

## Migrating an existing worktree

Close any Claude session in it, then run setup by hand with its paths (this moves the old conversation folder's contents into the target and links):

```powershell
$env:ORCA_WORKTREE_PATH = '<worktree path>'; $env:ORCA_ROOT_PATH = '<main repo path>'
pwsh -NoProfile -File scripts\setup-claude-junction.ps1
```

Check that the worktree's conversation folder is now a link.
