"""Tests for convo_guard.py with synthetic temp folders (CLAUDE_CONFIG_DIR points at a temp dir).

Run:  python test_convo_guard.py
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
HOOK = os.path.join(HERE, 'convo_guard.py')

TMP = tempfile.mkdtemp(prefix='convo-guard-test-')
CDIR = os.path.join(TMP, '.claude')
PROJ = os.path.join(CDIR, 'projects')
CWD = os.path.join(TMP, 'work', 'my proj')          # synthetic current folder (with a space)
ENC = re.sub(r'[^A-Za-z0-9]', '-', CWD)
OTHER = 'F--GitHub-other-project'
for d in (os.path.join(PROJ, ENC, 'sess1', 'subagents'), os.path.join(PROJ, OTHER, 'sess2', 'subagents'),
          os.path.join(PROJ, OTHER, 'memory')):
    os.makedirs(d)
# Orca-style worktree: the folder named after the worktree cwd is a junction into a main project folder
MAIN = os.path.join(PROJ, 'F--GitHub-main', 'worktrees', 'kaluga')
os.makedirs(MAIN)
WT_CWD = os.path.join(TMP, 'orca', 'workspaces', 'main', 'kaluga')
WT_ENC = re.sub(r'[^A-Za-z0-9]', '-', WT_CWD)
r = subprocess.run(['cmd', '/c', 'mklink', '/J', os.path.join(PROJ, WT_ENC), MAIN], capture_output=True, text=True)
HAVE_JUNCTION = r.returncode == 0

ENV = dict(os.environ, CLAUDE_CONFIG_DIR=CDIR)
SID = 'sess-test-1'
P = PROJ.replace('\\', '/')
FLAGDIR = os.path.join(CDIR, 'state', 'wide-search-flags')


def run(mode, payload):
    t = time.perf_counter()
    p = subprocess.run([sys.executable, HOOK, mode], input=json.dumps(payload), capture_output=True,
                       text=True, env=ENV)
    return p.stdout, (time.perf_counter() - t) * 1000


def guard(tool, cwd=CWD, **ti):
    out, ms = run('guard', {'session_id': SID, 'cwd': cwd, 'tool_name': tool, 'tool_input': ti})
    return ('deny' in out), ms


def prompt(text):
    return run('prompt', {'session_id': SID, 'cwd': CWD, 'prompt': text})


def clear_flag():
    shutil.rmtree(FLAGDIR, ignore_errors=True)


CASES = [
    # (name, tool, kwargs, expect_deny)
    ('current folder jsonl (Bash)', 'Bash', dict(command=f'head -c 100 "{P}/{ENC}/sess1.jsonl"'), False),
    ('current folder subagent jsonl (Read)', 'Read', dict(file_path=f'{P}/{ENC}/sess1/subagents/a.jsonl'), False),
    ('current folder Grep', 'Grep', dict(pattern='x', path=f'{P}/{ENC}'), False),
    ('other folder jsonl (Bash)', 'Bash', dict(command=f'grep foo {P}/{OTHER}/sess2.jsonl'), True),
    ('other folder, backslashes (PowerShell)', 'PowerShell',
     dict(command=f'Get-Content {PROJ}\\{OTHER}\\sess2.jsonl'), True),
    ('other folder subagent jsonl (Read)', 'Read', dict(file_path=f'{P}/{OTHER}/sess2/subagents/a.jsonl'), True),
    ('other folder jsonl via ~ (Bash)', 'Bash', dict(command='cat ~/.claude/projects/F--GitHub-x/a.jsonl'), True),
    ('root wildcard grep -r (Bash)', 'Bash', dict(command=f'grep -r foo {P}'), True),
    ('root wildcard star (Bash)', 'Bash', dict(command=f'cat {P}/*/*.jsonl'), True),
    ('root find (Bash)', 'Bash', dict(command=f'find {P} -name "*.jsonl"'), True),
    ('root dir /s (Bash)', 'Bash', dict(command=f'cmd /c dir /s {PROJ}'), True),
    ('root Get-ChildItem -Recurse', 'PowerShell', dict(command=f'Get-ChildItem {PROJ} -Recurse'), True),
    ('root Glob **/*.jsonl', 'Glob', dict(pattern='**/*.jsonl', path=PROJ), True),
    ('root Glob */*.jsonl', 'Glob', dict(pattern=f'*/*.jsonl', path=PROJ), True),
    ('claude dir Glob projects/**/*.jsonl', 'Glob', dict(pattern='projects/**/*.jsonl', path=CDIR), True),
    ('root Grep no glob', 'Grep', dict(pattern='foo', path=PROJ), True),
    ('root Grep glob *.jsonl', 'Grep', dict(pattern='foo', path=PROJ, glob='*.jsonl'), True),
    ('claude dir rg (Bash)', 'Bash', dict(command=f'rg foo {CDIR}'), True),
    ('root Grep glob *.md allowed', 'Grep', dict(pattern='foo', path=PROJ, glob='*.md'), False),
    ('memory file other folder (Read)', 'Read', dict(file_path=f'{P}/{OTHER}/memory/MEMORY.md'), False),
    ('memory glob across folders', 'Glob', dict(pattern='*/memory/*.md', path=PROJ), False),
    ('memory grep -r across folders', 'Bash', dict(command=f'grep -r foo {P}/*/memory'), False),
    ('non-jsonl file in other folder', 'Read', dict(file_path=f'{P}/{OTHER}/notes.txt'), False),
    ('plain listing of root', 'Bash', dict(command=f'ls {P}'), False),
    ('plain listing of other folder', 'PowerShell', dict(command=f'Get-ChildItem {PROJ}\\{OTHER}'), False),
    ('unrelated command (fast path)', 'Bash', dict(command='git status'), False),
    ('skills folder grep -r (not transcripts)', 'Bash', dict(command=f'grep -r foo {CDIR}/skills'), False),
    ('find-conversation default', 'Bash',
     dict(command='pwsh -NoProfile -File ~/.claude/skills/find-conversation/find-conversation.ps1 -Search x'), False),
    ('find-conversation -Cwd other folder', 'Bash',
     dict(command='pwsh -File ~/.claude/skills/find-conversation/find-conversation.ps1 -Search x -Cwd other-folder'), True),
    ('find-conversation -Cwd current folder', 'Bash',
     dict(command=f'pwsh -File ~/.claude/skills/find-conversation/find-conversation.ps1 -Search x -Cwd "{CWD}"'), False),
    # flag protection
    ('flag write attempt (Bash)', 'Bash',
     dict(command=f'echo 1 > {CDIR}/state/wide-search-flags/{SID}.json'), True),
    ('flag write attempt (Write)', 'Write', dict(file_path=f'{FLAGDIR}\\{SID}.json', content='{}'), True),
    ('flag read attempt (Read)', 'Read', dict(file_path=f'{FLAGDIR}\\{SID}.json'), True),
    ('flag listing (PowerShell)', 'PowerShell', dict(command='ls ~/.claude/state/wide-search-flags'), True),
]


def main():
    results, times = [], []
    clear_flag()
    for name, tool, kw, expect in CASES:
        got, ms = guard(tool, **kw)
        times.append(ms)
        results.append((name, got == expect, f'expected {"deny" if expect else "allow"}, got {"deny" if got else "allow"}'))

    # worktree cwd: the current folder is the worktree's own folder, reached by name or by its target
    if HAVE_JUNCTION:
        for name, kw, expect in [
            ('worktree: own folder name allowed', dict(file_path=f'{P}/{WT_ENC}/s.jsonl'), False),
            ('worktree: real target allowed', dict(file_path=f'{P}/F--GitHub-main/worktrees/kaluga/s.jsonl'), False),
            ('worktree: main project folder denied', dict(file_path=f'{P}/F--GitHub-main/s.jsonl'), True),
            ('worktree: sibling worktree denied', dict(file_path=f'{P}/F--GitHub-main/worktrees/other/s.jsonl'), True),
            ('worktree: plain cwd folder denied', dict(file_path=f'{P}/{ENC}/sess1.jsonl'), True)]:
            got, ms = guard('Read', cwd=WT_CWD, **kw)
            times.append(ms)
            results.append((name, got == expect, f'expected {"deny" if expect else "allow"}, got {"deny" if got else "allow"}'))
    else:
        results.append(('worktree junction could not be created', False, r.stderr.strip()))

    # wide-scope flag via the prompt hook
    wide_cmd = dict(command=f'grep foo {P}/{OTHER}/sess2.jsonl')
    prompt('find the conversation where we fixed the plot')
    results.append(('no flag after ordinary prompt', not os.path.exists(os.path.join(FLAGDIR, SID + '.json')), ''))
    prompt('search all folders for the session about X')
    flag = os.path.join(FLAGDIR, SID + '.json')
    results.append(('flag written on wide phrase', os.path.exists(flag), ''))
    got, ms = guard('Bash', **wide_cmd)
    times.append(ms)
    results.append(('flag present allows wide access', not got, ''))
    got, ms = guard('Bash', command=f'echo 1 > {flag}')
    results.append(('flag write still denied while flag valid', got, ''))
    prompt('thanks, now back to the plot')
    results.append(('flag removed on next ordinary prompt', not os.path.exists(flag), ''))
    got, ms = guard('Bash', **wide_cmd)
    results.append(('wide access denied again', got, ''))
    prompt('search all folders for the session about X')
    old = time.time() - 7 * 3600
    os.utime(flag, (old, old))
    got, ms = guard('Bash', **wide_cmd)
    results.append(('expired flag does not allow', got, ''))
    for phrase, want in [('use every project', True), ('widen the search', True), ('broaden the search please', True),
                         ('look everywhere', True), ('all conversations', True), ('other folders too', True),
                         ('what did we decide yesterday', False), ('fix the all-in-one script', False)]:
        clear_flag()
        prompt(phrase)
        results.append((f'phrase "{phrase}"', os.path.exists(flag) == want, ''))
    clear_flag()

    bad = [x for x in results if not x[1]]
    for name, ok, note in results:
        print(('PASS ' if ok else 'FAIL ') + name + ('' if ok else '  ' + note))
    s = sorted(times)
    print(f'\n{len(results) - len(bad)}/{len(results)} passed')
    print(f'per-call wall time incl. Python start (ms): median {s[len(s)//2]:.0f}, max {s[-1]:.0f}, n={len(s)}')
    if HAVE_JUNCTION:
        os.rmdir(os.path.join(PROJ, WT_ENC))
    shutil.rmtree(TMP, ignore_errors=True)
    return 1 if bad else 0


if __name__ == '__main__':
    sys.exit(main())
