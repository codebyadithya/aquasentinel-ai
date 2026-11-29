# AquaSentinel AI design system

## Principles

The interface is a light-first, premium environmental intelligence product. It uses restrained color, clear hierarchy and substantial whitespace to keep scientific context easy to read. Interface examples must never imply that prototype values or illustrative graphics are live regional evidence.

## Brand and color

Approved artwork and proportions are defined by `assets/branding/brand-guidelines.md`. The CSS tokens in `apps/web/src/styles/tokens.css` use the colors sampled from that artwork:

| Token              | Value     | Source                                  |
| ------------------ | --------- | --------------------------------------- |
| `--brand-navy`     | `#08304C` | Sampled from supplied standalone symbol |
| `--brand-teal`     | `#14A3A5` | Sampled from supplied artwork           |
| `--brand-wordmark` | `#022B47` | Sampled from wordmark glyph             |

`--surface-page: #F7F9F8`, `--ink: #102D3C`, and `--ink-muted: #50636B` are recommended interface neutrals, not sampled logo colors. The dark preview is a token override for future analytical surfaces, not a replacement brand identity. Place the opaque supplied wordmark on a light surface and preserve its intrinsic ratio. Use the standalone symbol for compact placements; retain the original favicon.

## Typography

Use the local system sans-serif stack (`Inter` when installed, then platform UI fonts) to avoid external font-service dependency. The wordmark remains supplied raster artwork and must not be recreated as text. Use the shared CSS scale from `--text-xs` through `--text-display`, with restrained display sizing and legible body and data text.

## Tokens and layout

`tokens.css` is the source of truth for color, type, spacing, radius, elevation, z-index and motion values. `index.css` defines global semantics and page primitives. `site.css` holds product landing styles; `showcase.css` holds development-only showcase styles. Prefer token values and named component classes over one-off values. The common `.page-container` centers content and scales its gutters. Breakpoints in the page and showcase styles progressively collapse grids and navigation for tablet and mobile.

## Components

Reusable UI lives in `src/components/ui/`: buttons, icon buttons, badges, surfaces, section headings, separators, form controls, tabs, tooltips, dialogs, dropdown menus, breadcrumbs, skeletons, empty states and toasts. Use the branded components for consistent interaction states. Radix primitives provide keyboard behavior and focus management for compound controls. Give icon-only controls an accessible label, connect form labels to inputs, and preserve visible `:focus-visible` outlines.

Motion primitives live in `src/components/motion/`. `Reveal` reveals content once when it enters view; `Parallax` is reserved for non-informational abstract art. Motion is configured to follow the system reduced-motion preference. Do not animate analytical data in a way that changes its interpretation.

## Showcase and production

Open `/__design-system` while running the Vite development server to inspect tokens, typography, components, interactions and motion. The route is registered only when `import.meta.env.DEV` is true and is not part of production navigation. The main page is a branded platform foundation screen, not a fabricated telemetry dashboard.
