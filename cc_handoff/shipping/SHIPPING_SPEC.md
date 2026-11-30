# Tracker: Shipping row + "Current status" button (spec for Claude Code)

30 Nov 2026, Asia/Bangkok (ICT). Frank asked for it. CT prepared the data. Work on `era-filter-1127` only, never `main`.

## Data
`cc_handoff/shipping/tracker.enc.json` = the current tracker blob plus shipping fields. Same password, salt, and scheme as today. Copy it over `money/tracker/tracker.enc.json`. Do not commit plaintext.

New fields in the decrypted JSON:

- `cards[].shipping` and `sold[].shipping` = `{ current: Leg | null, history: Leg[] }`. `history` is newest first.
- `Leg` = `{ leg, from, to, carrier, tracking, track_url, service, ship_date (YYYY-MM-DD), status, status_label, status_text, status_time (ISO +07:00 or null), checked_at (ISO +07:00 or null), shared_with [card ids], card_link ("confirmed" | "inferred") }`
- `status` is one of `awaiting_tracking`, `unchecked`, `label_created`, `in_transit`, `out_for_delivery`, `delivered`, `exception`. `status_label` holds the display text.
- Top-level `shipping_meta` = `{ last_checked_at, status_labels, method }`.

## Render (in `money/tracker/index.html` only)
On each card row, add a **Shipping** line under the status.

1. If `current` is set, show: leg (for example "Alt Vault → ShipMyCards"), then the carrier as a small coloured chip (FedEx purple #4D148C, UPS brown #351C15, USPS blue #333366, other grey), then the tracking number, then "shipped <ship_date as 30 Nov>".
2. Next to it, show a **Current status** button: `status_label`, plus a second small line "checked <checked_at as 30 Nov, 08:55 ICT>". If `checked_at` is null, show "not checked yet".
   - Colour by `status`: delivered green; out_for_delivery or in_transit blue; label_created or unchecked grey; exception red; awaiting_tracking grey with no link.
   - The button and the tracking number both open `track_url` (`target="_blank" rel="noopener"`). Use only `track_url` and never build a URL yourself. If it is null, show plain text.
   - On tap, also show `status_text` and `status_time` (ICT) inside the expanded panel.
3. If `shared_with` is not empty, add "same parcel as <card names>".
4. If `card_link` is "inferred", add a small INFERRED chip.
5. In the expanded panel, add "Shipping history": one line per `history` leg (leg, carrier, number link, status_label, date).
6. If `current` is null and `history` is empty, show nothing.
7. In the page footer, show "Shipping checked <shipping_meta.last_checked_at>" in small text.

Phone: one column at 390 px, and the button must fit on its own line. Keep the existing unlock, auto-lock and blur behaviour, plus the Sold section and last solds.

## Do not
Do not touch `data/`, `money.enc.json`, `chunks/`, workflows, or `main`. Do not fetch carrier sites from the page (the status is static and CT refreshes it). Do not show cert numbers. Reply with the commit SHA and run IDs.
