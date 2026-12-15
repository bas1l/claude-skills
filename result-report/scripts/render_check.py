"""Render check of a page in a HIDDEN headless Brave window with a throwaway profile, driven over the DevTools protocol.

    python render_check.py page.html --work <folder> [--test clicks.js] [--screenshots <folder>] [--width 1000]

Never opens a visible window or tab. Brave only (Chrome and Vivaldi are off limits; Brave's one-shot
--screenshot/--dump-dom hang, so the DevTools protocol is used). No fallback browser: a missing Brave or a missing
websocket-client package raises.

Checks, measured in the live DOM: script errors, clipped or overlapping SVG labels, sideways page scroll, and for pages
built by build_page.py every diagram box clicked (panel opens, nothing overflows the panel) and every stage opened in
the data explorer (table drawn). An embedded pipeline map (iframe.pipemap) is driven through its own window.__pm: every
level opened (labels clipped or overlapping inside it are problems) and every leaf detail opened. --test runs extra JS (calls check("what", condition)).
Visual-first checks in the live DOM: every figure image loaded (naturalWidth > 0) and is displayed at least 280 px wide.
With --screenshots one PNG per figure (figure + caption, one per unit, the hidden stage figures unhidden) is written; the cold-read
subagent may read them (hidden-Brave check exception). Nothing is ever opened visibly.
Exit 1 on any problem.
"""
import argparse
import base64
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

BRAVE = os.environ.get("RESULT_REPORT_BRAVE", r"C:\Program Files\BraveSoftware\Brave-Browser\Application\brave.exe")

PROBE = r"""
window.__checks=[];
function check(name,ok){window.__checks.push({name:name,ok:!!ok});}
function labelProblems(doc,pre){
  var problems=[];
  doc=doc||document;pre=pre||"";
  doc.querySelectorAll("svg").forEach(function(svg){
    var box=svg.getBoundingClientRect();
    if(box.width===0||svg.closest("#panel")||svg.closest(".legend"))return;
    var items=[].slice.call(svg.querySelectorAll("text")).map(function(t){return {t:t.textContent,r:t.getBoundingClientRect()};});
    items.forEach(function(a,i){
      if(a.r.width===0)return;
      if(a.r.left<box.left-1||a.r.right>box.right+1||a.r.top<box.top-1||a.r.bottom>box.bottom+1)problems.push(pre+"clipped label: "+a.t);
      items.slice(i+1).forEach(function(b){
        if(b.r.width===0)return;
        var w=Math.min(a.r.right,b.r.right)-Math.max(a.r.left,b.r.left);
        var h=Math.min(a.r.bottom,b.r.bottom)-Math.max(a.r.top,b.r.top);
        if(w>1&&h>3)problems.push(pre+"overlapping labels: "+a.t+" | "+b.t);
      });
    });
  });
  return problems;
}
function figureProblems(){
  var out=[];
  document.querySelectorAll("figure.vis").forEach(function(f){
    var img=f.querySelector("img");
    if(!img)return;  // a pipeline-map frame is checked by mapProblems
    if(!(img.complete&&img.naturalWidth>0))out.push("figure image not loaded: "+f.dataset.unit+" "+f.dataset.uid);
    if(f.hidden)return;
    if(img.getBoundingClientRect().width<280)out.push("figure shown too small: "+f.dataset.unit+" "+f.dataset.uid);
  });
  return out;
}
function mapProblems(){
  var out=[];
  var struct={fork:1,join:1,start:1,final:1,note:1};
  document.querySelectorAll("iframe.pipemap").forEach(function(f){
    var w=f.contentWindow,d=f.contentDocument;
    if(!w||!d||!w.__pm){out.push("pipeline map frame: its script did not start");return;}
    if(f.getBoundingClientRect().width<280)out.push("pipeline map shown too small");
    var pm=w.__pm,np=0,nl=0;
    Object.keys(pm.nodes).forEach(function(id){
      var n=pm.nodes[id];
      if(struct[n.kind])return;
      var par=n.children&&n.children.length;
      pm.go(id);
      if(par){
        np++;
        var sec=d.querySelector(".level:not([hidden])");
        if(!sec||sec.dataset.level!==id)out.push("map level "+id+" did not open");
        else out=out.concat(labelProblems(d,"map level "+id+": "));
      }else{
        nl++;
        if(!d.getElementById("leaf-detail")||pm.state.leaf!==id)out.push("map leaf "+id+" did not open its detail");
      }
    });
    pm.go(f.dataset.root);
    if(d.documentElement.scrollWidth>d.documentElement.clientWidth)out.push("pipeline map scrolls sideways");
    window.__checks.push({name:"opened "+np+" map levels and "+nl+" map leaves inside the report",ok:np>0&&nl>0});
  });
  return out;
}
function builtinClicks(){
  var out=[];
  var panel=document.getElementById("panel");
  if(window.__rr&&window.__rr.select){
    var ids=[].slice.call(document.querySelectorAll("#diagram .node")).map(function(n){return n.dataset.id;});
    ids.forEach(function(id){
      window.__rr.select(id);
      if(!panel.classList.contains("open"))out.push("panel did not open for box "+id);
      if(panel.scrollWidth>panel.clientWidth+1)out.push("panel overflows sideways for box "+id);
      var pr=panel.getBoundingClientRect();
      [].slice.call(panel.querySelectorAll("*")).forEach(function(e){var r=e.getBoundingClientRect();if(r.width>0&&r.right>pr.right+1)out.push("element past panel edge in box "+id+": "+e.tagName);});
    });
    window.__rr.clear();
    window.__checks.push({name:"clicked "+ids.length+" diagram boxes",ok:ids.length>0||!document.getElementById("diagram")});
  }
  if(window.__rr&&window.__rr.showStage){
    var opts=[].slice.call(document.querySelectorAll("#stagepick option")).map(function(o){return o.value;});
    opts.forEach(function(id){
      window.__rr.showStage(id);
      var rows=document.querySelectorAll("#datatable tbody tr").length;
      if(rows===0)out.push("stage "+id+" shows no rows");
    });
    window.__checks.push({name:"opened "+opts.length+" stages in the explorer",ok:opts.length>0});
  }
  return out;
}
window.addEventListener("load",function(){
  var problems=[];
  problems=problems.concat(labelProblems());
  problems=problems.concat(figureProblems());
  problems=problems.concat(mapProblems());
  problems=problems.concat(builtinClicks());
  __TEST__
  var root=document.documentElement;
  if(root.scrollWidth>root.clientWidth)problems.push("page scrolls sideways");
  var err=document.getElementById("page-error");
  if(err&&err.classList.contains("on"))problems.push(err.textContent);
  var out=document.createElement("pre");
  out.id="__probe";out.style.display="none";
  out.textContent=JSON.stringify({problems:problems,checks:window.__checks,height:root.scrollHeight});
  document.body.appendChild(out);
});
"""


RECTS_JS = "JSON.stringify([].slice.call(document.querySelectorAll('figure.vis')).map(function(f){var r=f.getBoundingClientRect();return {k:f.dataset.unit+'_'+f.dataset.uid,x:r.left+window.scrollX,y:r.top+window.scrollY,w:r.width,h:r.height};}))"


def need_websocket():
    try:
        import websocket
    except ImportError as e:
        raise ImportError("websocket-client is required for the render check: python -m pip install websocket-client") from e
    return websocket


def page_session(url, width, height, profile, probe=False, shots_dir=None, timeout=60, driver=None):
    websocket = need_websocket()
    if "brave" not in Path(BRAVE).name.lower() or not Path(BRAVE).is_file():
        raise FileNotFoundError(f"Brave not found at {BRAVE} (set RESULT_REPORT_BRAVE to brave.exe; no other browser is allowed)")
    port_file = Path(profile) / "DevToolsActivePort"
    port_file.unlink(missing_ok=True)
    proc = subprocess.Popen(
        [BRAVE, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run", "--mute-audio", f"--user-data-dir={profile}",
         "--remote-debugging-port=0", f"--window-size={width},{height}", "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    try:
        end = time.time() + timeout
        while not port_file.exists():
            if time.time() > end:
                raise RuntimeError("Brave did not open its DevTools port")
            time.sleep(0.2)
        time.sleep(0.3)
        port = port_file.read_text().split()[0]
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
        end = time.time() + 20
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
        if driver is not None:  # caller-supplied function(call) run on the loaded page; its return value is returned
            return driver(call)
        if shots_dir:
            shots_dir = Path(shots_dir)
            shots_dir.mkdir(parents=True, exist_ok=True)
            for old in shots_dir.glob("fig_*.png"):
                old.unlink()
            call("Runtime.evaluate", expression="document.querySelectorAll('figure.vis[hidden]').forEach(function(f){f.hidden=false;})")
            time.sleep(0.5)
            rects = json.loads(call("Runtime.evaluate", returnByValue=True, expression=RECTS_JS)["result"]["value"])
            if not rects:
                raise RuntimeError("no figure.vis element on the page: nothing to screenshot")
            for k, r in enumerate(rects):
                data = call("Page.captureScreenshot", format="png", captureBeyondViewport=True,
                            clip=dict(x=max(0, r["x"] - 8), y=max(0, r["y"] - 8), width=r["w"] + 16, height=r["h"] + 16, scale=1))["data"]
                name = re.sub(r"[^A-Za-z0-9_.-]", "_", f"fig_{k:02d}_{r['k']}") + ".png"
                (shots_dir / name).write_bytes(base64.b64decode(data))
        return dom
    finally:
        proc.kill()
        subprocess.run(["taskkill", "/F", "/T", "/PID", str(proc.pid)], capture_output=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("page", type=Path)
    ap.add_argument("--work", required=True, type=Path, help="scratch folder for the probe copy")
    ap.add_argument("--test", type=Path, help="extra JS run after load; call check(name, condition)")
    ap.add_argument("--screenshots", type=Path, help="write one fig_*.png per figure here (read by the cold-read subagent; never opened visibly)")
    ap.add_argument("--width", type=int, default=1000)
    a = ap.parse_args()
    need_websocket()
    source = a.page.read_text(encoding="utf8")
    if source.count("</body>") != 1:
        raise ValueError("expected exactly one </body> in the page")
    a.work.mkdir(parents=True, exist_ok=True)
    test = a.test.read_text(encoding="utf8") if a.test else ""
    profile = Path(tempfile.mkdtemp(prefix="result_report_brave_"))
    copy = a.work / "_probe_copy.html"
    try:
        copy.write_text(source.replace("</body>", f"<script>{PROBE.replace('__TEST__', test)}</script></body>"), encoding="utf8")
        rep = json.loads(page_session(copy.resolve().as_uri(), a.width, 900, profile, probe=True))
        if a.screenshots:
            page_session(a.page.resolve().as_uri(), a.width, 900, profile, shots_dir=a.screenshots)
            shots = sorted(a.screenshots.glob("fig_*.png"))
            if not shots or any(x.stat().st_size == 0 for x in shots):
                raise RuntimeError("no screenshot written")
            print(f"{len(shots)} figure screenshots (for the cold read) in {a.screenshots.resolve()}")
    finally:
        copy.unlink(missing_ok=True)
        shutil.rmtree(profile, ignore_errors=True)
    bad = rep["problems"] + [f"check failed: {c['name']}" for c in rep["checks"] if not c["ok"]]
    print(f"height {rep['height']}px, checks passed {sum(c['ok'] for c in rep['checks'])}/{len(rep['checks'])}")
    for c in rep["checks"]:
        print("  check", "ok  " if c["ok"] else "FAIL", c["name"])
    for line in bad:
        print("  PROBLEM", line)
    print("RESULT:", f"FAIL ({len(bad)})" if bad else "PASS")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    try:
        main()
    except Exception as e:
        print(f"ERROR: {e}", file=sys.stderr)
        sys.exit(2)
