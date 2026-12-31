# EyeNova AI design system

> **Default look:** the dark mode (Obsidian Pearl Elite), set in `.streamlit/config.toml`. Pages use the full window width
> (up to 2400 px). Eye-test letters always stay on white and are never scaled.

## Themes
| Style | Used for | Character |
|---|---|---|
| **Silver Champagne** | Whole website — light mode (default) | Sophisticated |
| **Obsidian Pearl Elite** | Whole website — dark mode (⋮ → Settings → Dark) | Luxury |
| **Champagne Grey** | Homepage accents | Elegant |
| **Platinum Teal** | Main pages and test set-up | Medical premium |
| **Titanium Aqua** | AI dashboard, AI analysis, camera tools | Futuristic |
| **Graphite Silver** | Results, reports, history, patient records, PDF | Professional |

All values live in `components/theme.py` (modes and area palettes) and `.streamlit/config.toml`;
`assets/styles.css` only uses `var(--en-*)` tokens. The light/dark choice follows the visitor's Settings
(or their system setting).

**Eye tests:** the page around a test follows the website theme, but the test area itself is a plain white
"test screen" (`st.container(key="testscreen_*")`) with black symbols and simple grey-bordered buttons in every mode.
The stimuli files (`components/graphics.py`, `utils/plates.py`) are unchanged.

## Tokens
Defined once in `.streamlit/config.toml` (Streamlit theme) and `assets/styles.css` (`:root` CSS variables);
Python accents in `components/ui.py` (`PALETTE`, `ACCENTS`).

| Token | HEX | Use |
|---|---|---|
| Deep Teal | `#344F50` | primary buttons, navbar, headings |
| Muted Teal | `#668583` | secondary buttons, icons, accents |
| Champagne Ivory | `#FAF7F0` | main background |
| Champagne Gold | `#DCCBA8` | premium highlights, Start Test pill, decorative details |
| Sage Green | `#B7C9BE` | soft backgrounds, background waves, secondary accents |
| Pure White | `#FFFFFF` | cards, forms, glass panels |
| Dark Navy | `#263747` | body text, dark panels |
| Slate Grey | `#6C7770` | muted text |
| Warm Beige / Pale Champagne | `#E8DFCE` / `#F0E7D7` | borders, soft panels |
| Soft Lavender | `#D8D5F3` | AI chips |
| Medical Green / Amber / Muted Red | `#2E9E6B` / `#E8A23A` / `#C65353` | Normal / Borderline / Abnormal flags |

Style: light ivory canvas with soft sage and champagne waves; white rounded glass cards with champagne borders;
pill-shaped deep-teal buttons; round deep-teal header badges (check, shield, lock, question, mail…); illustrated test
cards (E chart, colour wheel, Amsler grid, radial fan); 1-2-3 step indicators on every test.

**Eye tests keep their original clinical colours:** white page background, black optotypes, grid and dial lines,
and the original colour-vision plate colours, so measurements are not affected by the brand palette.
Result flags keep green / amber / red for clarity.

Fonts: **Poppins** (headings), **Inter** (body, buttons, statistics) — loaded through the Streamlit theme.

## Components
- **Top glass navigation** (`st.navigation(position="top")`): Home · Tests ▾ · Results ▾ · About ▾ · Safety ▾ · Account ▾,
  plus a **Start Eye Test** button in the top strip. Collapses to a menu on mobile.
- **Buttons:** primary = teal gradient; secondary = frosted glass; all with hover, active, `:focus-visible` (aqua ring)
  and disabled states; loading via `st.spinner`.
- **Containers by key prefix:** `glass_*` (glass card), `glasshover_*` (lifts on hover), `premium_*` (gradient card),
  `clinic_*` (plain white), `darkside` (navy dashboard panel), `enfooter` (dark footer with real page links).
- **Page header** `page_header(..., variant)`: glass · `dark` · `clinic` · `amber` · `premium` (chosen automatically from
  the page theme).
- **Page themes** `page_theme(name)`: `glass`, `clinical`, `premium`, `amber`, `dark`, `aqua` — CSS injected only on that page.

## Page identities
| Page | Theme |
|---|---|
| Home | Futuristic teal glass: dark hero, digital grid, animated scanning rings |
| Dashboard | Futuristic dark control centre with navy side panel |
| Instructions, Visual acuity, Near vision, Colour, Amsler, Astigmatism, Contrast, Calibration, Patient intake, FAQ | Minimal clinical white |
| AI analysis, Camera tools | Futuristic dark |
| Results, History, Report | Premium gradient |
| About, Contact, Profile, Login, Register, Recovery | Light aqua glass |
| Safety & disclaimer | Clinical + warning amber |
| Privacy | Security-focused glass with shield/lock |
| 404 | Creative futuristic teal with robot |

## Rules
- Clinical stimuli are drawn at calibrated CSS-pixel sizes inside white boxes and are **never scaled** by responsive CSS
  (`.eyenova-stimulus img { max-width: none }`); they scroll instead of shrinking.
- No animations on test stimuli; `prefers-reduced-motion` disables all motion.
- Colours outside the palette are limited to result flags (green/red) for accessibility.

## Known Streamlit limits
- Unknown URLs are redirected by Streamlit to the home page (with a notice); the branded 404 page is at `/404`.
- Print uses the browser print dialog; navigation and buttons are hidden by print CSS.
