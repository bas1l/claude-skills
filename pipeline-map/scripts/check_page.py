"""Static and live checks of a built pipeline-map page.

    python check_page.py <page.html> <pipeline.json> [--out check.json] [--text-out dump.txt]
                         [--render <scratch folder> [--shots all|root|none]]

Static (always): HTML tags balanced, ids unique, no external URL, no emoji, no absolute machine path, embedded data
equals pipeline.json (node, badge and check counts too), the page equals a fresh rebuild (not stale), every node is
reachable (parents have a level, children have a box, leaves have details), every link and candidate target resolves,
colour-token contrast (light and dark).
--render (hidden headless Brave via result-report's render_check.page_session, throwaway profile, muted, theme forced
by emulated colour scheme): at 1280 and 390 px wide, light and dark, every level is opened and probed in the live DOM
(box, edge, label, badge, tag counts; text outside its box or the SVG; overlapping text; sideways page scroll; cards and
hand-over list on narrow screens), every box is clicked (parent opens its level, leaf opens its detail), every leaf
detail is opened (at most 9 visible lines, all <details> closed), every See-also and candidate chip is clicked, search
and both dimming toggles are exercised, script errors are collected. Screenshots go to <scratch>/shots for the
cold-read agent only; nothing is ever shown on screen. Exit 1 on any problem; check.json holds all results.
"""
import argparse
import html.parser
import json
import re
import sys
import tempfile
import shutil
from pathlib import Path

from pm_common import ABS_RE, STRUCTURAL_KINDS, add_result_report_path, is_parent

add_result_report_path()

VOID = {"meta", "link", "br", "hr", "img", "input", "area", "base", "col", "embed", "source", "track", "wbr"}
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿⭐⭕⌚⌛⏩-⏳✅❌✨]")


class Parser(html.parser.HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.stack, self.ids, self.errors, self.dups = [], [], [], []

    def handle_starttag(self, tag, attrs):
        d = dict(attrs)
        if "id" in d:
            (self.dups if d["id"] in self.ids else self.ids).append(d["id"])
        if tag not in VOID:
            self.stack.append(tag)

    def handle_startendtag(self, tag, attrs):
        d = dict(attrs)
        if "id" in d:
            (self.dups if d["id"] in self.ids else self.ids).append(d["id"])

    def handle_endtag(self, tag):
        if tag in VOID:
            return
        if not self.stack or self.stack[-1] != tag:
            self.errors.append(f"unbalanced </{tag}> (open: {self.stack[-3:]})")
            if tag in self.stack:
                while self.stack and self.stack[-1] != tag:
                    self.stack.pop()
                self.stack.pop()
        else:
            self.stack.pop()


def lum(h):
    h = h.lstrip("#")
    if len(h) == 3:
        h = "".join(c * 2 for c in h)
    r, g, b = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4  # noqa: E731
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def contrast(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


TEXT_PAIRS = [("text", "bg"), ("text", "surface"), ("text", "surface2"), ("muted", "surface"), ("muted", "bg"), ("accent", "surface"),
              ("ok-fg", "ok-bg"), ("cand-fg", "cand-bg"), ("prog-fg", "prog-bg"), ("issue-fg", "issue-bg"), ("tag-fg", "tag"),
              ("text", "c-action-bg"), ("text", "c-store-bg"), ("text", "c-dec-bg"), ("text", "c-note-bg"), ("text", "band"),
              ("tag", "surface"), ("hit", "surface")]
NONTEXT_PAIRS = [("line", "surface"), ("line", "bg"), ("c-action", "c-action-bg"), ("c-store", "c-store-bg"), ("c-dec", "c-dec-bg"),
                 ("accent", "bg"), ("c-out", "surface")]


def contrast_problems(page):
    out = []
    css = "\n".join(re.findall(r"<style>(.*?)</style>", page, re.S))
    blocks = {"light": re.search(r"^:root\{(.*?)\}", css, re.S | re.M), "dark": re.search(r':root\[data-theme="dark"\]\{(.*?)\}', css, re.S)}
    for theme, m in blocks.items():
        if not m:
            out.append(f"contrast: no {theme} token block found")
            continue
        tok = dict(re.findall(r"--([a-z0-9-]+):\s*(#[0-9a-fA-F]{3,6})", m.group(1)))
        for pairs, thr in ((TEXT_PAIRS, 4.5), (NONTEXT_PAIRS, 3.0)):
            for a, b in pairs:
                if a not in tok or b not in tok:
                    out.append(f"contrast {theme}: token missing for {a}/{b}")
                    continue
                c = contrast(tok[a], tok[b])
                if c < thr:
                    out.append(f"contrast {theme}: {a} on {b} is {c:.2f}:1 (needs {thr})")
    return out


def static_checks(page, data, page_path, json_path):
    errs = []
    p = Parser()
    p.feed(page)
    errs += [f"html: {e}" for e in p.errors]
    if p.stack:
        errs.append(f"html: unclosed tags {p.stack}")
    errs += [f"html: duplicate id {d!r}" for d in p.dups]
    for m in re.finditer(r"(?:https?:)?//[A-Za-z0-9.-]+\.[a-z]{2,}", page):
        errs.append(f"external URL in page: {m.group(0)}")
    if re.search(r'(?:src|href)="(?:https?:)?//', page):
        errs.append("external src/href in page")
    if EMOJI.search(page):
        errs.append("emoji in page")
    text_only = re.sub(r"<script type=\"application/json\".*?</script>", "", page, flags=re.S)
    for m in ABS_RE.finditer(re.sub(r"<[^>]+>", " ", text_only)):
        errs.append(f"absolute machine path in page text: {m.group(0)!r}")
    # embedded data
    m = re.search(r'<script type="application/json" id="pipeline-data">(.*?)</script>', page, re.S)
    if not m:
        errs.append("embedded data script not found")
        return errs, {}
    emb = json.loads(m.group(1))
    if emb != data:
        errs.append("embedded data differs from pipeline.json")
    nodes = data["nodes"]
    # structure per level
    levels = []
    stack = [data["root"]]
    seen = set()
    while stack:
        nid = stack.pop()
        seen.add(nid)
        if is_parent(nodes[nid]):
            levels.append(nid)
            stack += nodes[nid]["children"]
    for nid in nodes:
        if nid not in seen:
            errs.append(f"node {nid} not reachable from the root")
    for pid in levels:
        sec = re.search(r'<section class="level" data-level="' + re.escape(pid) + r'" hidden>(.*?)</section>(?=\s*(?:<section class="level"|\s*</div>))', page, re.S)
        if not sec:
            errs.append(f"level {pid}: no section in the page")
            continue
        s = sec.group(1)
        ids = re.findall(r'<g class="node [^"]*" data-id="([a-z0-9_]+)"', s)
        if sorted(ids) != sorted(nodes[pid]["children"]):
            errs.append(f"level {pid}: SVG boxes {sorted(ids)} differ from children {sorted(nodes[pid]['children'])}")
        want_edges = len(nodes[pid]["edges"]) + sum(1 for k in nodes[pid]["children"] if nodes[k]["kind"] == "note")
        got = len(re.findall(r'<path class="edge ', s))
        if got != want_edges:
            errs.append(f"level {pid}: {got} edge paths in the SVG, expected {want_edges}")
        for k in nodes[pid]["children"]:
            n = nodes[k]
            if n["kind"] not in STRUCTURAL_KINDS:
                if not is_parent(n) and not isinstance(n.get("details"), dict):
                    errs.append(f"leaf {k}: no details in the data")
                if f'<button type="button" class="card k-{n["kind"]}" data-id="{k}">' not in s:
                    errs.append(f"level {pid}: no narrow-screen card for {k}")
    # links
    for nid, n in nodes.items():
        for l in n.get("links", []):
            if l["target"] not in nodes:
                errs.append(f"link {nid} -> {l['target']} does not resolve")
    for c in (data["meta"].get("candidates") or {}).get("list", []) or []:
        if c["node"] not in nodes:
            errs.append(f"candidate {c['name']} -> {c['node']} does not resolve")
    errs += contrast_problems(page)
    # stale page
    import build_page
    fresh, _ = build_page.build(data)
    if fresh != page:
        errs.append(f"the page differs from a fresh rebuild of {json_path.name} (stale page: run build_page.py)")
    return errs, {"levels": levels}


def expected_for(nodes, pid):
    p = nodes[pid]
    kids = p["children"]
    content = [k for k in kids if nodes[k]["kind"] not in STRUCTURAL_KINDS]
    labelled = sum(1 for e in p["edges"] if (e.get("guard") or e.get("label")))
    return {
        "children": kids, "content": content,
        "edges": len(p["edges"]) + sum(1 for k in kids if nodes[k]["kind"] == "note"),
        "labels": labelled, "badges": sum(1 for k in content if nodes[k]["badge"] != "none"),
        "checks": sum(1 for k in content if nodes[k]["check"] != "none"),
        "cards": len(kids), "hand": len(p["edges"]),
    }


PROBE_LEVEL = r"""
(function(id, exp, narrow){
  var P=[];
  window.__pm.go(id);
  var secs=[].slice.call(document.querySelectorAll('.level')).filter(function(s){return !s.hidden;});
  if(secs.length!==1)P.push('open levels: '+secs.length);
  var sec=secs[0]; if(!sec)return JSON.stringify({problems:P});
  if(sec.dataset.level!==id)P.push('wrong level shown: '+sec.dataset.level);
  var root=document.documentElement;
  if(root.scrollWidth>root.clientWidth+1)P.push('page scrolls sideways ('+root.scrollWidth+' > '+root.clientWidth+')');
  var wrap=sec.querySelector('.svgwrap'), cards=sec.querySelector('.cards');
  var m={};
  if(!narrow){
    if(wrap.getBoundingClientRect().width<50)P.push('diagram hidden on a wide screen');
    var svg=sec.querySelector('svg.uml'), sb=svg.getBoundingClientRect();
    var vb=svg.viewBox.baseVal; m.scale=Math.round(100*sb.width/vb.width)/100;
    if(m.scale<0.5)P.push('diagram scaled to '+m.scale+' (text too small)');
    var nodes=svg.querySelectorAll('g.node[data-id]'); m.boxes=nodes.length;
    if(nodes.length!==exp.children.length)P.push('boxes '+nodes.length+' != '+exp.children.length);
    m.edges=svg.querySelectorAll('path.edge').length;
    if(m.edges!==exp.edges)P.push('edges '+m.edges+' != '+exp.edges);
    m.labels=svg.querySelectorAll('g.elabel').length;
    if(m.labels!==exp.labels)P.push('edge labels '+m.labels+' != '+exp.labels);
    m.badges=svg.querySelectorAll('.ov.badge').length; if(m.badges!==exp.badges)P.push('badge circles '+m.badges+' != '+exp.badges);
    m.checks=svg.querySelectorAll('.ov.ctag').length; if(m.checks!==exp.checks)P.push('check tags '+m.checks+' != '+exp.checks);
    /* text inside its own box */
    [].forEach.call(svg.querySelectorAll('g.node'),function(g){
      if(g.classList.contains('final')||g.classList.contains('start'))return;  /* the title sits beside the circle; the clipped-text check covers it */
      var sh=g.querySelector('.shape'); if(!sh)return; var b=sh.getBoundingClientRect();
      [].forEach.call(g.querySelectorAll('text'),function(t){
        if(t.closest('.ov')||t.classList.contains('t-id'))return;
        var r=t.getBoundingClientRect(); if(r.width===0)return;
        if(r.left<b.left-1.5||r.right>b.right+1.5||r.top<b.top-1.5||r.bottom>b.bottom+1.5)P.push('text outside its box in '+g.dataset.id+': '+t.textContent);
      });
    });
    /* text clipped by the SVG or overlapping other text */
    var items=[].slice.call(svg.querySelectorAll('text')).filter(function(t){return !t.classList.contains('t-id');}).map(function(t){return {t:t.textContent,r:t.getBoundingClientRect()};});
    items.forEach(function(a,i){
      if(a.r.width===0)return;
      if(a.r.left<sb.left-1||a.r.right>sb.right+1||a.r.top<sb.top-1||a.r.bottom>sb.bottom+1)P.push('clipped text: '+a.t);
      items.slice(i+1).forEach(function(b){
        if(b.r.width===0)return;
        var w=Math.min(a.r.right,b.r.right)-Math.max(a.r.left,b.r.left), h=Math.min(a.r.bottom,b.r.bottom)-Math.max(a.r.top,b.r.top);
        if(w>1&&h>3)P.push('overlapping text: '+a.t+' | '+b.t);
      });
    });
    if(cards.getBoundingClientRect().width>0)P.push('narrow card list visible on a wide screen');
  } else {
    if(wrap.getBoundingClientRect().width>0)P.push('diagram visible on a narrow screen');
    var cs=cards.querySelectorAll('li'); m.cards=cs.length;
    if(cs.length!==exp.cards)P.push('cards '+cs.length+' != '+exp.cards);
    [].forEach.call(cards.querySelectorAll('.card'),function(c){ if(c.scrollWidth>c.clientWidth+1)P.push('card text overflows: '+c.dataset.id); });
  }
  var hand=sec.querySelectorAll('.hand ol li'); m.hand=hand.length;
  if(hand.length!==exp.hand)P.push('hand-over list '+hand.length+' != '+exp.hand);
  m.crumbs=document.querySelectorAll('#crumbs li').length;
  if(!document.querySelector('#levelhead h2'))P.push('no level heading');
  return JSON.stringify({problems:P, m:m});
})
"""

CLICK_BOXES = r"""
(function(id, narrow){
  var P=[], n=window.__pm.nodes;
  window.__pm.go(id);
  var sec=document.querySelector('.level[data-level="'+id+'"]');
  var els=[].slice.call(sec.querySelectorAll(narrow?'button.card':'g.node[data-id]'));
  var clicked=0;
  els.forEach(function(e){
    var k=e.dataset.id; if(!n[k]||['fork','join','start','final','note'].indexOf(n[k].kind)>=0)return;
    window.__pm.go(id);
    var el2=[].slice.call(document.querySelector('.level[data-level="'+id+'"]').querySelectorAll(narrow?'button.card':'g.node[data-id]')).filter(function(x){return x.dataset.id===k;})[0];
    el2.dispatchEvent(new MouseEvent('click',{bubbles:true}));
    var st=window.__pm.state, isP=!!(n[k].children&&n[k].children.length);
    if(isP&&st.level!==k)P.push('click on parent '+k+' opened level '+st.level);
    if(!isP&&(st.leaf!==k||st.level!==id))P.push('click on leaf '+k+' gave leaf '+st.leaf+' in level '+st.level);
    clicked++;
  });
  window.__pm.go(id);
  return JSON.stringify({problems:P, clicked:clicked});
})
"""

PROBE_LEAF = r"""
(function(id){
  var P=[], n=window.__pm.nodes[id];
  window.__pm.go(id);
  var d=document.getElementById('leaf-detail');
  if(!d){return JSON.stringify({problems:['leaf '+id+': no detail panel']});}
  if(window.__pm.state.leaf!==id)P.push('leaf '+id+': state.leaf is '+window.__pm.state.leaf);
  var s=document.getElementById('leaf-summary');
  var lines=s.querySelectorAll('p, li, .notice').length;
  /* a notice contains no p/li, so count it once; a p inside a notice is not used */
  if(lines>9)P.push('leaf '+id+': '+lines+' visible lines (max 9)');
  var open=d.querySelectorAll('details[open]').length;
  if(open)P.push('leaf '+id+': '+open+' details blocks open by default');
  var closed=d.querySelectorAll('details').length;
  var unv=!!d.querySelector('.notice');
  if(unv!==(n.details.verified===false))P.push('leaf '+id+': notice shown='+unv+' but verified='+n.details.verified);
  if(d.scrollWidth>d.clientWidth+1)P.push('leaf '+id+': detail panel overflows sideways');
  return JSON.stringify({problems:P, lines:lines, details:closed});
})
"""

PROBE_CHIPS = r"""
(function(id){
  var P=[], N=window.__pm.nodes, cnt=0;
  window.__pm.go(id);
  var SEL=(N[id].children&&N[id].children.length)?'#levelhead .see .link':'#detail .see .link';
  var chips=[].slice.call(document.querySelectorAll(SEL));
  var targets=(N[id].links||[]).map(function(l){return l.target;});
  if(chips.length!==targets.length)P.push('node '+id+': '+chips.length+' See-also chips for '+targets.length+' links');
  targets.forEach(function(t,i){
    window.__pm.go(id);
    var c=[].slice.call(document.querySelectorAll(SEL))[i];
    if(!c){P.push('chip '+i+' missing on '+id);return;}
    c.click();
    var st=window.__pm.state, tn=N[t], isP=!!(tn.children&&tn.children.length);
    var par=null; Object.keys(N).forEach(function(k){(N[k].children||[]).forEach(function(c2){if(c2===t)par=k;});});
    if(isP){
      var want=(par===null)?t:par;
      if(st.level!==want){P.push('chip '+id+' -> parent '+t+': opened level '+st.level+', expected '+want);}
      else if(par!==null&&!document.querySelector('.level:not([hidden]) g.node.focus[data-id="'+t+'"], .level:not([hidden]) button.card.focus[data-id="'+t+'"], .level:not([hidden]) [data-id="'+t+'"].focus'))P.push('chip '+id+' -> '+t+': target box not highlighted');
    } else if(!isP&&(st.leaf!==t)){ if(!(N[t].kind&&['fork','join','start','final','note'].indexOf(N[t].kind)>=0))P.push('chip '+id+' -> leaf '+t+': detail not opened'); }
    cnt++;
  });
  return JSON.stringify({problems:P, chips:cnt});
})
"""

PROBE_TOOLS = r"""
(function(){
  var P=[], n=window.__pm.nodes;
  window.__pm.go(Object.keys(n)[0]);
  var q=document.getElementById('q');
  q.value=(function(){var ks=Object.keys(n);for(var i=0;i<ks.length;i++){if(['action','object','datastore','decision'].indexOf(n[ks[i]].kind)>=0&&ks[i]!==Object.keys(n)[0])return n[ks[i]].title.split(' ')[0];}return 'a';})();
  q.dispatchEvent(new Event('input',{bubbles:true}));
  var hits=document.getElementById('hits');
  if(hits.hidden||hits.querySelectorAll('li').length===0)P.push('search found nothing for '+q.value);
  q.value=''; q.dispatchEvent(new Event('input',{bubbles:true}));
  if(!hits.hidden)P.push('search list not cleared');
  var fb=document.getElementById('f-badge'), fc=document.getElementById('f-claude');
  var sec=document.querySelector('.level:not([hidden])');
  fb.checked=true; fb.dispatchEvent(new Event('change',{bubbles:true}));
  var dimmed=sec.querySelectorAll('.dim').length, expect=0;
  [].forEach.call(sec.querySelectorAll('g.node[data-id]'),function(e){var x=n[e.dataset.id]; if(x&&['fork','join','start','final','note'].indexOf(x.kind)<0&&(!x.badge||x.badge==='none'))expect++;});
  [].forEach.call(sec.querySelectorAll('button.card[data-id]'),function(e){var x=n[e.dataset.id]; if(x&&(!x.badge||x.badge==='none'))expect++;});
  if(dimmed!==expect)P.push('badge toggle dimmed '+dimmed+' elements, expected '+expect);
  if(sec.querySelectorAll('g.node').length!==sec.querySelectorAll('g.node[data-id]').length)P.push('badge toggle removed boxes');
  fb.checked=false; fb.dispatchEvent(new Event('change',{bubbles:true}));
  fc.checked=true; fc.dispatchEvent(new Event('change',{bubbles:true}));
  var d2=sec.querySelectorAll('.dim').length, exp2=0;
  [].forEach.call(sec.querySelectorAll('g.node[data-id]'),function(e){var x=n[e.dataset.id]; if(x&&['fork','join','start','final','note'].indexOf(x.kind)<0&&x.check!=='claude'&&x.check!=='mixed')exp2++;});
  [].forEach.call(sec.querySelectorAll('button.card[data-id]'),function(e){var x=n[e.dataset.id]; if(x&&x.check!=='claude'&&x.check!=='mixed')exp2++;});
  if(d2!==exp2)P.push('Claude toggle dimmed '+d2+', expected '+exp2);
  fc.checked=false; fc.dispatchEvent(new Event('change',{bubbles:true}));
  if(sec.querySelectorAll('.dim').length!==0)P.push('dimming not cleared');
  var t=document.getElementById('theme'); if(!t||!t.textContent)P.push('theme button missing');
  var key=document.getElementById('key');
  if(!key||key.querySelectorAll('.badge').length<1||key.querySelectorAll('.ctagh').length<1)P.push('compact key next to the map is missing badges or tags');
  return JSON.stringify({problems:P});
})()
"""

SKIP_PREP = r"""
(function(){
  var n=window.__pm.nodes, root=Object.keys(n)[0];
  var deep=Object.keys(n).filter(function(k){return n[k].children&&n[k].children.length&&k!==root;})[0];
  if(!deep)return '';
  window.__pm.go(deep);
  return deep;
})()
"""

SKIP_CLICK = r"""
(function(){
  var sk=document.querySelector('a.skip'); if(!sk)return '!';
  var h=location.hash; sk.click(); return h;
})()
"""

SKIP_AFTER = r"""
(function(deep, h0){
  var P=[]; if(h0==='!')return JSON.stringify({problems:['skip link missing']});
  if(window.__pm.state.level!==deep)P.push('skip link changed the level from '+deep+' to '+window.__pm.state.level);
  if(location.hash!==h0)P.push('skip link changed the URL hash from '+h0+' to '+location.hash);
  return JSON.stringify({problems:P});
})
"""

VIEW_RECT = "JSON.stringify((function(){var a=document.querySelector('.crumbs').getBoundingClientRect(),b=document.getElementById('view').getBoundingClientRect();var y=a.top+window.scrollY;return {x:0,y:Math.max(0,y-8),w:document.documentElement.clientWidth,h:b.bottom+window.scrollY-y+16};})())"


def run_render(page_path, data, scratch, shots_mode, levels):
    import tempfile as tf
    import base64
    import time
    import render_check as RC
    nodes = data["nodes"]
    leaves = [k for k, n in nodes.items() if n["kind"] not in STRUCTURAL_KINDS and not is_parent(n)]
    chips_nodes = [k for k, n in nodes.items() if n.get("links")]
    shots = scratch / "shots"
    shots.mkdir(parents=True, exist_ok=True)
    for old in shots.glob("*.png"):
        old.unlink()
    problems, results = [], {}
    url = page_path.resolve().as_uri()
    unverified = [k for k in leaves if nodes[k]["details"].get("verified") is False]

    def driver_for(width, theme):
        def driver(call):
            tag = f"[{width}px {theme}]"
            narrow = width < 700

            def ev(js):
                r = call("Runtime.evaluate", expression=js, returnByValue=True)
                if "exceptionDetails" in r:
                    raise RuntimeError(f"{tag} script exception: {json.dumps(r['exceptionDetails'])[:300]}")
                return r["result"].get("value")

            call("Emulation.setEmulatedMedia", features=[{"name": "prefers-color-scheme", "value": theme}])
            call("Page.addScriptToEvaluateOnNewDocument", source="window.__errs=[];window.addEventListener('error',function(e){__errs.push(String(e.message))});window.addEventListener('unhandledrejection',function(e){__errs.push('rejection '+e.reason)});")
            call("Page.navigate", url=url)
            end = time.time() + 20
            while time.time() < end:
                time.sleep(0.4)
                if ev("document.readyState") == "complete" and ev("!!window.__pm"):
                    break
            if not ev("!!window.__pm"):
                raise RuntimeError(f"{tag} the page script did not start (window.__pm missing); errors: {ev('JSON.stringify(window.__errs||[])')}")
            ev(f"document.documentElement.setAttribute('data-theme','{theme}')")
            got = {"levels": {}, "leaves": 0, "chips": 0, "clicks": 0}

            def add(res, what):
                r = json.loads(res)
                for pr in r.get("problems", []):
                    problems.append(f"{tag} {what}: {pr}")
                return r

            probe, clickb = f"({PROBE_LEVEL.strip()})", f"({CLICK_BOXES.strip()})"
            for pid in levels:
                exp = expected_for(nodes, pid)
                r = add(ev(f"{probe}({json.dumps(pid)},{json.dumps(exp)},{str(narrow).lower()})"), f"level {pid}")
                got["levels"][pid] = r.get("m", {})
                got["clicks"] += add(ev(f"{clickb}({json.dumps(pid)},{str(narrow).lower()})"), f"clicks in {pid}").get("clicked", 0)
                want_shot = shots_mode == "all" and width == 1280 and theme == "light" or (shots_mode in ("all", "root") and pid == data["root"])
                if want_shot and shots_mode != "none":
                    ev(f"window.__pm.go({json.dumps(pid)});0")
                    time.sleep(0.15)
                    rect = json.loads(ev(VIEW_RECT))
                    img = call("Page.captureScreenshot", format="png", captureBeyondViewport=True,
                               clip=dict(x=rect["x"], y=rect["y"], width=rect["w"], height=rect["h"], scale=1))["data"]
                    (shots / f"shot_{width}_{theme}_{pid}.png").write_bytes(base64.b64decode(img))
            if width == 1280 and theme == "light":
                for k in leaves:
                    r = add(ev(f"({PROBE_LEAF.strip()})({json.dumps(k)})"), f"leaf {k}")
                    got["leaves"] += 1
                for k in chips_nodes:
                    got["chips"] += add(ev(f"({PROBE_CHIPS.strip()})({json.dumps(k)})"), f"chips of {k}").get("chips", 0)
            elif leaves:
                for k in (unverified[:1] or leaves[:1]):
                    add(ev(f"({PROBE_LEAF.strip()})({json.dumps(k)})"), f"leaf {k}")
                    if shots_mode in ("all", "root"):
                        time.sleep(0.15)
                        rect = json.loads(ev(VIEW_RECT))
                        img = call("Page.captureScreenshot", format="png", captureBeyondViewport=True,
                                   clip=dict(x=rect["x"], y=rect["y"], width=rect["w"], height=rect["h"], scale=1))["data"]
                        (shots / f"shot_{width}_{theme}_leaf_{k}.png").write_bytes(base64.b64decode(img))
            if width == 1280 and theme == "light":
                add(ev(PROBE_TOOLS), "tools")
                deep = ev(SKIP_PREP)
                if deep:
                    time.sleep(0.5)  # the hash settles after go(); then the click and its hashchange are observed
                    h0 = ev(SKIP_CLICK)
                    time.sleep(0.5)
                    add(ev(f"({SKIP_AFTER.strip()})({json.dumps(deep)},{json.dumps(h0)})"), "skip link")
            errs = json.loads(ev("JSON.stringify(window.__errs||[])"))
            for e in errs:
                problems.append(f"{tag} script error: {e}")
            return got
        return driver

    for width in (1280, 390):
        for theme in ("light", "dark"):
            profile = Path(tf.mkdtemp(prefix="pipeline_map_brave_"))
            try:
                results[f"{width}_{theme}"] = RC.page_session(url, width, 900, profile, driver=driver_for(width, theme))
            finally:
                shutil.rmtree(profile, ignore_errors=True)
    return problems, results


def dump_text(data, path):
    nodes, meta = data["nodes"], data["meta"]
    out = [meta["title"], meta["subtitle"], f"Generated {meta['generated']} from {meta['repo']}", "", "STATUS"] + [f"- {s}" for s in meta["status"]]
    out += ["", "BADGES (round): " + "; ".join(f"{k}: {v}" for k, v in meta["badges"].items()),
            "CHECK TAGS (square): " + "; ".join(f"{k}: {v}" for k, v in meta["checks"].items()), ""]

    def walk(pid, depth):
        n = nodes[pid]
        out.append("  " * depth + f"LEVEL {n['title']} ({pid}): {n.get('levelSummary', '')}")
        for k in n["children"]:
            c = nodes[k]
            if c["kind"] in STRUCTURAL_KINDS:
                out.append("  " * depth + f"  [{c['kind']}] {c.get('title', '')} {c.get('oneLine', '')}".rstrip())
                continue
            tags = []
            if c["badge"] != "none":
                tags.append(f"badge {c['badge']}: {c['badgeNote']}")
            if c["check"] != "none":
                tags.append(f"check {c['check']}{' (unsure)' if c['checkUnsure'] else ''}")
            out.append("  " * depth + f"  [{c['kind']}] {c['title']}: {c['oneLine']}" + (" | " + " | ".join(tags) if tags else ""))
        for e in n["edges"]:
            g = f"[{e['guard']}] " if e.get("guard") else ""
            out.append("  " * depth + f"  arrow {e['from']} -> {e['to']}: {g}{e.get('label', '')}{' (feedback)' if e.get('feedback') else ''}")
        for k in n["children"]:
            c = nodes[k]
            if is_parent(c):
                walk(k, depth + 1)
            elif c["kind"] not in STRUCTURAL_KINDS:
                d = c["details"]
                out.append("  " * (depth + 1) + f"LEAF {c['title']}: {d['purpose']}")
                for i in d["issues"]:
                    out.append("  " * (depth + 2) + f"issue: {i}")
                if d["verified"] is False:
                    out.append("  " * (depth + 2) + f"not fully verified: {d['missing']}")
    walk(data["root"], 0)
    path.write_text("\n".join(out) + "\n", encoding="utf-8")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("page", type=Path)
    ap.add_argument("json", type=Path, help="pipeline.json the page was built from")
    ap.add_argument("--out", type=Path, help="check.json to write (default: beside pipeline.json)")
    ap.add_argument("--text-out", type=Path, help="write a plain-text dump of the map (for the cold-read agent)")
    ap.add_argument("--render", type=Path, metavar="SCRATCH", help="also run the live-DOM check in hidden Brave; screenshots to SCRATCH/shots")
    ap.add_argument("--shots", choices=("all", "root", "none"), default="all")
    ap.add_argument("--templates", type=Path, help="compare the page against a rebuild from this template folder (self-test of the render probes only)")
    a = ap.parse_args()
    if a.templates:
        import build_page
        build_page.TEMPLATES = a.templates
    page = a.page.read_text(encoding="utf-8")
    data = json.loads(a.json.read_text(encoding="utf-8"))
    errs, info = static_checks(page, data, a.page, a.json)
    print(f"static checks: {len(errs)} problems")
    result = {"static_problems": errs, "render_problems": None, "nodes": len(data["nodes"]), "levels": len(info.get("levels", []))}
    if a.text_out:
        dump_text(data, a.text_out)
        print("text dump:", a.text_out.resolve())
    rp = []
    if a.render and not errs:
        a.render.mkdir(parents=True, exist_ok=True)
        rp, res = run_render(a.page, data, a.render, a.shots, info["levels"])
        result["render_problems"] = rp
        result["render"] = res
        print(f"render checks: {len(rp)} problems; screenshots in {(a.render / 'shots').resolve()}")
    elif a.render:
        print("render checks skipped: fix the static problems first")
        rp = ["render skipped"]
    for e in errs + rp:
        print("PROBLEM", e)
    out = a.out or a.json.with_name("check.json")
    out.write_text(json.dumps(result, indent=1, ensure_ascii=False), encoding="utf-8")
    bad = len(errs) + len(rp)
    print(f"RESULT {'PASS' if not bad else 'FAIL'} ({bad} problems)")
    return 0 if not bad else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        print(f"ERROR: {type(e).__name__}: {e}", file=sys.stderr)
        sys.exit(2)
