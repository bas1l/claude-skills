(function () {
  "use strict";
  try {
    var TL = DATA.TL;
    var GLYPH = { good: "✓", mixed: "~", bad: "✗", theory: "?", none: "–" };
    var topicIndex = {}, topicLabel = {}, verdict = {}, level = {};
    TL.topics.forEach(function (t, k) { topicIndex[t.id] = k; topicLabel[t.id] = t.label; });
    TL.verdicts.forEach(function (v) { verdict[v.id] = v; });
    TL.check_levels.forEach(function (c) { level[c.id] = c.label; });
    var active = {};
    TL.topics.forEach(function (t) { active[t.id] = true; });

    function el(tag, cls, txt) {
      var n = document.createElement(tag);
      if (cls) n.className = cls;
      if (txt !== undefined) n.textContent = txt;
      return n;
    }
    function link(l) {
      if (l.url && /^https?:\/\//.test(l.url)) {
        var a = el("a", "", l.label);
        a.href = l.url;
        a.rel = "noopener noreferrer";
        return a;
      }
      return el("span", "", l.label);
    }
    function legendGlyphs() {
      document.querySelectorAll(".tl-legend .tl-badge").forEach(function (b) {
        var tone = (b.className.match(/tl-v-(\w+)/) || [])[1];
        var g = b.querySelector(".tl-glyph");
        if (g && tone) g.textContent = GLYPH[tone] + " ";
      });
    }
    function render() {
      var root = document.getElementById("tl-root");
      root.replaceChildren();
      var group = null, side = 0;
      TL.items.filter(function (it) { return active[it.topic]; }).forEach(function (it) {
        var g = it.date.slice(0, TL.group_len);
        if (g !== group) {
          group = g;
          var pill = el("div", "tl-group");
          pill.appendChild(el("span", "", g));
          root.appendChild(pill);
        }
        var row = el("div", "tl-row tl-t" + topicIndex[it.topic] + (side++ % 2 ? " tl-right" : " tl-left"));
        row.dataset.topic = it.topic;
        row.appendChild(el("div", "tl-mid"));
        var flag = el("article", "tl-flag");
        var top = el("div", "tl-topic");
        top.appendChild(el("span", "", topicLabel[it.topic]));
        top.appendChild(el("span", "tl-date", " · " + it.date));
        flag.appendChild(top);
        flag.appendChild(el("div", "tl-statement", it.statement));
        flag.appendChild(el("p", "tl-qual", it.qualification));
        flag.appendChild(el("p", "tl-source", it.source));
        var meta = el("div", "tl-meta");
        var v = verdict[it.verdict];
        var badge = el("span", "tl-badge tl-v-" + v.tone);
        badge.appendChild(el("span", "tl-glyph", GLYPH[v.tone] + " "));
        badge.appendChild(document.createTextNode(v.label));
        meta.appendChild(badge);
        meta.appendChild(el("span", "tl-level", level[it.check]));
        meta.appendChild(link(it.link));
        flag.appendChild(meta);
        row.appendChild(flag);
        root.appendChild(row);
      });
    }
    var chips = document.getElementById("tl-chips");
    TL.topics.forEach(function (t, k) {
      var n = TL.items.filter(function (it) { return it.topic === t.id; }).length;
      var b = el("button", "tl-chip tl-t" + k, t.label + " (" + n + ")");
      b.type = "button";
      b.setAttribute("aria-pressed", "true");
      b.addEventListener("click", function () {
        active[t.id] = !active[t.id];
        b.setAttribute("aria-pressed", String(active[t.id]));
        render();
      });
      chips.appendChild(b);
    });
    legendGlyphs();
    render();
  } catch (e) {
    var box = document.getElementById("page-error");
    if (box) { box.textContent = "timeline script error: " + e.message; box.classList.add("on"); }
    throw e;
  }
})();
