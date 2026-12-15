"""Tests for forbid_i_drive.py. The forbidden letter is built in code (chr(73)), never typed.

Run:  python test_forbid_i_drive.py [--cmd "<command prefix>"]
Default command: this Python interpreter running forbid_i_drive.py next to this file.
"""
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
L = chr(73)          # forbidden drive letter
l = L.lower()
BS = '\\'

CMD = [sys.executable, os.path.join(HERE, 'forbid_i_drive.py')]
if '--cmd' in sys.argv:
    CMD = sys.argv[sys.argv.index('--cmd') + 1].split(' ')


def call(tool, **tool_input):
    return json.dumps({'tool_name': tool, 'tool_input': tool_input})


# (name, stdin json, expect_deny)
CASES = [
    # deny: tools that act on paths or run commands
    ('bare drive (cd)',            call('Bash', command=f'cd {L}:'), True),
    ('bare drive (ls, lower)',     call('Bash', command=f'ls {l}:'), True),
    ('bare drive then semicolon',  call('Bash', command=f'cd {L}:; ls'), True),
    ('bare drive then &&',         call('Bash', command=f'cd {L}: && ls'), True),
    ('drive + backslash path',     call('Read', file_path=f'{L}:{BS}data{BS}a.txt'), True),
    ('drive + forward slash',      call('Read', file_path=f'{L}:/data/a.txt'), True),
    ('lower-case drive path',      call('Read', file_path=f'{l}:{BS}data'), True),
    ('long-path prefix',           call('Read', file_path=f'{BS}{BS}?{BS}{L}:{BS}data'), True),
    ('quoted double',              call('Bash', command=f'cat "{L}:{BS}a b{BS}c.txt"'), True),
    ('quoted single',              call('PowerShell', command=f"Get-Content '{L}:/a/b'"), True),
    ('quoted bare drive',          call('PowerShell', command=f"Set-Location '{L}:'"), True),
    ('Set-Location bare',          call('PowerShell', command=f'Set-Location {L}:'), True),
    ('Set-Location path',          call('PowerShell', command=f'Set-Location {L}:{BS}x'), True),
    ('cmd /c dir drive',           call('Bash', command=f'cmd /c dir {L}:'), True),
    ('cmd /c dir drive path',      call('Bash', command=f'cmd /c dir {L}:{BS}'), True),
    ('mount style',                call('Bash', command=f'ls /{l}/data'), True),
    ('wsl mount style',            call('Bash', command=f'ls /mnt/{l}/data'), True),
    ('Glob pattern',               call('Glob', pattern=f'{L}:/**/*.py'), True),
    ('Grep path',                  call('Grep', pattern='x', path=f'{L}:{BS}'), True),
    ('MCP tool with path',         call('mcp__x__open', path=f'{L}:{BS}f'), True),
    ('Edit path',                  call('Edit', file_path=f'{L}:{BS}f', old_string='a', new_string='b'), True),
    ('escaped letter in raw json', '{"tool_name":"Bash","tool_input":{"command":"cd \\u0049:"}}', True),
    ('escaped slash in raw json',  '{"tool_name":"Read","tool_input":{"file_path":"' + L + ':\\/x"}}', True),
    ('non-ASCII text, then drive', call('Bash', command=f'echo éè ; cd {L}:'), True),
    # allow
    ('word ending in letter+colon', call('Bash', command='echo WIK' + L + ': done'), False),
    ('word ending in letter+colon, path-like', call('Read', file_path=f'C:{BS}WIK{L}:{BS}x'), False),
    ('other drive',                call('Read', file_path=f'C:{BS}x'), False),
    ('other drive bare',           call('Bash', command='cd D:'), False),
    ('plain command',              call('Bash', command='ls -la /c/Users'), False),
    ('slash path with letter dir', call('Bash', command=f'ls /usr/{l}nclude/{l}x'), False),
    ('Agent prompt mentions drive', call('Agent', prompt=f'Fix the hook that blocks the {L}: drive and {L}:{BS}x paths; cd {L}:'), None),
    ('SendMessage mentions drive', call('SendMessage', message=f'about {L}:/x'), None),
    ('empty stdin',                '', False),
    ('invalid json',               '{not json ' + L + ':', False),
]

# Cases marked None are decided by the registered matcher (the hook is never invoked for these
# tools), so the script itself is not asserted on them; they are checked in matcher tests below.

MATCHER = r'^(Bash|PowerShell|Read|Write|Edit|MultiEdit|NotebookEdit|Glob|Grep|Monitor|WebFetch|CronCreate|mcp__.*)$'


def run(stdin):
    t = time.perf_counter()
    p = subprocess.run(CMD, input=stdin.encode('utf-8'), capture_output=True, timeout=30)
    ms = (time.perf_counter() - t) * 1000
    out = p.stdout.decode('utf-8', 'replace')
    denied = '"permissionDecision":"deny"' in out.replace(' ', '')
    return p.returncode, denied, ms, p.stderr.decode('utf-8', 'replace')


def main():
    import re
    fails = 0
    for name, stdin, expect in CASES:
        if expect is None:
            continue
        rc, denied, ms, err = run(stdin)
        ok = rc == 0 and denied == expect
        fails += not ok
        print(('PASS' if ok else 'FAIL'), f'{ms:6.0f} ms', ('deny ' if expect else 'allow'), name, err.strip()[:200])
    # matcher tests: tools that only carry prose must not match; acting tools must
    m = re.compile(MATCHER)
    for tool, want in [('Agent', False), ('SendMessage', False), ('AskUserQuestion', False),
                       ('TaskCreate', False), ('TaskUpdate', False), ('Skill', False),
                       ('Bash', True), ('PowerShell', True), ('Read', True), ('Write', True),
                       ('Edit', True), ('MultiEdit', True), ('NotebookEdit', True), ('Glob', True),
                       ('Grep', True), ('Monitor', True), ('mcp__a__b', True)]:
        ok = bool(m.match(tool)) == want
        fails += not ok
        print(('PASS' if ok else 'FAIL'), 'matcher', tool, 'matches' if want else 'skipped')
    print('FAILURES:', fails)
    return 1 if fails else 0


if __name__ == '__main__':
    sys.exit(main())
