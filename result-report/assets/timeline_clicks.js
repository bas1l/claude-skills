/* Click test for the timeline layout; pass it to render_check.py with --test. Runs after load and calls check(name, condition). */
(function () {
  var TL = DATA.TL;
  var rows = function () { return document.querySelectorAll("#tl-root .tl-row"); };
  check("one row per item (" + TL.items.length + ")", rows().length === TL.items.length);
  var ok = true;
  [].slice.call(rows()).forEach(function (r, k) {
    if (r.classList.contains(k % 2 ? "tl-right" : "tl-left") === false) ok = false;
    ["tl-topic", "tl-statement", "tl-qual", "tl-source", "tl-meta"].forEach(function (c) { if (!r.querySelector("." + c)) ok = false; });
    if (!r.querySelector(".tl-meta .tl-badge") || !r.querySelector(".tl-meta .tl-level")) ok = false;
  });
  check("rows alternate left/right and every flag has all parts", ok);
  var groups = {};
  TL.items.forEach(function (it) { groups[it.date.slice(0, TL.group_len)] = 1; });
  check("one pill per group (" + Object.keys(groups).length + ")", document.querySelectorAll("#tl-root .tl-group").length === Object.keys(groups).length);
  check("one filter button per topic", document.querySelectorAll("#tl-chips button").length === TL.topics.length);
  var b = document.querySelector("#tl-chips button");
  var n0 = TL.items.filter(function (it) { return it.topic === TL.topics[0].id; }).length;
  b.click();
  check("switching a topic off removes exactly its rows", rows().length === TL.items.length - n0 && b.getAttribute("aria-pressed") === "false");
  b.click();
  check("switching it on restores the rows", rows().length === TL.items.length);
  check("every link is http(s)", [].slice.call(document.querySelectorAll("#tl-root a")).every(function (a) { return /^https?:/.test(a.href); }));
})();
