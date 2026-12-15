"""Zip src/ into dist/agent-bridge.xpi (stdlib only).

Run: python -I -X utf8 build.py
"""
import json
import os
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "src")
DIST = os.path.join(HERE, "dist")


def main():
    with open(os.path.join(SRC, "manifest.json"), encoding="utf-8") as f:
        manifest = json.load(f)
    addon_id = manifest["applications"]["zotero"]["id"]
    os.makedirs(DIST, exist_ok=True)
    out = os.path.join(DIST, "agent-bridge.xpi")
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for root, _dirs, files in os.walk(SRC):
            for name in sorted(files):
                full = os.path.join(root, name)
                arc = os.path.relpath(full, SRC).replace(os.sep, "/")
                z.write(full, arc)
    print(json.dumps({"xpi": out, "id": addon_id, "version": manifest["version"],
                      "sideload_name": addon_id + ".xpi"}, indent=2))


if __name__ == "__main__":
    main()
