"""Mint 11 Option B4 theme ("Midnight binder" in gold, champagne and teal).

A dark override layer for the Card Hunt page. build.py appends CSS after its own
stylesheet, so this changes only colours and a few layout details by class name;
no markup, data, filter logic or build gate depends on it.

Palette roles (approved mockup mockups/dark-1130/option-b4.html):
- deep plum base; warm gold and champagne lead (headings, scores, primary buttons,
  the worth-a-bid photo sleeves);
- lavender for tabs, secondary chips and soft glows;
- teal for good signals (worth a bid, gains);
- ruby (#9E1A36 family) only for fail, exception and loss.
No pure white or black. Text meets WCAG AA on its background.
"""

THEME_COLOR = "#1B1230"

CSS = r"""
/* ===== Mint 11 B4 theme (theme_b4.py) ===== */
:root {
  color-scheme: dark;
  --b4-night: #1B1230;
  --b4-leaf: #251A3D;
  --b4-sleeve: #30224E;
  --b4-line: #4A3A6C;
  --b4-text: #F2EAF8;
  --b4-text-2: #DCD0EA;
  --b4-muted: #BFB1D6;
  --b4-lav: #D2C0F5;
  --b4-violet: #9F84DD;
  --b4-lav-fill: #3B2B5E;
  --b4-champ: #EFDDB8;
  --b4-gold: #E2B04A;
  --b4-gold-2: #F3CF72;
  --b4-gold-deep: #A98228;
  --b4-ruby: #9E1A36;
  --b4-ruby-hi: #C7304E;
  --b4-ruby-text: color-mix(in srgb, #C7304E 54%, #EAD7B4);
  --b4-teal: #4DB8A0;
  --b4-gain: #8AD6C3;
  /* the page's own tokens, re-pointed to the dark base */
  --cream: var(--b4-night);
  --cream-2: var(--b4-sleeve);
  --panel: var(--b4-leaf);
  --champagne: var(--b4-line);
  --line: var(--b4-line);
  --ink: var(--b4-text);
  --ink-soft: var(--b4-text-2);
  --muted: var(--b4-muted);
  --lavender: var(--b4-violet);
  --lavender-soft: var(--b4-lav-fill);
  --gold: var(--b4-gold);
  --gold-2: var(--b4-gold-2);
  --gold-deep: var(--b4-gold-deep);
  --pass-bg: color-mix(in srgb, #4DB8A0 24%, #1B1230);
  --pass-ink: var(--b4-gain);
  --watch-bg: color-mix(in srgb, #E2B04A 18%, #1B1230);
  --watch-ink: var(--b4-champ);
  --alert-bg: var(--b4-lav-fill);
  --alert-ink: var(--b4-lav);
  --shadow: 0 12px 30px rgba(12, 7, 26, 0.45);
}
body {
  background:
    radial-gradient(1100px 520px at 0% -10%, rgba(159, 132, 221, 0.16), transparent 60%),
    radial-gradient(900px 420px at 110% 0%, rgba(226, 176, 74, 0.10), transparent 55%),
    var(--b4-night);
  color: var(--b4-text);
}
a { color: var(--b4-text); text-decoration-color: var(--b4-violet); }
:focus-visible { outline-color: var(--b4-gold-2); }

/* header */
.site-header { border-bottom-color: var(--b4-gold); }
.site-header h1 { color: var(--b4-champ); }
.eyebrow { text-transform: none; letter-spacing: 0.02em; font-size: 0.85rem; color: var(--b4-gold-2); }
.updated, .intro { color: var(--b4-text-2); }
.site-nav a { min-height: 48px; padding: 0.3rem 1.1rem; background: var(--b4-leaf); border-color: var(--b4-line); color: var(--b4-text); }
.site-nav a[aria-current="page"] { background: var(--b4-lav-fill); color: var(--b4-text); border-color: var(--b4-violet); }
.counts span { background: var(--b4-leaf); border-color: var(--b4-line); color: var(--b4-text-2); }

/* filters, as binder tabs: lavender when selected */
.filters { background: color-mix(in srgb, var(--b4-night) 90%, transparent); border-bottom-color: var(--b4-violet); }
.filters p, .fsheet p { text-transform: none; letter-spacing: 0.01em; font-size: 0.85rem; color: var(--b4-muted); }
.filters button, .fsheet button { min-height: 48px; background: var(--b4-leaf); border-color: var(--b4-line); color: var(--b4-text); }
.filters button:hover, .fsheet button:hover { border-color: var(--b4-violet); }
.filters button[aria-pressed="true"], .fsheet button[aria-pressed="true"] {
  background: linear-gradient(180deg, #BCA6EE, var(--b4-violet)); color: var(--b4-night); border-color: var(--b4-violet);
}
.search-wrap input { background: var(--b4-leaf); border-color: var(--b4-line); color: var(--b4-text); }
.search-wrap input::placeholder { color: var(--b4-muted); }
.filters .search-clear { min-height: 44px; width: 44px; background: transparent; border: 0; color: var(--b4-muted); }
.filters p.search-count, .filters .ended-hint, .filters .era-hint, .fsheet .ended-hint, .fsheet .era-hint { color: var(--b4-text-2); }
dialog.fsheet { background: var(--b4-night); color: var(--b4-text); box-shadow: 0 -12px 40px rgba(12, 7, 26, 0.6); }
dialog.fsheet::backdrop { background: rgb(12 7 26 / 0.6); }
.fsheet-head, .fsheet-foot { border-color: var(--b4-line); }
.fsheet-head::before { background: var(--b4-violet); }
.fsheet-head h2 { color: var(--b4-champ); }
.fsheet .fsheet-done { background: linear-gradient(180deg, var(--b4-gold-2), var(--b4-gold)); color: var(--b4-night); border-color: var(--b4-gold); }
@media (max-width: 520px) {
  /* match the phone gutter (.wrap is 100% - 1.1rem) so the sticky bar never scrolls sideways */
  .filters { margin-left: -0.55rem; margin-right: -0.55rem; padding-left: 0.55rem; padding-right: 0.55rem; }
}
@media (max-width: 640px) {
  .filters .fbtn { background: var(--b4-lav-fill); color: var(--b4-text); border-color: var(--b4-violet); }
  .fbtn-n { background: var(--b4-gold-2); color: var(--b4-night); }
  .filters .fchip { min-height: 44px; background: var(--b4-lav-fill); border-color: var(--b4-violet); color: var(--b4-text); }
  .filters .fchip::after { color: var(--b4-lav); }
}

/* status sections */
.status-section-title {
  text-transform: none; letter-spacing: 0.01em; font-family: Palatino, "Palatino Linotype", "Iowan Old Style", serif;
  font-size: 1.25rem; background: transparent; border: 0; border-bottom: 1px solid var(--b4-line); border-radius: 0;
  padding: 0.3rem 0 0.45rem; color: var(--b4-gold-2);
}
.status-section-title-PASS { color: var(--b4-gain); border-bottom-color: var(--b4-teal); background: transparent; }
.status-section-title-WATCH { color: var(--b4-gold-2); border-bottom-color: var(--b4-gold); background: transparent; }
.status-section-title-FAIL { color: var(--b4-ruby-text); border-bottom-color: var(--b4-ruby-hi); }
.status-section-title-OWNED { color: var(--b4-lav); border-bottom-color: var(--b4-violet); }
.status-section-title-ENDED { color: var(--b4-muted); background: transparent; border-bottom-color: var(--b4-line); }

/* card: a binder page */
.card {
  background: linear-gradient(180deg, #2A1E45, var(--b4-leaf) 30%);
  border-color: var(--b4-line); box-shadow: 0 14px 34px rgba(12, 7, 26, 0.45);
}
.card[data-status="PASS"] { border-color: color-mix(in srgb, var(--b4-gold) 45%, var(--b4-line)); }
.card-head h2 { color: var(--b4-champ); }
.card-meta { color: var(--b4-muted); }

/* badges */
.badge-PASS { background: var(--pass-bg); color: var(--b4-gain); }
.badge-WATCH { background: var(--watch-bg); color: var(--b4-champ); }
.badge-ALERT { background: var(--b4-lav-fill); color: var(--b4-lav); }
.badge-UNVERIFIED { background: var(--b4-sleeve); color: var(--b4-text-2); border: 1px dashed var(--b4-muted); }
.badge-FAIL { background: var(--b4-ruby); color: var(--b4-champ); border: 1px solid var(--b4-ruby-hi); }
.badge-OWNED { background: var(--b4-lav-fill); color: var(--b4-lav); border: 1px solid var(--b4-violet); }
.badge-ENDED { background: var(--b4-sleeve); color: var(--b4-muted); border: 1px solid var(--b4-line); }
.badge-lane, .badge-era-vintage { background: var(--b4-sleeve); color: var(--b4-text-2); border: 1px solid var(--b4-line); }
.badge-era-modern { background: var(--b4-lav-fill); color: var(--b4-lav); border: 1px solid var(--b4-violet); }
.badge-era-unknown { background: var(--b4-sleeve); color: var(--b4-muted); border: 1px dashed var(--b4-line); }
.badge-venue-fanatics { background: color-mix(in srgb, #9E1A36 45%, #1B1230); color: var(--b4-champ); border: 1px solid var(--b4-ruby-hi); }
.badge-venue-alt { background: var(--b4-night); color: var(--b4-gold-2); border: 1px solid var(--b4-gold-deep); }
.badge-venue-goldin { background: color-mix(in srgb, #E2B04A 22%, #1B1230); color: var(--b4-gold-2); border: 1px solid var(--b4-gold); }
.badge-venue-ebay { background: #263A63; color: #DCE6FB; border: 1px solid #5B7BB8; }
.warn-unv { background: var(--b4-sleeve); color: var(--b4-text); border-color: var(--b4-muted); }
.warn-red { background: color-mix(in srgb, #9E1A36 30%, #1B1230); color: var(--b4-champ); border-color: var(--b4-ruby-hi); }

/* scores: gold leads */
.score-pill { border-width: 1.5px; }
.score-pill-high { background: var(--b4-night); color: var(--b4-gold-2); border-color: var(--b4-gold); box-shadow: 0 0 12px rgba(226, 176, 74, 0.25); }
.score-pill-mid { background: var(--b4-night); color: var(--b4-champ); border-color: var(--b4-gold-deep); }
.score-pill-low { background: color-mix(in srgb, #9E1A36 30%, #1B1230); color: var(--b4-ruby-text); border-color: var(--b4-ruby-hi); }
.score-pill-none { background: var(--b4-sleeve); color: var(--b4-muted); border-color: var(--b4-line); }
.score-sides { color: var(--b4-text-2); }
.kv.score-row-high { background: color-mix(in srgb, #E2B04A 10%, #251A3D); border-color: var(--b4-gold-deep); }
.kv.score-row-mid { background: var(--b4-sleeve); border-color: var(--b4-line); }
.kv.score-row-low { background: color-mix(in srgb, #9E1A36 18%, #251A3D); border-color: var(--b4-ruby-hi); }
.kv.score-row-none { background: var(--b4-sleeve); border-color: var(--b4-violet); }
.kv.score-row dt { color: var(--b4-champ); }
.score-detail { color: var(--b4-text); }

/* open listing: platform colours kept, set for the dark base */
.open-btn { min-height: 56px; color: var(--b4-night); background: linear-gradient(180deg, var(--b4-gold-2), var(--b4-gold)); box-shadow: 0 4px 0 var(--b4-gold-deep); }
.open-sub { color: #3B2B12; }
.open-btn-fanatics { background: linear-gradient(180deg, #9E1A36, #76102A); color: #FBEFE0; box-shadow: 0 4px 0 #4E0A1C; border: 1px solid #C7304E; }
.open-btn-fanatics .open-sub { color: #F6D8DC; }
.open-btn-alt { background: linear-gradient(180deg, #4B3482, #2D2145); color: var(--b4-gold-2); box-shadow: 0 4px 0 #170E28; border: 1px solid var(--b4-violet); }
.open-btn-alt .open-sub { color: var(--b4-lav); }
.open-btn-goldin { background: linear-gradient(180deg, var(--b4-gold-2), var(--b4-gold)); color: var(--b4-night); box-shadow: 0 4px 0 var(--b4-gold-deep); }
.open-btn-goldin .open-sub { color: #3B2B12; }
.open-btn-ebay { background: linear-gradient(180deg, #3E5E99, #2B4677); color: #EEF3FF; box-shadow: 0 4px 0 #1B2C4D; }
.open-btn-ebay .open-sub { color: #DCE6FB; }
.open-btn-other { background: linear-gradient(180deg, #4A3A6C, #3B2B5E); color: var(--b4-text); box-shadow: 0 4px 0 #241840; }
.open-btn-other .open-sub { color: var(--b4-text-2); }
.open-btn-removed { background: var(--b4-sleeve); color: var(--b4-muted); box-shadow: none; }
.history-btn { background: var(--b4-lav-fill); border-color: var(--b4-violet); color: var(--b4-lav); }
.history-btn:hover { background: color-mix(in srgb, #9F84DD 30%, #1B1230); }

/* expect box: the decision, first */
.expect-box { background: var(--b4-sleeve); border-left-color: var(--b4-line); }
.expect-box-pass { border-left-color: var(--b4-teal); background: color-mix(in srgb, #4DB8A0 10%, #30224E); }
.expect-box-watch { border-left-color: var(--b4-gold); }
.expect-box-na { border-left-color: var(--b4-line); }
.expect-line1 { color: var(--b4-champ); }
.expect-gain { color: var(--b4-gain); }
.expect-loss { color: var(--b4-ruby-text); }
.expect-unk { color: var(--b4-muted); }
.expect-flag, .expect-warn { color: var(--b4-champ); }

/* facts, solds, risks */
.live-note, .note, .hint, .empty, .sold-note { color: var(--b4-text-2); }
.kv { border-bottom-color: var(--b4-line); }
.kv dt { color: var(--b4-champ); }
.kv.highlight dd { color: var(--b4-gain); }
.kv.miss dd { color: var(--b4-ruby-text); }
.block h3 {
  text-transform: none; letter-spacing: 0.01em; font-family: Palatino, "Palatino Linotype", "Iowan Old Style", serif;
  font-size: 1.05rem; color: var(--b4-gold-2);
}
.sold-link, a.sold-comp { color: var(--b4-text); text-decoration-color: var(--b4-violet); }
a.sold-comp:hover, .sold-link:hover { color: var(--b4-gold-2); text-decoration-color: var(--b4-gold); }
.uncertain { color: var(--b4-champ); }
.empty { background: var(--b4-lav-fill); color: var(--b4-text); }

/* photos in binder sleeves: lavender glow, gold on worth-a-bid cards */
.shot {
  background: var(--b4-sleeve); border: 1px solid var(--b4-violet);
  box-shadow: 0 0 0 3px var(--b4-night), 0 0 0 4px var(--b4-line), 0 10px 26px rgba(159, 132, 221, 0.18);
}
.card[data-status="PASS"] .shot[data-kind="overview"] {
  border-color: var(--b4-gold-2);
  box-shadow: 0 0 0 3px var(--b4-night), 0 0 0 4px var(--b4-gold), 0 12px 30px rgba(226, 176, 74, 0.28);
}
.shot-btn, .shot img { background: #2A1E45; }
.shot figcaption { color: var(--b4-text-2); }

/* lightbox */
dialog.lightbox::backdrop { background: rgb(12 7 26 / 0.88); }
.lb-frame img { background: #2A1E45; }
.lb-cap { color: var(--b4-champ); }
.lb-bar .open-btn.lb-open { min-height: 48px; }
.lb-nav { min-height: 48px; min-width: 48px; background: var(--b4-lav-fill); color: var(--b4-text); border-color: var(--b4-violet); }

/* needs photos */
.needs-photos { background: var(--b4-leaf); border-color: var(--b4-gold-deep); color: var(--b4-text); }
.needs-photos h2, .np-head h3 { color: var(--b4-champ); }
.np-intro, .np-empty, .np-dl dt { color: var(--b4-text-2); }
.np-item { border-top-color: var(--b4-line); }
.np-thumb { background: #2A1E45; }
.np-nothumb { color: var(--b4-muted); border-color: var(--b4-line); }
.np-badge { background: color-mix(in srgb, #E2B04A 22%, #1B1230); color: var(--b4-gold-2); border: 1px solid var(--b4-gold); }
.np-badge.np-ended { background: var(--b4-sleeve); color: var(--b4-muted); border-color: var(--b4-line); }

.site-footer { color: var(--b4-muted); border-top-color: var(--b4-line); }
"""
