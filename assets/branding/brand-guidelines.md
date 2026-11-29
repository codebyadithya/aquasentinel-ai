# AquaSentinel AI brand guidelines

These notes describe the supplied artwork. The source files are retained byte-for-byte under `assets/branding/source/`; frontend copies live under `apps/web/public/branding/`.

## Supplied assets and intended use

| Original asset             |           Dimensions | Format/background                     | Use                                                                                                                   |
| -------------------------- | -------------------: | ------------------------------------- | --------------------------------------------------------------------------------------------------------------------- |
| `assets/logo.png`          |    1024 × 1024 (1:1) | RGB PNG, opaque white background      | Standalone symbol for compact brand placements.                                                                       |
| `assets/favicon.png`       |  1536 × 1024 (1.5:1) | RGBA PNG with transparency            | Browser favicon reference. The source is wide; keep it unchanged and preserve its intrinsic ratio wherever displayed. |
| `assets/logo-wordmark.png` | 2048 × 768 (2.667:1) | RGB PNG, opaque near-white background | Full symbol and wordmark for application header and brand-led documents.                                              |

The white-background logo and wordmark are suited to light surfaces. The transparent favicon can be displayed on light or dark surfaces; inspect contrast at the rendered size. The white background in the other two supplied files is part of their pixels and must remain unmodified. Do not remove it, crop artwork, recolour, stretch, or redraw. Render images with `height: auto` or `object-fit: contain`.

## Palette sampled from supplied artwork

PNG pixel colours were decoded and counted across the opaque logo artwork. Smooth edges introduce nearby antialias colours; these are representative dominant source pixels, not a claim that every pixel has a flat fill.

| Role          | Sampled HEX | Evidence                                                                                                 |
| ------------- | ----------- | -------------------------------------------------------------------------------------------------------- |
| Deep navy     | `#08304C`   | One of the most frequent opaque colours in the standalone mark and transparent favicon.                  |
| Teal          | `#14A3A5`   | Most frequent opaque colour in the transparent favicon; adjacent pixels vary slightly from antialiasing. |
| Wordmark navy | `#022B47`   | Dominant non-white wordmark glyph pixel.                                                                 |

Recommended interface neutrals (design suggestions, not sampled logo colours): `#F7F9F8` page background, `#FFFFFF` surface, `#102D3C` body text, and `#50636B` secondary text. The minimal scaffold currently uses the sampled navy and teal with these neutrals.

## Typography

The supplied raster wordmark does not define an editable typeface. For interface text, use a clean system sans-serif stack (`Inter`, `ui-sans-serif`, `system-ui`, `Segoe UI`, sans-serif) until a licensed product typeface is selected. Do not attempt to recreate the raster wordmark with live text.

## Clear space and minimum size

No formal clear-space or minimum-size specification was provided with the raster assets. As an implementation recommendation, keep at least the height of the standalone symbol as clear space around a prominent logo placement. For the wordmark, preserve a quiet margin of at least 5% of its rendered width on each side. Use the standalone mark when a full wordmark would become illegible; do not shrink either image below a size where the supplied artwork remains clearly legible. These are practical recommendations, not source-provided brand rules.
