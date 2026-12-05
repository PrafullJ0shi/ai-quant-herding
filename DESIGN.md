# Design: AI Quant Herding site

Written before the page. The page reads like a short technical report (Tufte, NASA TM series):
numbers first, prose to explain them, figures that can be printed in black and white.

## Principles

1. Every figure answers one question, stated in its caption.
2. The headline result is a sentence with numbers, not a slogan.
3. Negative results are shown at the same size as positive ones.
4. No decoration: no gradients, glows, shadows, emoji, icons-as-ornament, or card grids.
5. One accent colour, used on at most two marks per figure (the strategy line, the focal node).

## Tokens

| Role | Light | Dark |
|---|---|---|
| paper | `#FAF9F6` | `#141516` |
| ink | `#1B1B1A` | `#E9E7E2` |
| muted (secondary text, axes) | `#5E5D58` | `#A6A39C` |
| soft (baselines, gridlines) | `#9C9A93` | `#6E6C67` |
| rule (hairlines) | `#DAD7CF` | `#2F3134` |
| accent | `#1F4E8C` | `#86AEE6` |

Dark mode follows `prefers-color-scheme`. Every SVG uses the same CSS variables (inline on the
page; an embedded `<style>` with the same media query in standalone SVGs for the README).

## Type

Two families only:

- **Newsreader** (serif): title, headings, body, captions.
- **IBM Plex Mono**: numbers in tables, axis labels, data labels, code, file names.

Fixed scale (px): 12 · 14 · 16 · 20 · 26 · 34. Body 16/1.55. Captions 14. Axis labels 12.
Headings in Newsreader 500, never bold-italic, never all caps except the small mono eyebrow.

## Spacing

4-px base. Allowed steps: 4 · 8 · 12 · 16 · 24 · 32 · 48 · 64. Text column 680 px; figures may
widen to 960 px. Section gaps 48 px. Hairline rules (1 px `rule`) separate sections.

## Figures

- Editorial SVG written by `scripts/build_site.py`, never a charting library default and never raw
  Mermaid.
- Lines: strategy in accent 1.8 px; others ink/muted/soft 1.2 px; baselines dashed `5,4`.
- Labels sit at the end of each line (direct labelling) instead of a floating legend where
  possible; otherwise a bottom legend strip.
- Diagrams: at most 9 nodes, right-angle connectors only, rectangles with 4 px radius, accent on
  at most two nodes, no shadows.
- Every SVG has `role="img"`, a `<title>` and a `<desc>`.

## Page order

1. Title, one-paragraph abstract, the label *paper / untested, not financial advice*.
2. Result: equity curves vs baselines, and the results table.
3. Current state: latest forecast per coin (fan charts) and the signal table.
4. Method: architecture diagram, walk-forward timeline, rules.
5. Data sources, including the gated Hugging Face dataset note.
6. Limits. Credits.
