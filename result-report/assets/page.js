// Page behaviour. DATA = {BOXES, EDGES, NESTED, STAGES, STAGE_ORDER, LAB} is embedded by build_page.py.
window.addEventListener('error', function (ev) {
  var b = document.getElementById('page-error');
  b.textContent = 'Script error: ' + ev.message; b.classList.add('on');
});
(function () {
  const { BOXES, EDGES, NESTED, STAGES, STAGE_ORDER, LAB } = DATA;
  const esc = s => String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
  const svg = document.getElementById('diagram');
  const panel = document.getElementById('panel');

  function label(id) {
    const b = BOXES[id];
    if (!b) throw new Error('unknown box ' + id);
    if (b.kind === 'datastore') return [].concat(b.name).join('');
    if (b.kind === 'object') return b.name + ' : ' + b.type;
    return b.name || b.label || id;
  }
  function itemHtml(id, guard) {
    return '<li><a data-go="' + esc(id) + '">' + esc(id) + '</a> ' + esc(label(id)) + (guard ? ' <span class="guard">' + esc(guard) + '</span>' : '') + '</li>';
  }
  function detailHtml(items) {
    let html = '<div class="detail">', bullets = [];
    const flush = () => { if (bullets.length) { html += '<ul>' + bullets.join('') + '</ul>'; bullets = []; } };
    for (const item of items) {
      if (typeof item === 'string') { bullets.push('<li>' + item + '</li>'); continue; }
      flush();
      if (item.eq) html += '<div class="eq">' + item.eq.map(l => '<div>' + l + '</div>').join('') + '</div>';
      else if (item.ex) html += '<div class="ex">' + item.ex + '</div>';
      else if (item.lead) html += '<div class="lead">' + item.lead + '</div>';
      else if (item.svg) {
        if (!(item.svg in NESTED)) throw new Error('unknown nested diagram ' + item.svg);
        html += '<div class="nested-wrap">' + NESTED[item.svg] + '</div>';
      } else throw new Error('unknown detail item ' + JSON.stringify(item));
    }
    flush();
    return html + '</div>';
  }
  function clearSel() {
    if (!svg) return;
    svg.classList.remove('dim');
    svg.querySelectorAll('.sel, .nb, .hl').forEach(e => e.classList.remove('sel', 'nb', 'hl', 'out'));
    panel.classList.remove('open'); delete panel.dataset.id;
  }
  function select(id) {
    const b = BOXES[id];
    if (!b) throw new Error('unknown box ' + id);
    svg.classList.add('dim');
    svg.querySelectorAll('.sel, .nb, .hl').forEach(e => e.classList.remove('sel', 'nb', 'hl', 'out'));
    svg.querySelector('.node[data-id="' + id + '"]').classList.add('sel');
    const ins = [], outs = [];
    EDGES.forEach((e, k) => {
      if (e.s !== id && e.d !== id) return;
      const path = svg.querySelector('.edge[data-k="' + k + '"]');
      path.classList.add('hl'); if (e.s === id) path.classList.add('out');
      const lab = svg.querySelector('.elabel[data-k="' + k + '"]'); if (lab) lab.classList.add('hl');
      svg.querySelector('.node[data-id="' + (e.s === id ? e.d : e.s) + '"]').classList.add('nb');
      if (e.style === 'note') return;
      if (e.d === id) ins.push(itemHtml(e.s, e.label)); else outs.push(itemHtml(e.d, e.label));
    });
    let html = '<button id="close" title="' + esc(LAB.close) + '">×</button>';
    html += '<h2><span class="pid">' + esc(id) + '</span>' + esc(label(id)) + '</h2>';
    html += '<div class="kind">' + esc(LAB['kind_' + b.kind]) + '</div>';
    if (b.desc) html += '<div class="desc">' + esc(b.desc) + '</div>';
    if (b.detail) html += detailHtml(b.detail);
    if (b.stage) html += '<button class="go" data-stage="' + esc(b.stage) + '">' + esc(LAB.explore_stage) + '</button>';
    html += '<h3>' + esc(LAB.inputs) + '</h3>' + (ins.length ? '<ul>' + ins.join('') + '</ul>' : '<div>' + esc(LAB.none) + '</div>');
    html += '<h3>' + esc(LAB.outputs) + '</h3>' + (outs.length ? '<ul>' + outs.join('') + '</ul>' : '<div>' + esc(LAB.none) + '</div>');
    panel.innerHTML = html; panel.classList.add('open'); panel.dataset.id = id;
    document.getElementById('close').addEventListener('click', clearSel);
    panel.querySelectorAll('a[data-go]').forEach(a => a.addEventListener('click', () => select(a.dataset.go)));
    panel.querySelectorAll('button[data-stage]').forEach(btn => btn.addEventListener('click', () => { showStage(btn.dataset.stage); document.getElementById('explorer').scrollIntoView(); }));
  }
  if (svg) {
    svg.addEventListener('click', ev => { const n = ev.target.closest('.node'); if (n) select(n.dataset.id); else clearSel(); });
    document.addEventListener('keydown', ev => { if (ev.key === 'Escape') clearSel(); });
  }

  // ---- data explorer: input data, data after each stage, final outcome
  const sel = document.getElementById('stagepick');
  const box = document.getElementById('stagebox');
  let sortCol = -1, sortDesc = false, filterText = '';
  function num(v) { return typeof v === 'number' ? (Number.isInteger(v) ? String(v) : String(Math.round(v * 1e4) / 1e4)) : (v === null ? '' : String(v)); }
  function showStage(id) {
    const s = STAGES[id];
    if (!s) throw new Error('unknown stage ' + id);
    sel.value = id; sortCol = -1; sortDesc = false; filterText = '';
    document.querySelectorAll('#stagefigs figure[data-stage]').forEach(f => { f.hidden = f.dataset.stage !== id; });
    const ins = s.inputs.length ? s.inputs.map(i => esc(STAGES[i].title) + ' (' + STAGES[i].n + ' ' + LAB.rows + ')').join('; ') : '—';
    let h = '<details class="more"><summary>' + esc(LAB.details) + '</summary><p>' + esc(s.purpose) + '</p></details><p class="meta">' + (s.final ? '<b>' + esc(LAB.final_outcome) + '</b> · ' : '') +
      '<span class="tag ' + (s.real ? 'real' : 'made') + '">' + esc(s.real ? LAB.real : LAB.made) + '</span> ' + esc(s.origin) +
      '<br>' + esc(LAB.inputs) + ': ' + ins + ' → ' + s.n + ' ' + LAB.rows + (s.ndrop !== null ? ' · ' + esc(LAB.dropped) + ': ' + s.ndrop : '') + (s.drops ? ' (' + esc(s.drops) + ')' : '') + '</p>';
    h += '<div class="tablewrap"><table><thead><tr><th>' + esc(LAB.col_name) + '</th><th>' + esc(LAB.col_type) + '</th><th>' + esc(LAB.col_summary) + '</th></tr></thead><tbody>';
    s.columns.forEach(c => {
      const sm = c.type === 'str' ? c.unique + ' unique' : 'min ' + num(c.min) + ', max ' + num(c.max) + ', mean ' + num(c.mean);
      h += '<tr><td>' + esc(c.name) + '</td><td>' + c.type + '</td><td>' + esc(sm) + (c.missing ? ' · ' + c.missing + ' ' + esc(LAB.missing) : '') + '</td></tr>';
    });
    h += '</tbody></table></div><div class="controls"><label>' + esc(LAB.filter) + ' <input id="rowfilter" type="search"></label><span class="meta">' + s.rows.length + ' ' + esc(LAB.sample_note) + ' ' + s.n + ')</span></div>';
    h += '<div class="tablewrap"><table id="datatable"></table></div>';
    box.innerHTML = h;
    document.getElementById('rowfilter').addEventListener('input', ev => { filterText = ev.target.value.toLowerCase(); drawRows(id); });
    drawRows(id);
  }
  function drawRows(id) {
    const s = STAGES[id];
    let rows = s.rows.map(r => r.slice());
    if (filterText) rows = rows.filter(r => r.some(v => String(v).toLowerCase().includes(filterText)));
    if (sortCol >= 0) rows.sort((a, b) => { const x = a[sortCol], y = b[sortCol]; const c = (typeof x === 'number' && typeof y === 'number') ? x - y : String(x).localeCompare(String(y)); return sortDesc ? -c : c; });
    let h = '<thead><tr>' + s.names.map((n, i) => '<th data-c="' + i + '" class="' + (i === sortCol ? 'sorted' + (sortDesc ? ' desc' : '') : '') + '">' + esc(n) + '</th>').join('') + '</tr></thead><tbody>';
    h += rows.map(r => '<tr>' + r.map(v => '<td>' + esc(num(v)) + '</td>').join('') + '</tr>').join('') + '</tbody>';
    const t = document.getElementById('datatable'); t.innerHTML = h;
    t.querySelectorAll('th').forEach(th => th.addEventListener('click', () => { const c = +th.dataset.c; sortDesc = (c === sortCol) ? !sortDesc : false; sortCol = c; drawRows(id); }));
  }
  if (sel) {
    STAGE_ORDER.forEach(id => { const o = document.createElement('option'); o.value = id; o.textContent = STAGES[id].title + (STAGES[id].final ? ' (' + LAB.final_outcome + ')' : ''); sel.appendChild(o); });
    sel.addEventListener('change', () => showStage(sel.value));
    showStage(STAGE_ORDER[0]);
  }
  window.__rr = { select: svg ? select : null, showStage: showStage, clear: clearSel };
})();

// ---- pipeline map (pipeline-map skill) in an iframe: the map sizes itself, follows the theme and keeps its node in the URL hash
(function () {
  const frame = document.getElementById('pipemap');
  if (!frame) return;
  const mapId = frame.dataset.mapId, rootId = frame.dataset.root, PREFIX = 'map-';
  const send = m => { m.pmEmbedFor = mapId; frame.contentWindow.postMessage(m, '*'); };
  const theme = () => document.documentElement.getAttribute('data-theme') || 'auto';
  const wanted = () => {
    let h = '';
    try { h = decodeURIComponent(location.hash.replace(/^#/, '')); } catch (e) { h = ''; }
    return h.indexOf(PREFIX) === 0 ? h.slice(PREFIX.length) : '';
  };
  // the map may finish loading before this script runs, or after: sync on its ready message, on the frame's load event, and now
  const sync = () => { send({ type: 'theme', value: theme() }); const id = wanted(); if (id) send({ type: 'go', id }); };
  window.addEventListener('message', ev => {
    if (ev.source !== frame.contentWindow) return;
    const m = ev.data || {};
    if (m.pmEmbed !== mapId) return;
    if (m.type === 'size') frame.style.height = Math.max(200, m.h) + 'px';
    else if (m.type === 'ready') sync();
    else if (m.type === 'state') {
      const id = m.leaf || m.level;
      try { history.replaceState(null, '', id === rootId ? location.pathname + location.search : '#' + PREFIX + id); } catch (e) { /* file URL without history access */ }
    }
  });
  frame.addEventListener('load', sync);
  try { if (frame.contentDocument && frame.contentDocument.readyState === 'complete') sync(); } catch (e) { /* cross-origin: rely on the ready message */ }
  window.addEventListener('hashchange', () => { const id = wanted(); if (id) send({ type: 'go', id }); });
  new MutationObserver(() => send({ type: 'theme', value: theme() })).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
})();
