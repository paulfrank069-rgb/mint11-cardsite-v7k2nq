# Tracker: shipping (Option B + Shipments overview), spec for Claude Code

Version 2, 30 Nov 2026, Asia/Bangkok (ICT). Frank picked Option B plus an overview panel. CT prepared the data. Work on `era-filter-1127` only, never `main`.

## Data
Copy `cc_handoff/shipping/tracker.enc.json` as-is over `money/tracker/tracker.enc.json`. It uses the same password, salt and scheme as today. Do not commit plaintext, and do not edit or recompute any field.

### Per card: `cards[].shipping` and `sold[].shipping`
| Field | Type | Meaning |
|---|---|---|
| `stage` | int 0-5 or null | 0 Bought, 1 Shipped to SMC, 2 At SMC, 3 At grader, 4 Shipped back, 5 Delivered to Frank. **null = CT is not sure**; show `stage_note` and no highlighted step |
| `stage_label` | string or null | Display name of the stage |
| `stage_note` | string or null | Short caveat (for example "grading done, return not shipped yet") |
| `overview_bucket` | string | `in_transit`, `at_smc`, `at_grader`, `delivered`, `awaiting_tracking`, `other` (`sold` for sold cards) |
| `current` | Leg or null | Active parcel leg |
| `history` | Leg[] | Earlier legs, newest first |

`Leg` = `{ leg, from, to, carrier, tracking, track_url, service, ship_date (YYYY-MM-DD), status, status_label, status_text, status_time (ISO +07:00 or null), checked_at (ISO +07:00 or null), shared_with [card ids], card_link ("confirmed" | "inferred") }`

`status` is one of `awaiting_tracking`, `unchecked`, `label_created`, `in_transit`, `out_for_delivery`, `delivered`, `exception`. Display it with `status_label`.

### Top level
- `parcels[]`: one entry per active parcel, for the overview. Each entry is `{ parcel_id, card_ids[], card_names[], leg, from, to, carrier, tracking, track_url, ship_date, status, status_label, status_text, status_time, checked_at, stage, stage_label, stage_note, card_link }`. A parcel holding several cards appears once.
- `shipping_meta`: `{ stages[6], overview_counts {in_transit, at_smc, at_grader, delivered, awaiting_tracking, other}, overview_note, last_checked_at, status_labels, method }`. The counts are cards, not parcels.

### How CT sets the stage (fixed rules, from the card's latest leg: the active leg, else the newest past leg)
| Leg | Status | stage |
|---|---|---|
| seller (Alt/Fanatics vault/eBay) -> SMC | awaiting_tracking (bought, not shipped) | 0 |
| seller (Alt/Fanatics vault/eBay) -> SMC | shipped, not delivered | 1 |
| seller -> SMC | delivered | 2 |
| SMC -> grader (PSA/CGC/TAG, or Fanatics for CGC grading) | delivered | 3 |
| SMC -> grader | not delivered | **null** (between 2 and 3) |
| grader -> SMC | awaiting_tracking | 3 |
| grader -> SMC | moving | 4 |
| grader -> SMC | delivered | 2 (back at SMC) |
| SMC or grader -> Frank | not delivered / delivered | 4 / 5 |
| no shipment on file, or no rule fits | - | null + note |

Overview bucket, one per card: `awaiting_tracking` if the current status is awaiting_tracking. Otherwise `in_transit` if the current status is unchecked, label_created, in_transit, out_for_delivery or exception. Otherwise by stage: 2 = at_smc, 3 = at_grader, 5 = delivered.

## Render (only in `money/tracker/index.html`)
1. **Shipments overview panel** at the top, after unlock:
   - Count chips for In transit, At ShipMyCards, At grader, Delivered and Awaiting tracking, taken from `shipping_meta.overview_counts`.
   - Then one line per `parcels[]` entry: carrier chip, tracking number (linked), leg, the cards (`card_names`), the status pill, and "checked <checked_at, e.g. 30 Nov, 08:55 ICT>" (or "not checked yet").
   - Small footer: "Shipping checked <last_checked_at>".
2. **Closed row:** a compact status pill (`current.status_label`) that opens `current.track_url` (`target="_blank" rel="noopener"`). Show no pill when `current` is null. Show plain text with no link when `track_url` is null.
3. **Expanded panel:**
   - A step bar of the 6 `stages`, with the current `stage` highlighted. When `stage` is null, highlight nothing and show `stage_note`.
   - The current leg: leg, carrier, number link, ship date, `status_text`, `status_time` and `checked_at`, all in ICT.
   - "Same parcel as …" when `shared_with` is not empty, and an INFERRED chip when `card_link` is "inferred".
   - "Shipping history": one line per `history` leg.
4. **Filter chip "In transit":** matches cards whose `current.status` is `in_transit`, `out_for_delivery`, `label_created` or `exception`. Also include `unchecked` (shipped but not yet read; it is the same as `overview_bucket == "in_transit"`).
5. **Colours:**
   - delivered: the existing green
   - in_transit and out_for_delivery: lavender-ink
   - label_created and unchecked: champagne
   - exception: ruby
   - awaiting_tracking: muted grey
   - step bar: gold, with a ruby ring on the current step
6. Use only the `track_url` values given. Never build carrier URLs, and never fetch carrier sites from the page.

Phone: 390 px, one column, no sideways scroll. Keep the unlock, auto-lock and tap-to-blur behaviour, the Sold section and last solds. Show no cert numbers.

## Do not
Do not touch `data/`, `money.enc.json`, `chunks/`, workflows, or `main`. Reply with the commit SHA and the run IDs for pages.yml, sync.yml and pages-build-deployment.
