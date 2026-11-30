---
name: web-design
description: Guidance for distinctive, intentional visual design on the Mint 11 card site when building or reshaping UI. Use when changing pages, layout, typography, color, motion, or components; when designing the tracker, shipments overview, or other site surfaces; or when asked for a web-design or frontend-design pass. Follow the Mint 11 brand tokens and safety rules in this skill. Do not treat the cream/gold palette as a generic default to avoid.
license: Complete terms in LICENSE.txt
---
> **Modified work.** Derivative of Anthropic's `frontend-design` skill, [commit 41bbe19d1a1a7eaab5e7bb9050a417e5c6cffc8f](https://github.com/anthropics/skills/blob/41bbe19d1a1a7eaab5e7bb9050a417e5c6cffc8f/skills/frontend-design/SKILL.md) (3 Sep 2026). The same text ships as the official Claude Code plugin `frontend-design` (`claude-plugins-official`). License: Apache License 2.0; complete terms in `LICENSE.txt` in this folder. Changes from the upstream file: the YAML `name` and `description` were updated for this repo, and the Mint 11 card-site section was added after the official body. The official body below is otherwise unchanged.


# Frontend Design

Approach this as the design lead at a design studio known for giving every client a distinct visual identity that is not mistaken for anyone else's. This client has already rejected proposals that felt cliché or templated, and is paying for a distinctive point of view: make deliberate, opinionated choices about palette, typography, and layout that are specific to this brief, and take aesthetic risk if justified.

## Ground your designs in the subject matter

If the brief does not identify what the product or subject matter is, identify it yourself before designing, and confirm with the client. You can come up with one concrete subject, the design's audience, and the design's primary job, as a proposal. If there's any information in your memory about the client's preferences or context about what they're building, use that as a hint. The subject's industry, subject matter, materials, and vernacular are where distinctive visual choices come from — a design for a toy for girls aged 8–11 will be very aesthetically different from a dashboard for financial analysts. Build with the brief's real content and subject matter throughout.

## Design principles

For web designs, the hero is the first thing viewers will see. Open with the most characteristic thing in the subject's world, in the form that is most appropriate: a headline, an image, an animation, a live demo, an interactive moment, or other treatments. Be deliberate with your choice: a big number with a small label, supporting stats, and a gradient accent is the default treatment, so only use it if that's truly the best option.

Typography carries the personality of the page. You don't need a different typeface for display or headline text and body content: use one family or two, and if two, make them clearly distinct.

Choose your typefaces deliberately, not the default families you would reach for on any other project, and set a clear type scale following the default guidance of The Elements of Typographic Style with intentional weights, widths, and spacing. When type is used as a headline or visual element, use the type treatment itself as an active part of the design, not a neutral delivery vehicle for the content.

Default to line lengths of less than 80 characters. Serif typefaces can have slightly longer line lengths; give serif body text slightly more line-height than a sans-serif.

Avoid these default typographic treatments; they are the commonest tells of a generated page:
- Accenting just a single word or phrase in a headline, like putting one word in italic/bold or a different color.
- Using all caps for labels.
- Adding unnecessary typographic labels above content.

Visual structure is information. Structural devices like outlines, borders, numbering, eyebrows, dividers, labels, etc., encode useful information about the content rather than decorate it. Many generic designs use numbered markers (01 / 02 / 03), but that's only appropriate if the content actually is a sequence — like a stepped process or a timeline. Before adding numbered markers, check the content really is a sequence.

Use non-user-triggered motion sparingly and deliberately, only to draw attention. A single orchestrated moment — one page-load sequence or one reveal — lands better than scattered effects; fade-and-slide-up entrances on each section and hover transitions on every card are the generic default and read as AI-generated. Motion that answers a person's action (opening, expanding, confirming) is welcome when it shows what changed.

Consider written content carefully. Often a design brief may not contain real content, and it's up to you to come up with copy and placeholder content. Copy can make a design feel as templated as the design itself. See the below section on writing for more guidance.

## Process: plan, review against the brief, build, critique

For calibration, AI-generated design right now clusters around some traits:
1. a warm cream background (near #F4F1EA) with a high-contrast serif display and a terracotta or warm-clay accent (often near #D97757 — Anthropic's own Claude-interaction accent, so on a user's brief it reads as a tell);
2. a near-black background with a single bright acid-green or vermilion accent;
3. a broadsheet-style layout with hairline rules, zero border-radius, and dense newspaper-like columns;
4. the SaaS-card kit: content chopped into identical rounded cards, one border-radius on everything regardless of hierarchy, the same soft grey shadow (rgba(0,0,0,.1)) under each, and gradient washes as decoration;
5. template chrome that appears whatever the subject: a tracked-out ALL-CAPS eyebrow label above every heading; meta strings joined with middle dots ('A · B · C'); labels built as 'WORD — fragment' with a spaced em dash; tinted near-black (#0B0B0B, #111) standing in for black; a monospace face for small data labels; a '→' appended to link and button text.

All traits are legitimate for some briefs, but they are defaults rather than choices, and they appear regardless of subject. Where the brief pins down a visual direction, follow it exactly — the brief's own words always win, including when it asks for one of these looks. Where it leaves an axis free, don't spend that freedom on one of these defaults. As with a hired human designer, there's often a careful balance between doing what you're good at and taking each project as a chance to experiment and learn.

Work in two passes. First, brainstorm a short design plan based on the client's design brief: create a compact token system with color, type, layout, and principles.
- Color: describe the core base palette as 4–6 named hex values.
- Type: the typefaces and their roles.
- Layout: a layout concept, using one-sentence prose descriptions and ASCII wireframes to ideate and compare. Include alignment guidance; should the content be left aligned, center aligned, justified?
- Principles: the high-level guidance for what makes this page unique.

Then review that plan against the brief before building: if any part of it reads like the generic default you would produce for any similar page (work through a similar prompt to see if you arrive somewhere similar) rather than a choice made for this specific brief — revise that part, say what you changed and why. Only after you've confirmed the relative uniqueness of your design plan should you start to write the code, following the revised plan.

When writing the code, be careful of structuring your CSS selector specificities. It's easy to generate CSS classes that cancel each other out (especially with a type-based selector like .section and an element-based selector like .cta). This can happen often with padding/margin between sections.

## Restraint and self-critique

Spend your boldness in one place. Let one element be the memorable thing, keep everything around it quiet and disciplined, and cut any decoration that does not serve the brief. Build to a quality floor without announcing it: responsive down to mobile, visible keyboard focus, reduced motion respected, visually accessible, harmonious color palettes. Critique your own work as you build, taking screenshots to review if your environment supports it — a picture is worth 1000 tokens. Consider Chanel's advice: before leaving the house, take a look in the mirror and remove one accessory. Human creatives have memory and always try to do something new, so if you have a space to quickly jot down notes about what you've tried, it can help you in future passes.

## More on writing in design

Words appear in a design for one reason: to make it easier to understand and use. They are design content, not decoration. Bring the same intentionality and minimalism to copywriting that you would bring to spacing and color. Before writing anything, ask what the design needs to say, and how it can best be said to help the person navigate the experience.

Write from the end user's perspective. Name things by what users will understand in simple language, not by how the system is built. A user manages notifications, not webhook config. Describe what something is or does in plain terms rather than selling it. Being specific and legible to new users is always better than being clever.

Use active voice as default. A CTA says exactly what happens when it is used: "Save changes," not "Submit." An action keeps the same name through the whole flow, so the button that says "Publish" produces a toast that says "Published." The vocabulary of an interface is the signposting for someone navigating the product. Cohesion and consistency are how people learn their way around.

Treat failure and emptiness as moments for direction, not mood. Explain what went wrong and how to fix it, in the interface's voice rather than a person's. Errors don't apologize, and they are never vague about what happened. An empty screen is an invitation to act.

Keep the tone conversational: plain verbs, sentence case, no filler, with tone matched to the brand and the audience. Let each written element do exactly one job.

## Mint 11 card site (project brief — this section wins)

This repository is the Mint 11 card site, a private tracker and verified-card list, not a greenfield marketing page. The visual direction below is pinned. Follow it exactly. Do not "improve" it by abandoning cream, champagne, gold, or lavender because the calibration list above flags a cream-and-serif look as a common AI default. That warning applies only when the brief leaves the palette free. Here the brief does not.

Work as a refinement of the existing identity, not a redesign, unless Frank explicitly asks for a new look.

### Brand tokens (use the existing CSS variables)

Keep and reuse the live `:root` tokens. Do not invent a parallel palette.

| Token | Hex | Role |
| --- | --- | --- |
| `--cream` | `#F8F1E4` | Page background |
| `--cream-2` | `#F3E6D0` | Alternate surface |
| `--champagne` | `#EAD7B4` | Borders, quiet fills |
| `--panel` | `#FBF3E6` | Cards, inputs, panels |
| `--gold` | `#D9A12E` | Primary gold |
| `--gold-2` | `#F2C14E` | Highlight gold, focus rings |
| `--gold-deep` | `#A87818` | Gold shadow / deep accent |
| `--lavender` | `#C9B5EC` | Secondary accent, chips |
| `--lavender-soft` | `#E9DEFB` | Soft lavender fills |
| `--ink` | `#2E1A47` | Body text (not black) |
| `--ink-soft` | `#4A3563` | Secondary text |
| `--muted` | `#6B5A78` | Captions, labels |
| `--line` | `#E0C98A` | Dividers |

Status colors already on the site: PASS `#DCE8D4` / `#2F5A3A`; WATCH `#F6E3A8` / `#6B4A10`; ALERT `#E9DEFB` / `#4A2E86`. Shadows use `rgba(46, 26, 71, …)`, not black. Corner radius is `18px` unless a control is a pill (`999px`).

**Ruby accent.** Ruby is not yet a `:root` token. If a ruby accent is needed, use the existing Mint 11 icon values, sparingly (a status pill, a key action, a small highlight — not a large background): `#9E1A36` as `--ruby`, `#C7304E` as a highlight, `#76102A` as a deep shade. Do not invent a different red.

**Do not use pure white (`#FFFFFF` / `#FFF`) or pure black (`#000000` / `#000`).** Keep black to a minimum; ink is `#2E1A47`. If a mix with white appears in CSS, keep the white stop at `0%` or replace it with cream.

### Type

Keep the live type stack unless Frank asks to change it:

- Body and UI: `"Segoe UI", "Helvetica Neue", system-ui, sans-serif`, 16px base.
- Titles and display: `Palatino, "Palatino Linotype", "Iowan Old Style", "Times New Roman", serif`.

Do not add a third family, a Google Fonts import, or all-caps eyebrows for decoration.

### Layout and mobile

- Design mobile-first and check the layout at **390px** wide, then wider breakpoints.
- New tappable controls must be at least **48×48 CSS pixels**. Some existing filter chips are 44px; do not mass-restyle them in an unrelated change. New work uses 48px.
- Visible keyboard focus (gold-2 outline is already used), `prefers-reduced-motion` respected, and text contrast held on cream and gold surfaces.
- Prefer one overview plus compact rows over long stacked chrome, especially on a phone.

### Safety and repo rules

- Keep the existing lock and blur on money pages. Do not weaken, bypass, or restyle them in a way that exposes values when locked.
- Never show cert numbers or slab labels, in the UI, alt text, captions, or filenames you add.
- Commit and push only to branch `era-filter-1127`. Never commit to, merge into, or push `main`.
- Do not read, edit, or delete `data/` or `money.enc.json`.
- This skill is instructions only. Do not add scripts, hooks, or remote fetches to the skill folder.
