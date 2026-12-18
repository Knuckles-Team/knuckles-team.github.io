# Design language v2: Biomes

Spec rows: SITE-FRONT-R032 (tokens), R033 (contrast), R034 and R035 (one shell, tab transitions), R037 (motion), R040 (applied everywhere).
The tokens live in [`tokens-v2.css`](tokens-v2.css). Nothing else on the site names a colour, a size or a duration.

## The story

The ecosystem is nature inspired, so the site is a walk through biomes rather than a single green wash. Every hue has a place and a job.

| Biome | Hue | Where it lives on the site |
|---|---|---|
| Glacier and ice lake | `glacier` (blue) | The primary action, links, "info", infrastructure and platform |
| Caribbean shallows | `lagoon` (teal) | Data, highlights, hover glow, the end of the ocean gradient |
| Jungle and forest | `jungle` (green) | Success, "works today", home and foundations |
| Mango | `mango` (amber) | Warnings, finance, the warm accent that makes the cool hues pop |
| Dragonfruit | `dragon` (magenta) | Media, interfaces, the loudest accent: use sparingly |
| Passionfruit | `passion` (violet) | Infrastructure categories, depth and "planned" |
| Berry | `berry` (crimson) | Danger, security |

Surfaces are the ground those hues stand on. In light mode that is **alpine snow** (`surf-0`, a cool white), pure white cards (`surf-1`), **white sand** (`surf-2`, a warm band for contrast) and **glacier mist** (`surf-3`, `surf-4`, the pale blue of ice). In dark mode it is a **deep lagoon night**: near-black teal (`surf-0`) rising to lit water (`surf-4`). The ink is spruce, never pure black, and the dark-mode ink is frosted white. Contrast comes from pairing a cool surface with one warm pop (mango or dragonfruit) and one deep evergreen or glacier anchor, as a snow peak against evergreens.

Green is one biome of seven. The primary action is glacier blue, not green.

## Tokens

Each accent hue `H` has six tones. Pick by job, never by taste:

| Token | Use | Guarantee |
|---|---|---|
| `--H-solid` | A filled control or badge | `--H-on` text on it is at least 4.5:1 |
| `--H-on` | Text or icon on `--H-solid` | white, or dark ink for mango |
| `--H-ink` | Coloured text and links on a surface | at least 4.5:1 on `surf-0`, `surf-1`, `surf-2` |
| `--H-vivid` | Decoration only: gradients, glows, illustrations, large shapes | no text on it, no contrast promise |
| `--H-soft` | A tinted background for a chip, callout or row | `--H-soft-ink` text on it is at least 4.5:1 |
| `--H-soft-ink` | Text on `--H-soft` | see above |

`scripts/check_contrast.py` measures all of it, in light and in dark, and the unit tests run it. A new pair needs a new line in that script.

### Surfaces and ink
`--surf-0` page, `--surf-1` card, `--surf-2` sand band or sunken area, `--surf-3` and `--surf-4` mist and pressed states, `--line` hairline, `--line-strong` input border (3:1). `--ink-1` text, `--ink-2` secondary text, `--ink-3` captions (all 4.5:1 on every surface), `--ink-inverse` text on a dark fill.

### Roles
- Status: `--ok-*` (jungle), `--info-*` (glacier), `--warn-*` (mango), `--danger-*` (berry), each with `solid`, `on`, `ink`, `soft`, `soft-ink`. Status is never colour alone: pair it with a word or an icon.
- Connector domains: `--cat-business-*`, `-data`, `-finance`, `-home`, `-infrastructure`, `-knowledge`, `-media`, `-security`, `-world`.
- Project groups: `--grp-platform-*`, `--grp-interfaces-*`, `--grp-foundations-*`.
- Data series, in order, colour-vision friendly and 3:1 on cards: `--series-1` to `--series-7`.

### Gradients
`--grad-ocean` (glacier to lagoon, white text allowed), `--grad-canopy` (jungle to lagoon, white text allowed), `--grad-fruit` (mango, dragonfruit, passionfruit; decoration only), `--grad-alpine` and `--grad-sand` (page bands), `--aurora` (the hero mesh: four soft radial pools of glacier, lagoon, mango and dragonfruit).

### Elevation, radius, space, type
- Elevation: `--elev-1` to `--elev-4`, tinted with the theme (`--shadow-rgb`), and `--elev-glow` for focus and hover.
- Radius: `--r-xs` 6, `--r-sm` 10, `--r-md` 14, `--r-lg` 20, `--r-xl` 28, `--r-pill`.
- Space: `--s-1` to `--s-10` (4, 8, 12, 16, 24, 32, 48, 64, 96, 128 px), `--gap` and `--section` fluid.
- Type: `--t-xs` to `--t-display`, fluid between phone and ultrawide. Line height `--lh-tight`, `--lh-snug`, `--lh-body`. Weights `--w-regular` to `--w-black`.

### One content-width system
`--w-content` is 1200 px, 1480 from 1600 px, 1760 from 2200 px and 2120 from 3000 px. `--content` is that width minus the `--gutter` on each side. The header, every page body and the tab bar use the same value, so edges line up on every tab. Prose never exceeds `--w-prose`. Wide screens get more columns, not wider lines.

### Motion
Durations `--dur-instant` 90, `--dur-fast` 160, `--dur-base` 260, `--dur-slow` 480, `--dur-draw` 900, `--dur-scene` 1400 ms. Easings `--ease-out` (arrivals), `--ease-in-out` (moves), `--ease-spring` (small playful pops), `--ease-draw` (paths). `--stagger` is the delay between siblings, capped at `--stagger-max` steps. Under `prefers-reduced-motion` every duration collapses to nothing and the reveal distance to zero.

## The shell
One header on every tab, Canopy included: the same height (`--sx-height`), the same content width, tab bar and search in the same place. Tabs change with a view transition (cross-fade and slide of the content under a fixed header). There is no footer. See `shell-v2.css`.

## The motion library
Pages never animate by hand. They mark elements and call the small API in `motion.js`; the implementation behind it can change.

| Mark or call | Effect |
|---|---|
| `data-motion="reveal"` / `motion.reveal(el)` | fade and rise in when scrolled into view; children of `data-motion="stagger"` arrive one after another |
| `data-motion="draw"` / `motion.draw(path)` | an SVG path draws itself on, like "An example, drawn live" |
| `data-motion="count"` with `data-to` / `motion.count(el)` | a number counts up |
| `motion.transition(fn)` | runs a DOM change inside a view transition when the browser has one |
| `.lift`, `.press`, `.glow` | hover and focus micro-interactions in CSS |

Without scripts everything is visible. With reduced motion everything is at its final state at once. Elements keep their size before and after, so nothing shifts.

## Rules for page authors
1. Colour only through tokens. No hex in page CSS.
2. Text on a coloured fill uses that hue's `-on`. Coloured text uses `-ink`. Tints use `-soft` with `-soft-ink`.
3. One accent per component; let neutrals carry the rest. A page should show at least three hues, never one.
4. Never rely on colour alone for meaning.
5. Use `--content` for width and the grid, not a private `max-width`.
