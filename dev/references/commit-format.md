# Commit format

## Message

Conventional Commits:

```
<type>(<scope>): <subject>

<body: what changed and why>
```

| Type | Use for |
|------|---------|
| `feat` | new behaviour |
| `fix` | a bug fix |
| `refactor` | restructuring without behaviour change |
| `docs` | documentation only |
| `test` | adding or changing tests |
| `perf` | performance |
| `style` | formatting only |
| `chore` | build, tooling, dependencies |

- Scope: the area the change touches. Take the scopes listed in the project's Dev workflow section; if none is listed, derive it from the branch name (`feature/parser-rework` gives `parser-rework`). Omit the scope when nothing fits.
- Subject: imperative, lowercase first letter, no trailing period, about 50 characters.
- Body: wrap at about 72 characters; say why. One commit holds one concern.
- Write the message with a quoted here-document so quotes and backticks survive:

```bash
git commit -m "$(cat <<'MSG'
feat(scope): subject

Body.
MSG
)"
```

- Verify with `git log -1 --stat` and report the short hash and subject.

## Phase commit

One implementation phase gives exactly one commit, made by the orchestrator after the phase result is validated. The type comes from the phase (a docs phase is `docs`, a test-only phase is `test`), not from the plan as a whole.

File set:

| Path | Action |
|------|--------|
| in the pre-existing set | exclude, unless the phase's `Files Modified` names it (then include and say so) |
| name suggests a secret | stop and report |
| the plan document | include: its ticked boxes and timestamps belong with the phase |
| anything else that is dirty | include, even if the plan did not list it: it is recorded in the phase that caused it |

An empty file set gives no commit; treat it as a phase that changed nothing. A rejected commit (hook failure) is reported with the hook's message and not retried.

```
<type>(<scope>): <phase title, imperative, lowercase>

Phase <N>/<M> of <plan title>.

<the phase's Goal line>

- <task text>
- <task text>

Checks: <the agent's Checks line, verbatim>
Plan: <plan path relative to the repository root>
```

A phase commit is a review boundary, not a release. A phase that splits an interface from its callers may not pass the tests alone. Do not reorder or merge phases to make it green; record the truth in the `Checks` line.

## Plan completion commit

`docs(<scope>): mark plan as completed` for one plan, `docs(<scope>): mark <n> plans as completed` for several. The scope names the feature (from the source branch), even when the commit lands on the base branch.
