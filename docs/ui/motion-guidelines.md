# Motion guidelines

## Intent

Motion should clarify hierarchy, acknowledge input and help orient the reader. Use the existing `motion` package via `motion/react`; do not add a second animation framework. Favor opacity and small transform changes. Avoid movement that competes with scientific content.

## Shared patterns

- Route entry: short opacity and slight vertical transition.
- Scroll reveal: `Reveal` uses a small 18 px offset, approximately 580 ms emphasized easing, and `viewport.once` so content does not repeatedly replay.
- Parallax: `Parallax` uses `useScroll` and `useTransform` for subtle movement of abstract decorative art only. Keep distances small; do not apply to text, measurements, charts, markers or map layers.
- Component feedback: use brief background, border or elevation transitions. Keep dialog and menu motion restrained and allow the underlying accessible primitive to manage focus and dismissal.

## Reduced motion

`MotionConfig reducedMotion="user"` follows the operating-system setting. `Reveal` begins in its final state when reduced motion is requested, and `Parallax` removes its animated transform. CSS also removes smooth scrolling, transitions and nonessential animation under `prefers-reduced-motion: reduce`. Preserve all information and controls in either mode.

## Performance

Prefer compositor-friendly opacity and transform properties. Avoid continuous decorative loops, layout animation for large sections, high-frequency scroll handlers and long lists of independently animated nodes. Keep scroll effects scoped to the visible decorative element and verify them on lower-powered laptops and mobile devices.

## Future MapLibre standards

When the GIS map is introduced, use MapLibre camera transitions with measured, short durations and predictable easing. Keep zoom and pan directly controlled by the user; do not use parallax on the map. Fade layers or markers only when the change communicates loading, visibility or selection. Selected locations may receive a restrained outline or pulse with a static equivalent under reduced motion. Do not animate boundaries or geometry in a way that suggests positional uncertainty or changes the represented data.
