"""Conversation-search guard (global user rule "Past-conversation search").

Two modes, selected by the first argument:

  guard   PreToolUse. Denies any access to the transcripts of a project folder other than
          the current one (transcripts: <claude dir>/projects/<folder>/*.jsonl and
          <folder>/<session>/subagents/*.jsonl). The current folder is derived from the hook
          input's `cwd` the way Claude Code names folders (every non-alphanumeric character
          becomes "-"). If that folder is a junction (Orca worktrees), its real target is
          allowed too. Allowed: current folder, anything under a `memory` folder, non-.jsonl
          files, plain folder listings. Also denies any tool call that touches the wide-scope
          flag folder, so the model cannot create the flag itself.
  prompt  UserPromptSubmit. If the user's own message asks for a wider search ("all folders",
          "every project", "widen the search" ...), writes a per-session flag file; otherwise
          removes it. The flag therefore lasts until the next user message (and at most TTL).

Flag: <claude dir>/state/wide-search-flags/<session_id>.json
Claude dir: $CLAUDE_CONFIG_DIR, else ~/.claude.

Best effort against accidental widening, not against a model that deliberately obfuscates
paths. Fast path: tool_input is parsed once; no path scan unless it mentions projects, jsonl,
.claude, the flag folder or find-conversation (Grep and Glob always take the path checks).
"""
import fnmatch
import json
import os
import re
import sys
import time

FLAG_DIR_NAME = 'wide-search-flags'
TTL_SECONDS = 6 * 3600

WILD = re.compile(r'[*?\[\]{}$%~]')
SPLIT = re.compile(r'''[\s"'`|;&<>()=,]+''')
SEGMENTS = re.compile(r'\|\||&&|[;|\n]')
LIST_CMDS = {'ls', 'dir', 'get-childitem', 'gci', 'test-path', 'get-item', 'stat', 'll'}
RECURSIVE = re.compile(r'(?:^|\s)(?:-[rR][A-Za-z]*|-[a-zA-Z]*R[a-zA-Z]*|--recursive|/[sS])(?=\s|$)')
WIDE_PHRASES = re.compile(
    r'(?i)\b(?:all|every|any|other|the other|all my|all the)\s+(?:claude\s+)?(?:folders?|projects?|directories)\b'
    r'|\beverywhere\b'
    r'|\ball\s+(?:my\s+|the\s+)?(?:past\s+|previous\s+)?(?:conversations?|sessions?)\b'
    r'|\b(?:widen|broaden|expand|extend)\w*\s+(?:the\s+|this\s+|your\s+|that\s+)?(?:conversation\s+|session\s+)?(?:search|scope)\b'
    r'|\bwider\s+(?:search|scope)\b'
    r'|\bacross\s+(?:all\s+)?(?:projects|folders)\b'
    r'|\boutside\s+(?:this|the\s+current)\s+(?:folder|project)\b')

REASON = ('Blocked by the past-conversation search rule (global user rule). Transcripts of other '
          'project folders may be read only when the user explicitly asks for a wider search in '
          'their own message. Use the find-conversation skill (scope: the current folder, today, '
          'last 10 messages). If a wider search seems needed, ask the user; do not widen it yourself. '
          'The wide-scope flag cannot be created or read by the assistant.')


# ---------------------------------------------------------------- helpers
def claude_dir():
    return os.environ.get('CLAUDE_CONFIG_DIR') or os.path.join(os.path.expanduser('~'), '.claude')


def norm(text):
    text = text.replace('\\', '/')
    return re.sub(r'(?<!^)/{2,}', '/', text)


def norm_path(p):
    p = norm(p).rstrip('/').lower()
    return re.sub(r'^/([a-z])/', r'\1:/', p)


def encode(path):
    return re.sub(r'[^A-Za-z0-9]', '-', path.rstrip('\\/'))


def flag_path(session_id):
    sid = re.sub(r'[^A-Za-z0-9_-]', '', session_id or '')
    return os.path.join(claude_dir(), 'state', FLAG_DIR_NAME, (sid or 'none') + '.json')


def flag_valid(session_id):
    try:
        age = time.time() - os.path.getmtime(flag_path(session_id))
    except OSError:
        return False
    return 0 <= age < TTL_SECONDS


def deny(reason=REASON):
    sys.stdout.write(json.dumps({'hookSpecificOutput': {
        'hookEventName': 'PreToolUse',
        'permissionDecision': 'deny',
        'permissionDecisionReason': reason}}))


def tool_strings(ti):
    out = []
    if isinstance(ti, dict):
        for v in ti.values():
            if isinstance(v, str):
                out.append(v)
            elif isinstance(v, (dict, list)):
                out.append(json.dumps(v, ensure_ascii=False))
    return out


class Ctx:
    """Current folder facts, computed lazily (slow path only)."""

    def __init__(self, cwd):
        self.cwd = cwd or ''
        self.cdir = norm_path(claude_dir())
        self.pdir = self.cdir + '/projects'
        self.enc = encode(self.cwd).lower() if self.cwd else ''
        self.real = ()
        if self.enc:
            link = os.path.join(claude_dir(), 'projects', encode(self.cwd))
            try:
                if os.path.exists(link):
                    rel = os.path.relpath(os.path.realpath(link), os.path.realpath(os.path.join(claude_dir(), 'projects')))
                    if not rel.startswith('..') and rel.lower() != self.enc:
                        self.real = tuple(c.lower() for c in norm(rel).split('/') if c)
            except (OSError, ValueError):
                pass

    def prefix_ok(self, comps, i):
        if i == 0:
            return False
        prev = comps[i - 1].lower()
        if prev == '.claude' or 'claude_config_dir' in prev:
            return True
        return norm_path('/'.join(comps[:i])) == self.cdir

    def refs(self, text):
        """References to the projects root or a folder in it: (folder or None, rest comps).
        ('<anc>', ...) marks the bare claude dir (an ancestor of the projects root)."""
        found = []
        for tok in SPLIT.split(norm(text)):
            if not tok:
                continue
            comps = tok.split('/')
            stripped = [c for c in comps]
            while stripped and stripped[-1] == '':
                stripped.pop()
            if stripped and (stripped[-1].lower() == '.claude' or norm_path('/'.join(stripped)) == self.cdir):
                found.append(('<anc>', []))
            for i, c in enumerate(comps):
                cl = c.lower()
                nxt = comps[i + 1] if i + 1 < len(comps) else None
                ok = self.prefix_ok(comps, i)
                literal = cl == 'projects' and (ok or (nxt is not None and re.match(r'^[A-Za-z]--', nxt)))
                wildp = ok and WILD.search(c) and fnmatch.fnmatch('projects', cl)
                if literal or wildp:
                    folder = nxt if nxt else None
                    rest = [x for x in comps[i + 2:] if x != ''] if nxt is not None else []
                    found.append((folder, rest))
        return found

    def classify(self, ref):
        """'ok' (allowed) or 'other' (covers a folder that is not the current one)."""
        folder, rest = ref
        if folder == '<anc>':
            return 'anc'
        restl = [x.lower() for x in rest]
        if 'memory' in restl:
            return 'ok'
        if folder and not WILD.search(folder):
            fl = folder.lower()
            if fl == self.enc:
                return 'ok'
            if self.real and (fl,) + tuple(restl[:len(self.real) - 1]) == self.real:
                return 'ok'
            if rest and '.' in rest[-1] and not WILD.search(rest[-1]) and not rest[-1].lower().endswith('.jsonl'):
                return 'ok'          # an explicit non-.jsonl file
        return 'other'

    def is_ancestor(self, base):
        b = norm_path(base) if base else ''
        return bool(b) and (self.pdir == b or self.pdir.startswith(b + '/'))


def jsonl_possible(last):
    last = (last or '').lower()
    return fnmatch.fnmatch('a.jsonl', last) or fnmatch.fnmatch('x/a.jsonl', last)


def pure_listing(text):
    low = text.lower()
    if '.jsonl' in low or RECURSIVE.search(text):
        return False
    for seg in SEGMENTS.split(text):
        seg = seg.strip().lstrip('&(').strip()
        if not seg:
            continue
        if seg.split()[0].lower() not in LIST_CMDS:
            return False
    return True


# ---------------------------------------------------------------- guard
def check_command(ctx, text):
    refs = ctx.refs(text)
    for ref in refs:
        kind = ctx.classify(ref)
        if kind == 'ok':
            continue
        if kind == 'anc':
            for seg in SEGMENTS.split(text):
                if any(r[0] == '<anc>' for r in ctx.refs(seg)) and (
                        RECURSIVE.search(seg) or re.search(r'(?i)\b(?:rg|find|fd|tree|ag|findstr)\b', seg)):
                    return False
            continue
        if not pure_listing(text):
            return False
    # find-conversation -Cwd <other folder> widens the scope without naming the projects folder
    if 'find-conversation' in text.lower():
        m = re.search(r'(?i)-cwd\s+(?:"([^"]+)"|\'([^\']+)\'|(\S+))', text)
        if m:
            val = next(g for g in m.groups() if g)
            if encode(val).lower() != ctx.enc:
                return False
    return True


def check_tool(ctx, tool, ti):
    """True if allowed."""
    if tool in ('Bash', 'PowerShell', 'Monitor'):
        return check_command(ctx, ti.get('command') or '')
    if tool == 'Read':
        fp = ti.get('file_path') or ''
        for ref in ctx.refs(fp):
            if ctx.classify(ref) == 'other' and (fp.lower().endswith('.jsonl') or WILD.search(fp.replace('\\', '/').split('/')[-1] or '')):
                return False
        return True
    if tool == 'Glob':
        base = ti.get('path') or ctx.cwd
        pattern = ti.get('pattern') or ''
        last = norm(pattern).rstrip('/').split('/')[-1]
        if not jsonl_possible(last):
            return True
        full = norm(base).rstrip('/') + '/' + norm(pattern)
        for ref in ctx.refs(full):
            if ctx.classify(ref) in ('other', 'anc'):
                return False
        if ctx.is_ancestor(base) and ('**' in pattern or 'projects' in pattern.lower()):
            return False
        return True
    if tool == 'Grep':
        base = ti.get('path') or ctx.cwd
        glob = ti.get('glob') or ''
        typ = (ti.get('type') or '').lower()
        glob_last = norm(glob).rstrip('/').split('/')[-1] if glob else ''
        reaches_jsonl = (jsonl_possible(glob_last) if glob else True) and typ not in (
            'md', 'py', 'js', 'ts', 'txt', 'yaml', 'toml', 'html', 'css', 'sh', 'ps1', 'java', 'go', 'rust', 'c', 'cpp')
        if not reaches_jsonl:
            return True
        for ref in ctx.refs(base):
            k = ctx.classify(ref)
            if k == 'other' or k == 'anc':
                return False
        return True
    return True


def guard():
    raw = sys.stdin.buffer.read().decode('utf-8', errors='replace')
    try:
        data = json.loads(raw)
    except ValueError:
        return 0
    if not isinstance(data, dict):
        return 0
    tool = data.get('tool_name') or ''
    ti = data.get('tool_input')
    if not isinstance(ti, dict):
        return 0
    strings = tool_strings(ti)
    joined = '\n'.join(strings).lower()
    # The flag folder is off limits to every tool, flag valid or not.
    if FLAG_DIR_NAME in joined:
        deny()
        return 0
    if tool not in ('Grep', 'Glob'):
        if not any(t in joined for t in ('projects', 'jsonl', '.claude', 'find-conversation')):
            return 0
    if flag_valid(data.get('session_id')):
        return 0
    ctx = Ctx(data.get('cwd'))
    if not check_tool(ctx, tool, ti):
        deny()
    return 0


# ---------------------------------------------------------------- prompt
def prompt():
    raw = sys.stdin.buffer.read().decode('utf-8', errors='replace')
    try:
        data = json.loads(raw)
    except ValueError:
        return 0
    if not isinstance(data, dict):
        return 0
    path = flag_path(data.get('session_id'))
    text = data.get('prompt') or ''
    try:
        if isinstance(text, str) and WIDE_PHRASES.search(text):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            with open(path, 'w', encoding='utf-8') as f:
                json.dump({'session_id': data.get('session_id'), 'written': time.time()}, f)
        elif os.path.exists(path):
            os.remove(path)
    except OSError:
        pass
    return 0


if __name__ == '__main__':
    mode = sys.argv[1] if len(sys.argv) > 1 else 'guard'
    sys.exit(prompt() if mode == 'prompt' else guard())
