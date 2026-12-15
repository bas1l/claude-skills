/* Embedded mode (inside an iframe of a result-report page). Talks to the host only through postMessage, so it works for
   file:// pages. Messages out: ready, size (content height in px), state (level, leaf). Messages in: go (node id), theme. */
(function () {
  'use strict';
  var cfg = JSON.parse(document.getElementById('pipeline-embed').textContent);
  var ID = cfg.id;
  function post(m) { m.pmEmbed = ID; parent.postMessage(m, '*'); }
  function size() { post({ type: 'size', h: Math.ceil(document.documentElement.getBoundingClientRect().height) }); }
  var legend = document.querySelector('header.top details');
  if (legend) legend.removeAttribute('open');
  window.__pmOnRender = function (st) { post({ type: 'state', level: st.level, leaf: st.leaf }); size(); };
  if (window.ResizeObserver) new ResizeObserver(size).observe(document.body);
  window.addEventListener('message', function (ev) {
    if (ev.source !== parent) return;
    var m = ev.data || {};
    if (m.pmEmbedFor !== ID) return;
    if (m.type === 'go') window.__pm.go(m.id);
    else if (m.type === 'theme') {
      var r = document.documentElement;
      if (m.value === 'light' || m.value === 'dark') r.setAttribute('data-theme', m.value); else r.removeAttribute('data-theme');
      size();
    }
  });
  post({ type: 'ready' });
  size();
})();
