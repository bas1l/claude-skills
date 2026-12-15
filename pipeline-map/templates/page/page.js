(function () {
  'use strict';
  var DATA = JSON.parse(document.getElementById('pipeline-data').textContent);
  var NODES = DATA.nodes, META = DATA.meta, ROOT = DATA.root;
  var PARENT = {};
  Object.keys(NODES).forEach(function (id) {
    (NODES[id].children || []).forEach(function (c) { PARENT[c] = id; });
  });
  var STRUCT = { fork: 1, join: 1, start: 1, final: 1, note: 1 };
  var BADGE_MARK = { approved: 'OK', candidate: '?', in_progress: '..', open_issue: '!' };
  var BADGE_LABEL = { approved: 'Approved', candidate: 'Candidate', in_progress: 'In progress', open_issue: 'Open issue' };
  var KIND_LABEL = { action: 'Action', object: 'Object', datastore: 'Data store', decision: 'Decision' };
  var state = { level: ROOT, leaf: null, focus: null };
  var filt = { badge: false, claude: false };
  var query = '';
  var pendingFocus = null;

  function $(id) { return document.getElementById(id); }
  function el(tag, cls, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text !== undefined && text !== null) e.textContent = text;
    return e;
  }
  function isParent(n) { return !!(n && n.children && n.children.length); }
  function isStruct(n) { return !!STRUCT[n.kind]; }
  function put(node, str) {
    str = (str === undefined || str === null) ? '' : String(str);
    var roots = META.roots || {};
    var re = /\{([A-Za-z0-9_]+)\}/g, last = 0, m;
    while ((m = re.exec(str)) !== null) {
      if (!Object.prototype.hasOwnProperty.call(roots, m[1])) continue;
      if (m.index > last) node.appendChild(document.createTextNode(str.slice(last, m.index)));
      var s = el('span', 'key', roots[m[1]]);
      s.title = '{' + m[1] + '}';
      node.appendChild(s);
      last = m.index + m[0].length;
    }
    if (last < str.length) node.appendChild(document.createTextNode(str.slice(last)));
    return node;
  }
  /* go() sets the URL hash and renders the target directly (a script cannot rely on location.hash updating
     synchronously in every browser); the hashchange handler renders only when the URL differs from what is shown. */
  function go(id) {
    if (!NODES[id]) return;
    try { location.hash = '#' + id; } catch (e) { /* ignore */ }
    render(id);
  }
  /* See-also chips, candidate chips and search hits: a leaf opens its detail; a parent opens the level that
     CONTAINS it and highlights its box (the box stays clickable to drill in). */
  function goFocus(id) {
    var n = NODES[id];
    if (!n) return;
    if (!isParent(n) || id === ROOT) { go(id); return; }
    var lvl = PARENT[id] || ROOT;
    pendingFocus = id;
    try { location.hash = '#' + lvl; } catch (e) { /* ignore */ }
    render(lvl);
  }
  function pathTo(id) {
    var out = [], cur = id;
    while (cur) { out.unshift(cur); cur = PARENT[cur]; }
    return out;
  }
  function pathText(id) {
    return pathTo(id).slice(0, -1).map(function (p) { return NODES[p].title; }).join(' > ');
  }
  function badgeEl(b) {
    var s = el('span', 'badge badge-' + b, BADGE_MARK[b] || '');
    s.title = (META.badges && META.badges[b]) || b;
    return s;
  }
  function checkTag(n) {
    if (!n.check || n.check === 'none') return null;
    var t, tip = (META.checks && META.checks[n.check]) || '';
    if (n.check === 'claude') {
      t = el('span', 'ctagh ctagh-claude'); t.appendChild(el('span', '', 'Claude'));
    } else if (n.check === 'mixed') {
      t = el('span', 'ctagh ctagh-mixed'); t.appendChild(el('span', 'l', 'Script +')); t.appendChild(el('span', 'r', 'Claude'));
    } else {
      t = el('span', 'ctagh ctagh-script'); t.appendChild(el('span', '', 'Script'));
    }
    if (n.checkUnsure) { t.appendChild(el('span', '', '?')); tip += ' (classification uncertain)'; }
    t.title = tip;
    return t;
  }
  function chipLink(target, reason) {
    var n = NODES[target];
    var b = el('button', 'link');
    b.type = 'button';
    b.appendChild(document.createTextNode(n ? n.title : target));
    if (reason) b.appendChild(el('span', 'why', reason));
    b.title = pathText(target) + (n ? ' > ' + n.title : '');
    b.addEventListener('click', function () { goFocus(target); });
    return b;
  }
  function seeAlso(n) {
    var links = (n.links || []).filter(function (l) { return NODES[l.target]; });
    if (!links.length) return null;
    var d = el('div', 'see');
    d.appendChild(el('span', 'lab', 'See also:'));
    links.forEach(function (l) { d.appendChild(chipLink(l.target, l.reason)); });
    return d;
  }
  function checkLine(n) {
    var p = el('p', '');
    p.appendChild(el('strong', '', 'Check: '));
    p.appendChild(document.createTextNode(((META.checks && META.checks[n.check || 'none']) || '') + ' '));
    if (n.checkNote) put(p, n.checkNote + ' ');
    if (n.checkUnsure) p.appendChild(el('em', '', 'Classification uncertain.'));
    return p;
  }

  function buildHeader() {
    $('h-title').textContent = META.title;
    $('h-sub').textContent = META.subtitle;
    $('h-date').textContent = 'Generated ' + META.generated + ' from ' + META.repo;
    var st = $('h-status');
    (META.status || []).forEach(function (s) { st.appendChild(put(el('li'), s)); });
    var cs = $('cands'), tb = $('cand-table');
    var list = (META.candidates && META.candidates.list) || [];
    if (!list.length) { cs.hidden = true; $('cand-details').hidden = true; }
    else cs.appendChild(el('span', 'lab', 'Candidates:'));
    list.forEach(function (c) {
      var b = el('button', 'chip', c.name);
      b.type = 'button'; b.title = c.status;
      b.addEventListener('click', function () { goFocus(c.node); });
      cs.appendChild(b);
      var tr = el('tr'), th = el('th');
      th.appendChild(chipLink(c.node, '')); th.firstChild.textContent = c.name;
      tr.appendChild(th); tr.appendChild(el('td', '', c.what)); tr.appendChild(el('td', '', c.status));
      tb.appendChild(tr);
    });
    var lg = $('legend-x');
    var g2 = el('div'); g2.appendChild(el('h3', '', 'Round badge (status)'));
    var u2 = el('ul');
    Object.keys(META.badges).forEach(function (k) {
      var li = el('li');
      li.appendChild(k !== 'none' ? badgeEl(k) : el('span', 'badge', '-'));
      var t = el('span', 'lt'); t.appendChild(el('strong', '', (BADGE_LABEL[k] || 'No badge') + ': ')); t.appendChild(document.createTextNode(META.badges[k]));
      li.appendChild(t); u2.appendChild(li);
    });
    g2.appendChild(u2);
    var g3 = el('div'); g3.appendChild(el('h3', '', 'Square tag (who checks)'));
    var u3 = el('ul');
    Object.keys(META.checks).forEach(function (k) {
      var li = el('li');
      li.appendChild(checkTag({ check: k }) || el('span', 'ctagh', 'no tag'));
      li.appendChild(el('span', 'lt', META.checks[k]));
      u3.appendChild(li);
    });
    g3.appendChild(u3);
    lg.appendChild(g2); lg.appendChild(g3);
    if (META.sources && META.sources.length) {
      var d = el('details'); d.appendChild(el('summary', '', 'Where the header facts come from'));
      var ul = el('ul'); META.sources.forEach(function (s) { ul.appendChild(el('li', 'mono', s)); });
      d.appendChild(ul); $('foot').appendChild(d);
    }
  }

  /* Compact key shown above every diagram: the round badges and square tags with their meaning, so they are explained
     next to the boxes that carry them (the full legend stays in the header). */
  function buildKey() {
    var k = $('key');
    var g1 = el('div', 'kgroup'); g1.appendChild(el('strong', '', 'Round badge: status'));
    Object.keys(META.badges).forEach(function (b) {
      if (b === 'none') return;
      var it = el('span', 'kitem'); it.appendChild(badgeEl(b));
      it.appendChild(el('span', 'kw', (BADGE_LABEL[b] || b) + ': ')); it.appendChild(document.createTextNode(META.badges[b]));
      g1.appendChild(it);
    });
    var g2 = el('div', 'kgroup'); g2.appendChild(el('strong', '', 'Square tag: who checks'));
    Object.keys(META.checks).forEach(function (c) {
      if (c === 'none') return;
      var it = el('span', 'kitem'); it.appendChild(checkTag({ check: c }));
      it.appendChild(document.createTextNode(META.checks[c]));
      g2.appendChild(it);
    });
    k.appendChild(g1); k.appendChild(g2);
  }

  var THEMES = ['auto', 'light', 'dark'];
  function setTheme(t) {
    var root = document.documentElement;
    if (t === 'auto') root.removeAttribute('data-theme'); else root.setAttribute('data-theme', t);
    $('theme').textContent = 'Theme: ' + t;
    try { localStorage.setItem('pipeline-map-theme', t); } catch (e) { /* storage unavailable */ }
  }
  function initTheme() {
    var t = 'auto';
    /* embedded in a result-report page: the theme comes from the host page (embed.js); nothing is read or stored here */
    if (document.documentElement.hasAttribute('data-embed')) return;
    try { t = localStorage.getItem('pipeline-map-theme') || 'auto'; } catch (e) { t = 'auto'; }
    if (THEMES.indexOf(t) < 0) t = 'auto';
    setTheme(t);
    $('theme').addEventListener('click', function () {
      var cur = document.documentElement.getAttribute('data-theme') || 'auto';
      setTheme(THEMES[(THEMES.indexOf(cur) + 1) % THEMES.length]);
    });
  }

  function parseHash(target) {
    var h = '';
    if (target) { h = target; }
    else { try { h = decodeURIComponent(location.hash.replace(/^#/, '')); } catch (e) { h = ''; } }
    if (!h || !NODES[h]) return { level: ROOT, leaf: null };
    if (isParent(NODES[h])) return { level: h, leaf: null };
    if (isStruct(NODES[h])) return { level: PARENT[h] || ROOT, leaf: null };
    return { level: PARENT[h] || ROOT, leaf: h };
  }

  function renderCrumbs() {
    var ol = $('crumbs'); ol.innerHTML = '';
    var ids = pathTo(state.level);
    if (state.leaf) ids.push(state.leaf);
    ids.forEach(function (id, i) {
      var li = el('li'), t = NODES[id].title || id;
      if (i === ids.length - 1) { var s = el('span', '', t); s.setAttribute('aria-current', 'page'); li.appendChild(s); }
      else { var a = el('a', '', t); a.href = '#' + id; li.appendChild(a); }
      ol.appendChild(li);
    });
  }

  function renderLevelHead(n) {
    var h = $('levelhead'); h.innerHTML = '';
    h.appendChild(el('h2', '', n.title));
    h.appendChild(el('p', 'muted', n.oneLine));
    if (n.levelSummary) h.appendChild(el('p', 'sum', n.levelSummary));
    if (n.badge && n.badge !== 'none') {
      var info = el('div', 'inline-info'), row = el('span', 'brow');
      row.appendChild(badgeEl(n.badge)); row.appendChild(el('span', 'bword', BADGE_LABEL[n.badge]));
      row.appendChild(put(el('span', 'bnote'), n.badgeNote));
      info.appendChild(row); h.appendChild(info);
    }
    if (n.check && n.check !== 'none') {
      var cl = checkLine(n); cl.className = 'small muted';
      var tg = checkTag(n); if (tg) { tg.style.marginRight = '8px'; cl.insertBefore(tg, cl.firstChild); }
      h.appendChild(cl);
    }
    var sa = seeAlso(n); if (sa) h.appendChild(sa);
  }

  function detailSection(parent, title, count, build) {
    var d = el('details');
    d.appendChild(el('summary', '', title + ' (' + count + ')'));
    build(d);
    parent.appendChild(d);
  }
  var MAX_VISIBLE_ISSUES = 3, KEY_NUMBERS = 3;
  function renderDetail() {
    var box = $('detail'); box.innerHTML = '';
    if (!state.leaf) return;
    var n = NODES[state.leaf], d = n.details || {};
    var p = el('article', 'leaf'); p.id = 'leaf-detail';
    var head = el('div', 'head');
    var h = el('h3', '', n.title); h.id = 'leaf-title'; h.tabIndex = -1;
    head.appendChild(h);
    var close = el('button', 'close', 'Close detail'); close.type = 'button';
    close.addEventListener('click', function () { go(state.level); });
    head.appendChild(close);
    p.appendChild(head);
    var meta = el('div', 'meta');
    meta.appendChild(el('span', 'kl', KIND_LABEL[n.kind] || n.kind));
    var tg = checkTag(n); if (tg) meta.appendChild(tg);
    if (n.badge && n.badge !== 'none') {
      var br = el('span', 'brow'); br.appendChild(badgeEl(n.badge)); br.appendChild(el('span', 'bword', BADGE_LABEL[n.badge]));
      meta.appendChild(br);
    }
    p.appendChild(meta);
    /* visible summary: at most 9 lines (purpose, key numbers, issues, check line, notice) */
    var vis = el('div', 'summary9'); vis.id = 'leaf-summary';
    vis.appendChild(put(el('p', 'lead'), d.purpose || ''));
    var nums = (d.numbers || []).slice(0, KEY_NUMBERS);
    if (nums.length) {
      var np = el('p', 'keynums small');
      np.appendChild(el('strong', '', 'Key numbers: '));
      np.appendChild(put(el('span'), nums.map(function (x) { return x.label + ' ' + x.value; }).join('; ')));
      vis.appendChild(np);
    }
    var iss = d.issues || [];
    if (iss.length) {
      var ul = el('ul', 'issues');
      iss.slice(0, MAX_VISIBLE_ISSUES).forEach(function (s) { ul.appendChild(put(el('li'), 'Issue: ' + s)); });
      vis.appendChild(ul);
    }
    vis.appendChild(checkLine(n));
    if (d.verified === false) {
      var nt = el('div', 'notice'); nt.appendChild(el('strong', '', 'Not fully verified: '));
      put(nt, d.missing || 'reason not recorded'); vis.appendChild(nt);
    }
    p.appendChild(vis);
    if (iss.length > MAX_VISIBLE_ISSUES) detailSection(p, 'More issues', iss.length - MAX_VISIBLE_ISSUES, function (dd) {
      var u = el('ul'); iss.slice(MAX_VISIBLE_ISSUES).forEach(function (s) { u.appendChild(put(el('li'), s)); }); dd.appendChild(u);
    });
    function io(label, list) {
      detailSection(p, label, list.length, function (dd) {
        var u = el('ul');
        list.forEach(function (x) { var li = el('li'); li.appendChild(el('strong', '', x.name)); li.appendChild(document.createTextNode(' - ')); put(li, x.location); u.appendChild(li); });
        dd.appendChild(u);
      });
    }
    if ((d.inputs || []).length) io('Inputs', d.inputs);
    if ((d.outputs || []).length) io('Outputs', d.outputs);
    if ((d.scripts || []).length) detailSection(p, 'Scripts', d.scripts.length, function (dd) {
      var u = el('ul');
      d.scripts.forEach(function (s) { var li = el('li'); li.appendChild(el('code', '', s.path)); if (s.note) li.appendChild(document.createTextNode(' - ' + s.note)); u.appendChild(li); });
      dd.appendChild(u);
    });
    if ((d.config || []).length) detailSection(p, 'Config', d.config.length, function (dd) {
      var u = el('ul');
      d.config.forEach(function (c) { var li = el('li'); li.appendChild(el('code', '', c.file)); li.appendChild(document.createTextNode(': ')); li.appendChild(el('code', '', (c.keys || []).join(', '))); u.appendChild(li); });
      dd.appendChild(u);
    });
    if ((d.numbers || []).length) detailSection(p, 'Numbers', d.numbers.length, function (dd) {
      var dl = el('dl');
      d.numbers.forEach(function (x) {
        dl.appendChild(el('dt', '', x.label));
        var dd2 = put(el('dd'), x.value);
        dd2.appendChild(el('span', 'small muted', x.derived ? '  (derived: ' + x.derived + ')' : '  (' + x.src + ')'));
        dl.appendChild(dd2);
      });
      dd.appendChild(dl);
    });
    if ((d.sources || []).length) detailSection(p, 'Sources', d.sources.length, function (dd) {
      var u = el('ul'); d.sources.forEach(function (s) { u.appendChild(el('li', 'mono', s)); }); dd.appendChild(u);
    });
    var sa = seeAlso(n); if (sa) p.appendChild(sa);
    box.appendChild(p);
  }

  function nodeElems(levelId) {
    var sec = document.querySelector('.level[data-level="' + levelId + '"]');
    return sec ? Array.prototype.slice.call(sec.querySelectorAll('[data-id]')) : [];
  }

  function render(target) {
    var s = parseHash(target);
    state.level = s.level; state.leaf = s.leaf;
    state.focus = (!s.leaf && pendingFocus && PARENT[pendingFocus] === s.level) ? pendingFocus : null;
    pendingFocus = null;
    var n = NODES[state.level];
    Array.prototype.forEach.call(document.querySelectorAll('.level'), function (sec) {
      sec.hidden = sec.getAttribute('data-level') !== state.level;
    });
    renderCrumbs();
    renderLevelHead(n);
    nodeElems(state.level).forEach(function (e) {
      var id = e.getAttribute('data-id');
      e.classList.toggle('sel', state.leaf === id);
      e.classList.toggle('focus', state.focus === id);
    });
    renderDetail();
    applyView();
    if (window.__pmOnRender) window.__pmOnRender(state);  /* hook for embed.js */
    if (state.leaf) {
      var t = $('leaf-title');
      if (t) { t.focus({ preventScroll: true }); $('leaf-detail').scrollIntoView({ block: 'nearest' }); }
    } else if (state.focus) {
      var fb = nodeElems(state.level).filter(function (e) { return e.getAttribute('data-id') === state.focus; });
      if (fb.length && fb[fb.length - 1].scrollIntoView) { fb[fb.length - 1].scrollIntoView({ block: 'center' }); }
    }
  }

  function terms() { return query.toLowerCase().split(/\s+/).filter(Boolean); }
  function matches(n, ts) {
    var hay = ((n.title || '') + ' ' + (n.oneLine || '')).toLowerCase();
    return ts.every(function (t) { return hay.indexOf(t) >= 0; });
  }
  function applyView() {
    var ts = terms(), shown = 0, total = 0, seen = {};
    nodeElems(state.level).forEach(function (e) {
      var id = e.getAttribute('data-id'), n = NODES[id];
      if (!n || isStruct(n)) return;
      var dim = (filt.badge && (!n.badge || n.badge === 'none')) || (filt.claude && n.check !== 'claude' && n.check !== 'mixed');
      e.classList.toggle('dim', !!dim);
      e.classList.toggle('hit', ts.length > 0 && matches(n, ts));
      if (!seen[id]) { seen[id] = 1; total++; if (!dim) shown++; }
    });
    $('live').textContent = (filt.badge || filt.claude) ? (shown + ' of ' + total + ' boxes on this level stay bright.') : '';
  }
  function renderHits() {
    var box = $('hits'), ts = terms();
    box.innerHTML = '';
    if (!ts.length) { box.hidden = true; return; }
    var found = Object.keys(NODES).filter(function (id) { return id !== ROOT && !isStruct(NODES[id]) && matches(NODES[id], ts); });
    box.hidden = false;
    box.appendChild(el('strong', '', found.length + (found.length === 1 ? ' match' : ' matches') + ' across all levels'));
    var ul = el('ul');
    found.slice(0, 40).forEach(function (id) {
      var li = el('li'), a = el('a', '', NODES[id].title);
      a.href = '#' + id;
      if (isParent(NODES[id])) a.addEventListener('click', function (ev) { ev.preventDefault(); goFocus(id); });
      li.appendChild(a); li.appendChild(el('span', 'path', '  ' + pathText(id)));
      ul.appendChild(li);
    });
    box.appendChild(ul);
    if (found.length > 40) box.appendChild(el('p', 'small muted', (found.length - 40) + ' more; type more letters to narrow the list.'));
  }

  function activate(target) {
    var host = target.closest('[data-id]');
    if (!host) return;
    var id = host.getAttribute('data-id'), n = NODES[id];
    if (!n || isStruct(n)) return;
    go(id);
  }

  function init() {
    initTheme();
    buildHeader();
    buildKey();
    /* The skip link jumps to the map without touching the URL hash (the hash is a node id; routing it would reset the level). */
    var skip = document.querySelector('a.skip');
    if (skip) skip.addEventListener('click', function (ev) {
      ev.preventDefault();
      var v = $('view'); v.setAttribute('tabindex', '-1'); v.focus(); v.scrollIntoView();
    });
    var levels = $('levels');
    levels.addEventListener('click', function (ev) { activate(ev.target); });
    levels.addEventListener('keydown', function (ev) {
      if ((ev.key === 'Enter' || ev.key === ' ') && ev.target.matches && ev.target.matches('g.node')) { ev.preventDefault(); activate(ev.target); }
    });
    $('q').addEventListener('input', function (ev) { query = ev.target.value; renderHits(); applyView(); });
    $('f-badge').addEventListener('change', function (ev) { filt.badge = ev.target.checked; applyView(); });
    $('f-claude').addEventListener('change', function (ev) { filt.claude = ev.target.checked; applyView(); });
    window.addEventListener('hashchange', function () {
      var raw = '';
      try { raw = decodeURIComponent(location.hash.replace(/^#/, '')); } catch (e) { raw = ''; }
      if (raw && !NODES[raw]) return;  /* a hash that is not a node id (an in-page anchor) does not change the level */
      var s = parseHash();
      if (s.level === state.level && s.leaf === state.leaf) return;
      render();
    });
    render();
    window.__pm = { go: go, goFocus: goFocus, state: state, nodes: NODES, render: render };
  }
  init();
})();
