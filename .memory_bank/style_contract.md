# Style Contract — «Дай Лапу» (Т-Банк Хакатон)

Single source of truth for visual styling, typography, terminology, and layout invariants across the presentation (`presentation/deck/`).

## 1. Color Palette (Source: `Инфа/2026-12-17-hackathon-dai-lapu (1).html`)

| Token | Value | Usage |
| :--- | :--- | :--- |
| `--t-white` | `#FFFFFF` | Primary slide background (Slides 02, 03, 05, 06, 08) |
| `--t-yellow` | `#FFDD2D` | Brand accent blocks, active nodes, KPI numerals on dark slides, badges |
| `--t-yellow-light` | `#FFE560` | Secondary gradient stop |
| `--t-black` | `#333333` | Body dark surface & primary ink |
| `--t-black-ink` | `#111111` | Display titles & high-contrast pills |
| `--t-black-light` | `#585958` | Secondary captions & subtitles on light surfaces |
| `--t-gray-light` | `#F3F3F5` | Non-accent card fill |
| `--t-gray` | `#E0E1E3` | Hairline borders & inactive tracks |
| `--t-dark` | `#5D5D5D` | Dark slide gradient stop |
| `--gradient-yellow` | `linear-gradient(135deg, #FFDD2D 0%, #FFE560 100%)` | Slide 01 background |
| `--gradient-dark` | `linear-gradient(135deg, #333333 0%, #5D5D5D 100%)` | Slides 04, 07, 09 backgrounds (full-slide dark, never isolated dark cards on white) |
| `--t-positive-bg` | `#DAECBD` | Pros / Implemented column tint (Slide 08) |
| `--t-negative-bg` | `#FFBFA3` | Cons / Honest limitations column tint (Slide 08) |

## 2. Typography

- **Primary Sans:** `T-Sans` (weights `400`, `500`, `700`), loaded locally from `/fonts/t-sans-{400,500,700}.woff2`.
- **Numeric / Display KPIs:** `T-Sans Condensed` (weights `400`, `500`, `700`), loaded locally from `/fonts/t-sans-condensed-{400,500,700}.woff2`, with `font-variant-numeric: tabular-nums`.
- **Fallback stack:** `-apple-system, "Segoe UI", Roboto, Inter, Arial, sans-serif`.
- **Forbidden:** Google Fonts CDN requests (`fonts: false` in Slidev frontmatter), system font as primary, synthetic Light/Black/Italic weights.

## 3. Geometry & Layout Invariants

- **Slide canvas:** `980 × 551.25` px (`16:9`), `colorSchema: light` forced in frontmatter.
- **Unified cards & media frames (user override):** ONE single border-radius token `--t-radius: 16px` and `1.5px` border across ALL content cards (`.t-card*`) and ALL UI/bot/chart frames (`.t-shot-frame`, `overflow: hidden`), `#E0E1E3` on light slides and `rgba(255,255,255,0.16)` on dark slides. Never mix square `0px` frames with rounded cards on the same slide.
- **Media sizing:** proportional `w-full h-full` / `object-contain` inside containers — zero hardcoded `w-[162px]` traps.
- **GSAP arrow anchors:** static outer wrapper element holds the selector class measured by `pos(...)`; entrance transforms go strictly on an inner child `<div>`. `two.front` SVG layer elevated to `z-index: 120 !important`.
- **`v-mark` annotations:** every `<span v-mark="...">` wrapped in `<span class="relative inline-block">`.
- **Print / PDF safety:** universal reset of `box-shadow`, `backdrop-filter`, and `filter` inside `@media print`; exact `@page { size: 980px 551.25px; margin: 0; }`; all `v-click` states forced visible; gradient-clipped text replaced with solid accent color.

## 4. Team & Canonical Terminology

- **Team Telegram handles (5 members):** `@rustyspy`, `@xxatope`, `@GlaDOSvlaDOS`, `@Gray_Pikachu`, `@yaszdlcv`.
- **Canonical terms:** «Дай Лапу» · «Второй шанс» (Fair-AI) · Underdog Risk · «Забрать в семью» · «Честный отчёт» · «стартовый демо-сид» (for `470 / 375 / 95 BYN` — never present as real money!) · калиброванная модель (in `.NET`, not live joblib ensemble).
- **Numeric precision (uniform across deck):**
  - Kaggle PetFinder: `14 993` анкеты, `OOF ROC-AUC = 0.728` (exact `0.7276`), `never-adopted = 0.787` (`0.7865`), `QWK = 0.419` (`0.4188`).
  - A/B simulation (`alpha = 0.35`): Exposure Gini `0.856 → 0.553` (`−35.4%`), coverage `21.0% → 73.8%`, vulnerable matches `1 507 → 2 057` (`+36.5%`), like rate `45.1% → 40.4%`.
  - Seed charity report: `470 BYN` собрано / `375 BYN` потрачено / `95 BYN` остаток (`5` донатов, `4` расхода).
  - Categories (fixed set): `Корм`, `Лечение`, `Передержка`, `Стерилизация`.
- **Mascot:** Барсик (warm brown tabby chibi cat, yellow bandana, T-shield pendant) — appears ONLY as a static hero illustration (`barsik-wave.png`, `320×340px`) on Slide 01 and Slide 10. Zero interactive `<BarsikMascot />` widget and zero scattered corner mascot stickers on content slides (Slides 02–09).
- **Copy hygiene:** Zero raw developer jargon (CLI commands, HTTP routes, file paths, `Ctrl+C`, `SQLite`) on product/demo slides; keep human product language across Slides 01–08 and 10, concise stack summary on Slide 09 only.
