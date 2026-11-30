"""Mint 11 "Grading notes" tab for the Card Hunt page (B4 theme).

One call adds the tab to a page that build.py has already rendered:

    import grading_tab
    html = grading_tab.inject(html)                  # fetches grading_table.json at runtime
    html = grading_tab.inject(html, table=table)     # or embeds the table (dict or JSON text)

The tab is built in the browser: a "Grading notes" link joins the site nav (next to
Cards) and opens the table at #grading. Each card name links to #<id>; following
that link shows the Cards tab, clears any filter hiding the card, scrolls to it and
highlights it. Nothing here reads cards.json, computes subgrades, or changes the
Cards tab's markup, filters or build gates. See grading_tab_README.md.

Display rules (spec mockups/grade-table-1130/CC_SPEC.md): owned cards never show a
price; null shows as an em dash; cert-like numbers are masked; no max bids or
all-in figures are read or shown; coverage, tag_scores and reasons are not shown.
"""
from __future__ import annotations

import json

__all__ = ["inject", "CSS", "JS", "DATA_URLS"]

# Tried in order when no table is embedded. Relative to index.html (the site lives
# under a project path, so a leading "/" would point at the wrong place).
DATA_URLS = ("grading_table.json", "mockups/grade-table-1130/grading_table.json")

CSS = r"""
/* ===== Grading notes tab (grading_tab.py), B4 ===== */
#grading {
  --gt-night: #1B1230; --gt-leaf: #251A3D; --gt-sleeve: #30224E; --gt-line: #4A3A6C;
  --gt-text: #F2EAF8; --gt-text2: #DCD0EA; --gt-muted: #BFB1D6; --gt-lav: #D2C0F5; --gt-violet: #9F84DD;
  --gt-lav-fill: #3B2B5E; --gt-champ: #EFDDB8; --gt-gold: #E2B04A; --gt-gold2: #F3CF72; --gt-gold-deep: #A98228;
  --gt-ruby: #9E1A36; --gt-ruby-hi: #C7304E; --gt-teal: #4DB8A0; --gt-gain: #8AD6C3;
  margin: 1.2rem 0 0; color: var(--gt-text);
}
#grading[hidden], .gt-hide { display: none !important; }
#grading .gt-head h2 { margin: 0 0 .35rem; font-family: Palatino, "Palatino Linotype", "Iowan Old Style", serif; font-weight: 600; font-size: 1.6rem; color: var(--gt-champ); }
#grading .gt-lede { margin: 0; max-width: 46rem; color: var(--gt-text2); line-height: 1.45; }
#grading .gt-meta { margin: .5rem 0 0; color: var(--gt-muted); font-size: .85rem; }
#grading .gt-msg { margin: .8rem 0 0; padding: .6rem .8rem; border-radius: 12px; border: 1px solid var(--gt-violet); background: var(--gt-lav-fill); color: var(--gt-text); }
#grading .gt-msg[hidden] { display: none; }
#grading .gt-scroller { margin-top: 1rem; overflow-x: auto; border: 1px solid var(--gt-line); border-radius: 14px;
  background: linear-gradient(180deg, #2A1E45, var(--gt-leaf) 28%); box-shadow: 0 14px 34px rgba(12, 7, 26, .45); }
#grading table { width: 100%; min-width: 880px; border-collapse: collapse; font-variant-numeric: tabular-nums; }
#grading th { text-align: left; font-size: .8rem; font-weight: 700; color: var(--gt-champ); padding: .7rem .6rem;
  border-bottom: 1px solid var(--gt-gold-deep); background: color-mix(in srgb, var(--gt-night) 70%, var(--gt-leaf)); }
#grading td { padding: .5rem .6rem; border-bottom: 1px solid color-mix(in srgb, var(--gt-line) 70%, transparent); vertical-align: middle; font-size: .92rem; }
#grading tbody tr:last-child td { border-bottom: 0; }
#grading tbody tr:hover td { background: color-mix(in srgb, var(--gt-lav-fill) 45%, transparent); }
#grading tr.gt-fail td { background: color-mix(in srgb, var(--gt-ruby) 18%, transparent); }
#grading .gt-c { text-align: center; }
#grading .gt-r { text-align: right; }
#grading .gt-n { width: 2.4rem; color: var(--gt-muted); font-size: .85rem; }
#grading .gt-name { display: flex; align-items: center; min-height: 44px; font-weight: 700; color: var(--gt-champ); line-height: 1.25;
  text-decoration: underline; text-decoration-color: var(--gt-violet); text-underline-offset: 3px; }
#grading .gt-name:hover { color: var(--gt-gold2); text-decoration-color: var(--gt-gold); }
#grading .gt-lane { font-size: .75rem; color: var(--gt-muted); font-weight: 600; }
#grading .gt-codes { display: block; margin-top: .1rem; font-size: .76rem; font-weight: 600; color: var(--gt-lav); line-height: 1.4; overflow-wrap: anywhere; }
#grading .gt-codes span { display: inline-block; margin: 0 .35rem .1rem 0; }
#grading .gt-badge { display: inline-block; margin-right: .3rem; padding: .06rem .45rem; border-radius: 999px; font-size: .72rem; font-weight: 700; }
#grading .gt-b-PASS { background: color-mix(in srgb, #4DB8A0 24%, #1B1230); color: var(--gt-gain); }
#grading .gt-b-WATCH { background: color-mix(in srgb, #E2B04A 18%, #1B1230); color: var(--gt-champ); }
#grading .gt-b-OWNED { background: var(--gt-lav-fill); color: var(--gt-lav); border: 1px solid var(--gt-violet); }
#grading .gt-b-FAIL { background: var(--gt-ruby); color: var(--gt-champ); border: 1px solid var(--gt-ruby-hi); }
#grading .gt-b-other { background: var(--gt-sleeve); color: var(--gt-text2); }
#grading .gt-price { font-weight: 700; color: var(--gt-text); white-space: nowrap; }
#grading .gt-price small { display: block; font-size: .75rem; font-weight: 600; color: var(--gt-muted); }
#grading .gt-grade { white-space: nowrap; color: var(--gt-text2); font-weight: 600; }
#grading .gt-v { font-weight: 800; font-size: 1.02rem; }
#grading .gt-10 { color: var(--gt-gain); }
#grading .gt-95 { color: var(--gt-gold2); }
#grading .gt-9 { color: var(--gt-champ); }
#grading .gt-85 { color: var(--gt-lav); }
#grading .gt-low, #grading .gt-na { color: var(--gt-muted); }
#grading .gt-na { font-weight: 600; }
#grading .gt-guess { white-space: nowrap; }
#grading .gt-list { display: none; margin-top: 1rem; }
#grading .gt-card { border: 1px solid var(--gt-line); border-radius: 14px; background: linear-gradient(180deg, #2A1E45, var(--gt-leaf) 40%);
  padding: .65rem .8rem .75rem; margin: 0 0 .6rem; box-shadow: 0 8px 20px rgba(12, 7, 26, .35); }
#grading .gt-card.gt-fail { border-color: var(--gt-ruby-hi); background: color-mix(in srgb, var(--gt-ruby) 18%, var(--gt-leaf)); }
#grading .gt-top { display: flex; gap: .5rem; align-items: baseline; }
#grading .gt-top > div { min-width: 0; flex: 1; }
#grading .gt-row2 { display: flex; justify-content: space-between; align-items: baseline; gap: .6rem; margin-top: .3rem; color: var(--gt-text2); }
#grading .gt-grid { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)) minmax(0, 1.5fr); gap: .3rem; margin-top: .55rem; text-align: center; }
#grading .gt-cell { border-radius: 8px; padding: .3rem .1rem .35rem; background: color-mix(in srgb, var(--gt-night) 55%, var(--gt-sleeve)); }
#grading .gt-lab { display: block; font-size: .68rem; font-weight: 700; color: var(--gt-muted); }
#grading .gt-legend { margin-top: 1.2rem; padding: 1rem 1.05rem 1.1rem; border: 1px solid var(--gt-line); border-radius: 14px; background: var(--gt-leaf); }
#grading .gt-legend h3 { margin: 0 0 .45rem; font-family: Palatino, "Palatino Linotype", "Iowan Old Style", serif; font-weight: 600; font-size: 1.15rem; color: var(--gt-gold2); }
#grading .gt-legend p { margin: 0 0 .7rem; color: var(--gt-text2); font-size: .88rem; line-height: 1.45; }
#grading .gt-legend dl { display: grid; grid-template-columns: repeat(auto-fill, minmax(240px, 1fr)); gap: .3rem .9rem; margin: 0; }
#grading .gt-legend dl div { margin: 0; overflow-wrap: anywhere; }
#grading .gt-legend dt { display: inline; font-weight: 700; color: var(--gt-lav); font-size: .82rem; }
#grading .gt-legend dd { display: inline; margin: 0 0 0 .35rem; color: var(--gt-text2); font-size: .82rem; }
/* site nav: the tab sits beside Cards; B4 pill with a 48px target (beats the nav CSS pages.yml adds) */
nav.site-nav a { min-height: 48px; padding: .3rem 1.1rem; }
nav.site-nav a[aria-current="page"] { background: #3B2B5E; color: #F2EAF8; border-color: #9F84DD; }
.gt-target { outline: 3px solid #F3CF72; outline-offset: 4px; transition: outline-color 1.2s ease; }
@media (max-width: 640px) {
  #grading .gt-scroller { display: none; }
  #grading .gt-list { display: block; }
  #grading .gt-legend dl { grid-template-columns: minmax(0, 1fr); }
  #grading .gt-name { min-height: 48px; }
}
@media (prefers-reduced-motion: reduce) { .gt-target { transition: none; } }
"""

JS = r"""
(function () {
  "use strict";
  var DATA_URLS = __DATA_URLS__;
  var list = document.getElementById("list");
  if (!list || document.getElementById("grading")) return;
  var nav = document.querySelector(".site-nav");
  if (!nav) {                              // packed builds get their nav from pages.yml; make one if it is missing
    nav = document.createElement("nav");
    nav.className = "site-nav"; nav.setAttribute("aria-label", "Site");
    nav.innerHTML = '<a href="./" aria-current="page">Cards</a>';
    var host = document.querySelector(".site-header");
    if (host) host.insertBefore(nav, host.firstChild); else list.parentNode.insertBefore(nav, list);
  }

  // ---- helpers ----
  var esc = function (s) { return String(s == null ? "" : s).replace(/[&<>"']/g, function (c) { return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]; }); };
  // never show cert-like numbers that may sit in free text
  var clean = function (s) { return String(s == null ? "" : s).replace(/\b(cert(?:ificate)?\.?\s*(?:#|no\.?|number)?\s*:?\s*)[A-Z0-9-]{5,}/gi, "$1[hidden]").replace(/\b\d{8,}\b/g, "[hidden]"); };
  var t = function (s) { return esc(clean(s)); };
  var blank = function (v) { return v == null || String(v).trim() === ""; };
  var dash = function (v) { return blank(v) ? "—" : t(v); };
  function band(v) {                       // subgrade colour band
    if (blank(v)) return "gt-na";
    var n = parseFloat(String(v).replace(/[^0-9.]/g, ""));
    if (isNaN(n)) return "gt-na";
    return n >= 10 ? "gt-10" : n >= 9.5 ? "gt-95" : n >= 9 ? "gt-9" : n >= 8.5 ? "gt-85" : "gt-low";
  }
  function guessBand(v) {                  // "TAG 10", "TAG 10*" (other grade possible), "CGC 9"
    if (blank(v)) return "gt-na";
    if (/\*\s*$/.test(String(v))) return "gt-95";
    var m = String(v).match(/(\d+(?:\.\d+)?)\s*$/);
    return m ? band(m[1]) : "gt-na";
  }
  var KIND = { bid: "bid", BN: "buy-now", bn: "buy-now", ask: "ask" };

  // ---- view: nav link + section ----
  var cardsLink = nav.querySelector('a[href="./"]') || nav.querySelector("a");
  var tab = document.createElement("a");
  tab.href = "#grading"; tab.textContent = "Grading notes"; tab.setAttribute("data-grading-tab", "");
  if (cardsLink && cardsLink.nextSibling) nav.insertBefore(tab, cardsLink.nextSibling); else nav.appendChild(tab);

  var sec = document.createElement("section");
  sec.id = "grading"; sec.hidden = true; sec.setAttribute("aria-labelledby", "gt-h");
  sec.innerHTML = '<div class="gt-head"><h2 id="gt-h" tabindex="-1">Grading notes</h2>'
    + '<p class="gt-lede">Centering, corners, edges and surface on a 1–10 half-point scale, converted from our TAG-scale scores. '
    + 'A dash means that category was not scored, never a guess. Owned cards show no price. Tap a card name to open it on the Cards tab.</p>'
    + '<p class="gt-meta" id="gt-meta">Loading grading notes…</p><p class="gt-msg" id="gt-msg" role="status" hidden></p></div>'
    + '<div class="gt-scroller"><table><thead><tr><th class="gt-c gt-n" scope="col">#</th><th scope="col">Card</th><th class="gt-r" scope="col">Price</th>'
    + '<th scope="col">Grade now</th><th class="gt-c" scope="col">CNTR</th><th class="gt-c" scope="col">CRNR</th><th class="gt-c" scope="col">EDGE</th>'
    + '<th class="gt-c" scope="col">SURF</th><th class="gt-c" scope="col">Guess</th></tr></thead><tbody id="gt-body"></tbody></table></div>'
    + '<div class="gt-list" id="gt-list"></div>'
    + '<section class="gt-legend" aria-labelledby="gt-lh"><h3 id="gt-lh">Notes legend</h3>'
    + '<p>Short codes sit under each name. A suffix of .U is uncertain, .M is minor, .H is heavy. Surface is never given a number from photos.</p>'
    + '<dl id="gt-legend"></dl></section>';
  list.parentNode.insertBefore(sec, list);

  var cardsParts = function () {
    return [document.querySelector(".filters"), list, document.querySelector(".needs-photos"), document.getElementById("empty")].filter(Boolean);
  };
  function showView(name) {
    var g = name === "grading";
    if (g) {
      cardsParts().forEach(function (el) { if (!el.classList.contains("gt-hide")) { el.classList.add("gt-hide"); el.setAttribute("data-gt-hid", ""); } });
      load();
    } else {
      document.querySelectorAll("[data-gt-hid]").forEach(function (el) { el.classList.remove("gt-hide"); el.removeAttribute("data-gt-hid"); });
    }
    sec.hidden = !g;
    if (cardsLink) { if (g) cardsLink.removeAttribute("aria-current"); else cardsLink.setAttribute("aria-current", "page"); }
    if (g) tab.setAttribute("aria-current", "page"); else tab.removeAttribute("aria-current");
  }

  // ---- open a card on the Cards tab ----
  function pressAll(attr) {
    var all = document.querySelector("[" + attr + '="ALL"]');
    if (all && all.getAttribute("aria-pressed") !== "true") all.click();
  }
  function openCard(card) {
    showView("cards");
    if (card.hidden) {
      var q = document.getElementById("q");
      if (q && q.value) { q.value = ""; q.dispatchEvent(new Event("input", { bubbles: true })); }
      ["data-filter-venue", "data-filter-era", "data-filter-lane"].forEach(pressAll);
      var st = card.getAttribute("data-status") === "ENDED" ? "ENDED" : "ALL";
      var sb = document.querySelector('[data-filter-status="' + st + '"]');
      if (sb && sb.getAttribute("aria-pressed") !== "true") sb.click();
    }
    var bar = document.querySelector(".filters");
    var pad = bar && getComputedStyle(bar).position === "sticky" ? bar.getBoundingClientRect().height : 0;
    card.style.scrollMarginTop = Math.round(pad + 12) + "px";
    requestAnimationFrame(function () {
      // jump instantly: the page sets html { scroll-behavior: smooth }, which is too slow over a long list
      var root = document.documentElement, prev = root.style.scrollBehavior;
      root.style.scrollBehavior = "auto";
      card.scrollIntoView({ block: "start" });
      root.style.scrollBehavior = prev;
      card.classList.add("gt-target");
      if (!card.hasAttribute("tabindex")) card.setAttribute("tabindex", "-1");
      try { card.focus({ preventScroll: true }); } catch (e) { /* old browsers */ }
      setTimeout(function () { card.classList.remove("gt-target"); }, 2600);
    });
  }

  // ---- routing by hash ----
  var rows = null;
  function route() {
    var h = decodeURIComponent(location.hash.slice(1));
    var msg = document.getElementById("gt-msg");
    if (msg) msg.hidden = true;
    if (h === "grading") { showView("grading"); return; }
    var el = h ? document.getElementById(h) : null;
    if (el && el.matches && el.matches("article.card")) { openCard(el); return; }
    if (h && rows && rows.some(function (r) { return r.id === h; })) {
      showView("grading");
      msg.textContent = "That card is not on the Cards tab in this build, so there is nothing to open yet.";
      msg.hidden = false;
      return;
    }
    if (!sec.hidden) showView("cards");
  }
  addEventListener("hashchange", route);
  sec.addEventListener("click", function (ev) {
    var a = ev.target.closest && ev.target.closest("a[data-card]");
    if (!a) return;
    ev.preventDefault();
    if (location.hash === a.getAttribute("href")) route(); else location.hash = a.getAttribute("href");
  });
  if (cardsLink) cardsLink.addEventListener("click", function (ev) {
    if (sec.hidden) return;
    ev.preventDefault();
    history.pushState(null, "", location.pathname + location.search);
    showView("cards");
    scrollTo(0, 0);
  });
  addEventListener("popstate", route);

  // ---- data ----
  var loading = null;
  function fetchFirst(i) {
    if (i >= DATA_URLS.length) return Promise.reject(new Error("no data file"));
    return fetch(DATA_URLS[i], { cache: "no-store" }).then(function (r) {
      if (!r.ok) throw new Error("HTTP " + r.status);
      return r.json();
    }).catch(function () { return fetchFirst(i + 1); });
  }
  function load() {
    if (loading) return loading;
    var inline = document.getElementById("grading-data");
    loading = (inline ? Promise.resolve(JSON.parse(inline.textContent)) : fetchFirst(0)).then(render, function () {
      document.getElementById("gt-meta").textContent = "Grading notes are not available in this build yet.";
    });
    return loading;
  }
  function render(D) {
    var cards = Array.isArray(D && D.cards) ? D.cards.filter(function (c) { return c && typeof c === "object"; }) : [];
    rows = cards;
    var cov = (D && D.coverage_summary) || {};
    var meta = [];
    if (!blank(D.generated_at)) meta.push("Built " + t(D.generated_at) + ".");
    meta.push(cards.length + " cards.");
    if (cov.all_three_non_surface != null) meta.push(esc(cov.all_three_non_surface) + " have centering, corners and edges; surface is scored on " + esc(cov.surf || 0) + ".");
    document.getElementById("gt-meta").innerHTML = meta.join(" ");
    var tb = "", ml = "";
    cards.forEach(function (c, i) {
      var n = i + 1, st = String(c.status || "").toUpperCase();
      var bcls = /^(PASS|WATCH|OWNED|FAIL)$/.test(st) ? "gt-b-" + st : "gt-b-other";
      var badge = st ? '<span class="gt-badge ' + bcls + '">' + esc(st) + "</span>" : "";
      var label = t(c.name || c.title || c.id);
      var href = "#" + encodeURIComponent(String(c.id || ""));
      var link = '<a class="gt-name" data-card href="' + esc(href) + '" title="' + t(c.title || c.name) + '">' + label + "</a>";
      var codes = (Array.isArray(c.notes) ? c.notes : []).filter(function (x) { return !blank(x); }).map(function (x) { return "<span>" + t(x) + "</span>"; }).join("");
      var lane = '<span class="gt-lane">' + (blank(c.lane) ? "" : "L" + t(c.lane) + " ") + badge + "</span>";
      // owned cards never show a price, whatever the data says
      var price = st === "OWNED" || blank(c.price) ? "—"
        : t(c.price) + (KIND[c.price_kind] ? "<small>" + KIND[c.price_kind] + "</small>" : "");
      var sub = function (v) { return '<span class="gt-v ' + band(v) + '">' + dash(v) + "</span>"; };
      var guess = '<span class="gt-v gt-guess ' + guessBand(c.guess) + '">' + dash(c.guess) + "</span>";
      var fail = st === "FAIL" ? " gt-fail" : "";
      tb += '<tr class="' + fail.trim() + '"><td class="gt-c gt-n">' + n + "</td><td>" + lane + link + (codes ? '<span class="gt-codes">' + codes + "</span>" : "")
        + '</td><td class="gt-r gt-price">' + price + '</td><td class="gt-grade">' + dash(c.current_grade) + "</td>"
        + '<td class="gt-c">' + sub(c.cntr) + '</td><td class="gt-c">' + sub(c.crnr) + '</td><td class="gt-c">' + sub(c.edge) + '</td><td class="gt-c">' + sub(c.surf)
        + '</td><td class="gt-c">' + guess + "</td></tr>";
      ml += '<article class="gt-card' + fail + '"><div class="gt-top"><span class="gt-n">' + n + "</span><div>" + lane + link
        + (codes ? '<span class="gt-codes">' + codes + "</span>" : "") + "</div></div>"
        + '<div class="gt-row2"><span class="gt-price">' + price + '</span><span class="gt-grade">' + dash(c.current_grade) + "</span></div>"
        + '<div class="gt-grid"><div class="gt-cell"><span class="gt-lab">CNTR</span>' + sub(c.cntr) + '</div><div class="gt-cell"><span class="gt-lab">CRNR</span>' + sub(c.crnr)
        + '</div><div class="gt-cell"><span class="gt-lab">EDGE</span>' + sub(c.edge) + '</div><div class="gt-cell"><span class="gt-lab">SURF</span>' + sub(c.surf)
        + '</div><div class="gt-cell"><span class="gt-lab">Guess</span>' + guess + "</div></div></article>";
    });
    document.getElementById("gt-body").innerHTML = tb || '<tr><td colspan="9">No cards in this build.</td></tr>';
    document.getElementById("gt-list").innerHTML = ml;
    document.getElementById("gt-legend").innerHTML = (Array.isArray(D.legend) ? D.legend : []).filter(function (x) { return x && !blank(x.code); })
      .map(function (x) { return "<div><dt>" + t(x.code) + "</dt><dd>" + t(x.meaning) + "</dd></div>"; }).join("");
    route();
  }

  route();
})();
"""


def _script_json(table) -> str:
    """JSON text safe to place inside <script type="application/json">."""
    text = table if isinstance(table, str) else json.dumps(table, ensure_ascii=False, separators=(",", ":"))
    json.loads(text)  # fail the build early on bad JSON
    return text.replace("</", "<\\/").replace("<!--", "<\\!--")


def inject(page_html: str, table=None) -> str:
    """Add the Grading notes tab to a rendered Card Hunt page.

    page_html: the full page build.py renders (must contain </style>, </body>,
               a .site-nav and <main id="list">).
    table:     optional grading table (dict, or JSON text). When given it is
               embedded in the page, so no fetch is needed (use this for the
               offline index.html). When None, the page fetches
               grading_table.json next to index.html, then the mockups copy.
    Returns the page HTML with the tab's CSS and script added. Idempotent.
    """
    if 'id="grading-tab-js"' in page_html:
        return page_html
    if "</style>" not in page_html or "</body>" not in page_html:
        raise ValueError("grading_tab.inject: page needs </style> and </body>")
    js = JS.replace("__DATA_URLS__", json.dumps(list(DATA_URLS)))
    data = ""
    if table is not None:
        data = f'<script type="application/json" id="grading-data">{_script_json(table)}</script>\n'
    out = page_html.replace("</style>", CSS + "</style>", 1)
    head, sep, tail = out.rpartition("</body>")
    return f'{head}{data}<script id="grading-tab-js">{js}</script>\n{sep}{tail}'
