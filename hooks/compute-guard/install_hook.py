#!/usr/bin/env python3
"""Register or remove only the compute-guard PreToolUse entry in a Claude Code settings.json (backup first, JSON validated after).

    install_hook.py --add    [--settings FILE] [--python EXE]
    install_hook.py --remove [--settings FILE]

A normal setup/install.ps1 run registers the same entry from setup/settings.hooks.json; this script exists to do
just this one hook. Other entries are left untouched. The python path is taken from --python, else from the first
existing hook entry that runs a skills/hooks script.
"""
import argparse, json, shutil, sys, time
from pathlib import Path

MATCHER = "^(Bash|PowerShell)$"
SCRIPT = "/skills/hooks/compute-guard/compute_guard.py"


def is_ours(entry):
    return any(SCRIPT in " ".join(str(x) for x in (h.get("args") or []) + [h.get("command", "")]).replace("\\", "/")
               for h in entry.get("hooks", []))


def find_python(settings):
    for ev in settings.get("hooks", {}).values():
        for e in ev:
            for h in e.get("hooks", []):
                if "/skills/hooks/" in " ".join(h.get("args") or []).replace("\\", "/") and h.get("command"):
                    return h["command"]
    return None


def main():
    ap = argparse.ArgumentParser()
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--add", action="store_true"); g.add_argument("--remove", action="store_true")
    ap.add_argument("--settings", default=str(Path.home() / ".claude" / "settings.json"))
    ap.add_argument("--python")
    a = ap.parse_args()
    path = Path(a.settings)
    settings = json.loads(path.read_text(encoding="utf-8"))
    pre = settings.setdefault("hooks", {}).setdefault("PreToolUse", [])
    kept = [e for e in pre if not is_ours(e)]
    if a.add:
        py = a.python or find_python(settings)
        if not py:
            sys.exit("no python path found; pass --python")
        script = (str(Path.home() / ".claude").replace("\\", "/")) + SCRIPT
        kept.append({"matcher": MATCHER, "hooks": [{"type": "command", "command": py, "args": [script], "timeout": 15,
                                                    "statusMessage": "Compute guard"}]})
    if kept == pre:
        print("no change"); return 0
    bak = path.with_name(path.name + ".bak-" + time.strftime("%Y%m%d-%H%M%S"))
    shutil.copy2(path, bak)
    settings["hooks"]["PreToolUse"] = kept
    text = json.dumps(settings, indent=2, ensure_ascii=False)
    json.loads(text)
    path.write_text(text, encoding="utf-8")
    json.loads(path.read_text(encoding="utf-8"))   # validate what was written
    print("%s; backup %s" % ("added" if a.add else "removed", bak)); return 0


if __name__ == "__main__":
    sys.exit(main())
