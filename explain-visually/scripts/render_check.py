#!/usr/bin/env python3
"""Check a page in headless Brave, with no window and no browser tab on screen.

    python render_check.py page.html --work <folder> [--test clicks.js]

Writes to <folder>: one PNG per tab (or page.png), and cold_read.txt with all the
text the page shows, for the cold read. Exit 1 on a script error, overlapping or
clipped SVG labels, sideways scrolling, or a failed click test.

clicks.js runs in a temporary copy after load and calls check("what", condition);
labelProblems() returns the label problems of whatever state it has clicked to.
"""
import argparse
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

CHROME = r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe"  # Brave only: Chrome and Vivaldi are off limits
WIDTH = 1000

PROBE = r"""
window.__checks=[];
function check(name,ok){window.__checks.push({name:name,ok:!!ok});}
/* Call labelProblems() in a click test to check a state the page reaches only by clicking. */
function labelProblems(){
  var problems=[];
  document.querySelectorAll("svg").forEach(function(svg){
    var box=svg.getBoundingClientRect();
    if(box.width===0)return;
    var items=[...svg.querySelectorAll("text")].map(function(t){return {t:t.textContent,r:t.getBoundingClientRect()};});
    items.forEach(function(a,i){
      if(a.r.left<box.left-1||a.r.right>box.right+1||a.r.top<box.top-1||a.r.bottom>box.bottom+1)
        problems.push("clipped label: "+a.t);
      items.slice(i+1).forEach(function(b){
        var w=Math.min(a.r.right,b.r.right)-Math.max(a.r.left,b.r.left);
        var h=Math.min(a.r.bottom,b.r.bottom)-Math.max(a.r.top,b.r.top);
        if(w>1&&h>3)problems.push("overlapping labels: "+a.t+" | "+b.t);
      });
    });
  });
  return problems;
}
window.addEventListener("load",function(){
  var problems=[];
  var main=document.querySelector("main");
  var text=main?main.innerText:"";
  var labels=[...document.querySelectorAll("svg")].filter(function(v){return v.getBoundingClientRect().width>0;})
    .flatMap(function(v){return [...v.querySelectorAll("text")].map(function(t){return t.textContent;});});
  problems=problems.concat(labelProblems());
  __TEST__
  var root=document.documentElement;
  if(root.scrollWidth>root.clientWidth)problems.push("page scrolls sideways");
  var err=document.getElementById("page-error");
  if(err)problems.push(err.textContent);
  var out=document.createElement("pre");
  out.id="__probe";out.style.display="none";
  out.textContent=JSON.stringify({problems:problems,checks:window.__checks,height:root.scrollHeight,text:text,labels:labels});
  document.body.appendChild(out);
});
"""


def page_session(url, width, height, profile, probe=False, png=None, timeout=60):
    """Brave's one-shot --screenshot/--dump-dom never exits here, so drive it over the DevTools protocol."""
    import base64, time, websocket
    port_file = Path(profile) / "DevToolsActivePort"
    port_file.unlink(missing_ok=True)
    proc = subprocess.Popen(
        [CHROME, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
         f"--user-data-dir={profile}", "--remote-debugging-port=0", f"--window-size={width},{height}", "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        end = time.time() + timeout
        while not port_file.exists():
            if time.time() > end:
                raise RuntimeError("Brave did not open its DevTools port")
            time.sleep(0.2)
        time.sleep(0.3)
        port = port_file.read_text().split()[0]
        import urllib.request
        tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{port}/json", timeout=10))
        ws = websocket.create_connection([t for t in tabs if t["type"] == "page"][0]["webSocketDebuggerUrl"], timeout=timeout)
        n = [0]

        def call(method, **params):
            n[0] += 1
            ws.send(json.dumps({"id": n[0], "method": method, "params": params}))
            while True:
                r = json.loads(ws.recv())
                if r.get("id") == n[0]:
                    if "error" in r:
                        raise RuntimeError(f"{method}: {r['error']}")
                    return r["result"]

        call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1, mobile=False)
        call("Page.navigate", url=url)
        dom = None
        end = time.time() + 15
        while time.time() < end:
            time.sleep(0.5)
            if call("Runtime.evaluate", expression="document.readyState")["result"].get("value") != "complete":
                continue
            if not probe:
                break
            dom = call("Runtime.evaluate", expression="(document.getElementById('__probe')||{}).textContent")["result"].get("value")
            if dom:
                break
        if probe and not dom:
            raise RuntimeError("the probe did not report; the page script may not have run")
        if png:
            call("Emulation.setDeviceMetricsOverride", width=width, height=height, deviceScaleFactor=1, mobile=False)
            Path(png).write_bytes(base64.b64decode(call("Page.captureScreenshot", format="png")["data"]))
        return dom
    finally:
        proc.kill()
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)


def probe(copy, tab, profile):
    url = copy.resolve().as_uri() + (f"#{tab}" if tab else "")
    return json.loads(page_session(url, WIDTH, 900, profile, probe=True))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("page", type=Path)
    p.add_argument("--work", required=True, type=Path)
    p.add_argument("--test", type=Path)
    a = p.parse_args()
    if not Path(CHROME).exists():
        raise FileNotFoundError(CHROME)
    source = a.page.read_text(encoding="utf8")
    if source.count("</body>") != 1:
        raise ValueError("expected exactly one </body> in the page")
    a.work.mkdir(parents=True, exist_ok=True)
    test = a.test.read_text(encoding="utf8") if a.test else ""
    tabs = re.findall(r'<button data-t="(\w+)"', source) or [None]

    profile = Path(tempfile.mkdtemp(prefix="explain_chrome_"))
    failed = False
    cold = []
    try:
        for tab in tabs:
            copy = a.work / "_probe_copy.html"
            # The click test runs once, on the page as it first opens.
            script = PROBE.replace("__TEST__", test if tab == tabs[0] else "")
            copy.write_text(source.replace("</body>", f"<script>{script}</script></body>"), encoding="utf8")
            report = probe(copy, tab, profile)
            copy.unlink()

            name = tab or "page"
            png = (a.work / f"{name}.png").resolve()
            png.unlink(missing_ok=True)
            url = a.page.resolve().as_uri() + (f"#{tab}" if tab else "")
            page_session(url, WIDTH, report["height"] + 120, profile, png=png)
            if not png.exists() or png.stat().st_size == 0:
                raise RuntimeError(f"no screenshot written for {name}")

            bad = report["problems"] + [f"click test failed: {c['name']}" for c in report["checks"] if not c["ok"]]
            passed = sum(c["ok"] for c in report["checks"])
            print(f"{png}  height {report['height']}px  clicks passed {passed}/{len(report['checks'])}")
            for line in bad:
                print(f"  PROBLEM {line}")
            failed = failed or bool(bad)
            cold.append(f"=== {name} ===\n{report['text']}\n\nLabels inside figures:\n" + "\n".join(report["labels"]))
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    cold_path = (a.work / "cold_read.txt").resolve()
    cold_path.write_text("\n\n".join(cold), encoding="utf8")
    print(cold_path)
    raise SystemExit(1 if failed else 0)


if __name__ == "__main__":
    main()
