# grading_tab.py — how build.py calls it

Adds the **Grading notes** tab (B4) to the Card Hunt page. Spec: `mockups/grade-table-1130/CC_SPEC.md`.

## Call

```python
import grading_tab

html = render_page(...)                      # build.py's existing page, unchanged
html = grading_tab.inject(html)              # hosted pages/index.html: fetches grading_table.json at runtime
```

For the large offline `index.html` (no files next to it), embed the table instead:

```python
html = grading_tab.inject(html, table=json.loads(Path("grading_table.json").read_text()))
```

## `grading_tab.inject(page_html, table=None) -> str`

| | |
|---|---|
| **Input `page_html`** | The full page HTML from `render_page()`. It must contain `</style>`, `</body>` and `<main id="list">`. |
| **Input `table`** | Optional. The grading table as a dict or JSON text. If given, it is embedded in the page (`<script type="application/json" id="grading-data">`), and bad JSON fails the build. If `None`, the page fetches `grading_table.json` next to `index.html`, then `mockups/grade-table-1130/grading_table.json`. |
| **Output** | The same HTML with the tab's CSS added before the first `</style>` and its script added before `</body>`. |
| **Errors** | `ValueError` if `</style>` or `</body>` is missing. |
| **Repeat calls** | Safe. A second call returns the page unchanged. |

Also exported: `grading_tab.CSS`, `grading_tab.JS`, `grading_tab.DATA_URLS`.

## What CT needs to do

1. Call `inject()` as shown, after `render_page()` and before writing the page.
2. Put `grading_table.json` in `pages/`, next to `index.html`, so it lands at the site root. The hosted page reads it there; the `mockups/` path is not served by `pages.yml`.
3. No `pages.yml` change is needed. The tab adds itself to the site nav, whether `pages.yml` injected that nav or the script has to create it.

## What it does in the browser

- Adds **Grading notes** to the site nav, next to Cards. `#grading` shows the table and hides the Cards list, filters and the needs-photos panel.
- Each card name links to `#<id>`. Following it shows the Cards tab, clears any search or filter hiding the card (and picks ENDED for ended cards), jumps to the card below the sticky filter bar and briefly outlines it in gold. Direct links to `index.html#<id>` behave the same way.
- If a row's `id` has no card on the page, it shows "That card is not on the Cards tab in this build" instead of failing silently.
- On phones (640 px wide or less), each row becomes a stacked card, so CNTR, CRNR, EDGE, SURF and Guess stay on screen.

## Data rules it enforces

- **OWNED rows never show a price**, even if the data has one.
- `null` shows as —, and no number is ever invented.
- Cert-like numbers in the text are masked.
- Only the spec's columns are read. `coverage`, `tag_scores` and `reasons` are ignored, and no max-bid or all-in figures are shown.
- Rows keep the file's order: lane, then guess, then name.
- Colours: 10 is teal, 9.5 or a `*` guess is gold, 9 is champagne, 8.5 is lavender, 8 and lower or — is muted, and FAIL rows are ruby.

## Checked (30 Nov 2026)

Tested on pack `bb11c560` with `mockups/grade-table-1130/grading_table.json`, at 1200 px and 390 px:
- **Data:** all 17 ids match a card on the Cards page, including the 5 owned cards, whose class is `card card-owned`. 17 rows, 17 phone cards and 33 legend entries render; all 5 owned rows show —.
- **Links:** following a link opens and scrolls to the card, including cards hidden by filters.
- **Navigation:** the back button returns to the table, and the Cards link returns to the list.
- **Design:** no sideways scroll, AA contrast, 48 px tap targets on phones, no pure white or black.
- **Modes:** embed mode works, and with no data file the tab shows a clear "not available" message.
