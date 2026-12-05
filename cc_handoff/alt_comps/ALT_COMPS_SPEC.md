# Tracker: Alt-only sold comps (6 Dec 2026, ICT). Spec for Claude Code (code change only; data comes as the usual blob)

Approved by Frank 6 Dec 2026 00:45 ICT ("Yes, put it live, refresh daily, and use the new Alt figures in the money lines").
Work on `era-filter-1127` only, never `main`. Never commit plaintext. Do not recompute any field.

## Data (no code needed)
`cc_handoff/shipping/tracker.enc.json` is regenerated every morning by CT (refresh_xps, refresh_alt_comps, sold_and_lastsold, merge_shipping, reencrypt). Copy it over `money/tracker/tracker.enc.json` as before.
Comps now come only from Alt sold sales: `comps[<key>] = {grade, n_30d, sales[{date, price, venue "Alt · <type>", url null}], median_30d, low_30d, high_30d, last{price,date,venue "Alt",type,age_days,old_comp}}`.
A grade with no sale in 30 days has `n_30d: 0`, empty `sales`, and `last` = its newest Alt sale (up to 90 days back); with no Alt sale at all it has `n_30d: 0` and no `last`.

## One code change, `money/tracker/index.html`, `comps()` only (4 lines + 1 CSS rule; diff in `index.comps.patch`, patched copy in `index.patched_20261206.html`, made against the live file sha 6ad840b1)
1. Sale line: nothing to change (data has no `age_days`, so the row reads `date  Alt · type  price`).
2. Empty grade: when `n_30d === 0`, show "no Alt sale in 30 days · last Alt sale $X on <date>" (from `g.last`), or "... · none in the last 90 days" when there is no `last`. Do not show the OLD COMP chip on the grade header (`const old = false`), and do not fall back to `g.last` as a sale row when `n_30d === 0`.
3. CSS: one rule `.grade .stat.empty-alt { color: var(--lavender-ink); font-weight: 600; }`. Nothing else in the CSS or layout changes.
Checked locally: unlock with the real blob, open the Lugia PSA 8 card, the comps section matches the approved preview (screenshot: /workspace/money_preview_lugia_1206/live_local_render_P8_comps.png on the box).
The data works with the old code too (the empty grades then show the OLD COMP chip and one "last" row instead of the new sentence).

## Daily step for the 09:15 "Daily money dashboard refresh (Claude main)" routine
Run before the existing re-encrypt/copy: `cd /workspace/portfolio/owned_pnl_1129 && python3 refresh_alt_comps.py && python3 sold_and_lastsold.py` (exit 3 = Alt blocked or pacer refused: leave the old blob and tell Frank).
