# How-we-grade images (handover)

- `howimg/<lot or card id>/`: per card
  - `front_centering.jpg`, `back_centering.jpg`: green = card cut, yellow dashes = inner border line, ratios in the caption
  - `F-TL … B-R.jpg`: 16 spot crops; red circle on each charged mark, red outline + caption on charged spots
  - `front_surface.jpg`, `back_surface.jpg`: charged surface flaws circled with points and rule
  - `*_relief.jpg`: relief view where one exists
- `gradeimg.json`: list file for the site, keyed by lot / card id (image paths relative to `howimg/`)
- `manifest_w257.json`: fuller manifest (same keys)

Not live. 32 wear-only lots have no centering images (centering not measured, capped at 949).
