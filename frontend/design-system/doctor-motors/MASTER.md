# Doctor Motors — design system (master)

Identity **B "Graphite & Rosso"** — sporty luxury (chosen by the user on 2026-11-24 over "Obsidian & Champagne").
Generated with the ui-ux-pro-max skill (`luxury automotive dealership premium`, motion 8, variance 6, density 3):
pattern Hero-Centric, style Motion-Driven, "premium dark + action red". The skill's Inter/Playfair pairing has no
Arabic, so the Arabic faces come from its `arabic` typography search.

## Tokens
Source of truth: `src/styles/tokens.css` (primitives `--color-dm-*` → semantic `--color-*`). Components use semantic
tokens only; raw hex values and physical sides (ml/mr/left/right) are rejected by eslint.

| Role | Day | Night |
|---|---|---|
| background | graphite-50 `#f4f5f7` | graphite-950 `#0e1014` |
| surface | `#ffffff` | graphite-850 `#181b22` |
| foreground | `#0f1115` | `#f2f3f5` |
| muted text | graphite-500 `#535864` | graphite-300 `#9ea3ad` |
| primary (ink buttons) | `#0f1115` | `#f2f3f5` |
| accent (CTA fill) | rosso-600 `#b3122e` | rosso-600 `#b3122e` |
| accent text | rosso-700 `#9e0f28` | rosso-300 `#f0566e` |

## Typography
- Display: El Messiri (Arabic) / Playfair Display (English, first in the stack on `lang=en`).
- Text: Noto Sans Arabic (Arabic) / Inter (Latin). Base 16px, line-height 1.6. Latin digits in both languages.

## Motion
- `--ease-lux` (≈ expo.out) for entrances, `--ease-theme` 1600 ms for day ⇄ night, which also drives the 3D car
  (`nightStore`). Everything honours `prefers-reduced-motion`.

## 3D car colors
Paint and light colors for the 3D car are constants in `src/components/three/palette.ts` (day pearl / night rosso),
not CSS tokens, because the WebGL scene reads them directly.
