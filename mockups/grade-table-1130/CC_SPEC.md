# Claude Code spec — Grading notes tab

**Branch:** `era-filter-1127` only (never `main`).
**Owner:** you own the site code. CT owns the data. Do not change `cards.json`, lane scores, or how subgrades are computed.
**Do not publish** until Frank says so.

## Data

Read `/grading_table.json` from the site root. CT's `build.py` packs it next to `index.html`; it will be at the site root from the next pack. A current copy for this handoff is at `mockups/grade-table-1130/grading_table.json`.

Top-level fields: `generated_at`, `kb_method`, `note`, `mapping`, `legend` (`[{code, meaning}, …]`), `coverage_summary`, `cards`.

Each `cards[]` row (already sorted **lane ascending, then guess high-to-low, then name**):

| Field | Type | Display |
|---|---|---|
| `id` | string | Card id |
| `href` | string | In-page link, `#<id>`, to that card on the Cards tab |
| `status` | string | PASS / WATCH / FAIL / OWNED (badge) |
| `lane`, `lane_label` | string | e.g. `"1"`, `"Lane 1 · TAG Flip"` |
| `name` | string | Short name |
| `title` | string | Full title (tooltip / aria) |
| `price` | string or `null` | e.g. `"$1,250"`. **`null` for OWNED — never show a buy price** |
| `price_kind` | string or `null` | `"bid"`, `"BN"`, or `"ask"` |
| `current_grade` | string | e.g. `"PSA 9"` |
| `cntr`, `crnr`, `edge`, `surf` | string or `null` | `"10"`, `"9.5"`, `"9"`, `"8.5"`… Render `null` as **—**. Never invent a number. |
| `guess` | string or `null` | e.g. `"TAG 10"`, `"TAG 10*"`, `"CGC 9"`. `*` = the other grade is possible. `null` → **—** |
| `notes` | string[] | Short defect codes under the name |
| `coverage`, `tag_scores`, `reasons` | object | For debugging only; do not show on the page |

No cert numbers, no slab labels, no max bids, no all-in.

## UI

Add a **Grading notes** tab (sibling of Cards / Owned / Ended), B4 theme (dark plum base, gold/champagne accents, lavender highlights). Match the mockup:

- Desktop 1200: `mockups/grade-table-1130/table-1200.png` and `table.html`
- Mobile 390: `mockups/grade-table-1130/table-390.png` (stacked cards so CNTR / CRNR / EDGE / SURF / Guess stay on screen; do not hide them behind a sideways scroll)

Columns: `#`, card name + notes codes, price, grade now, CNTR, CRNR, EDGE, SURF, Guess.

Colour (subgrades and Guess):

- **10** / TAG 10 or CGC 10 / PSA 10 — teal (`#4DB8A0` / `#8AD6C3`)
- **9.5** or a `*` guess (10/9 possible) — gold (`#F3CF72`)
- **9** — champagne (`#EFDDB8`)
- **8.5** — lavender (`#D2C0F5`)
- **8** and lower — muted (`#BFB1D6`)
- **—** — muted
- **FAIL** rows only — ruby (`#9E1A36` / `#C7304E`). No orange, no bright green, no pure white or black.

Show the `legend` block under the table (codes + meanings). Keep the existing label-cropped photos and Cards tab as they are.

Sort with the file's order (lane then guess). If you re-sort in the client, use the same rule.
