# Design tokens seam

Provider: overstory OVERSTORY-DESIGN-R015.7
Consumer: knuckles-team.github.io SITE-FRONT-R032
Consumer: knuckles-team.github.io SITE-FRONT-R033

## Wire shape

- The provider publishes the package `@knuckles-team/arbora-design-tokens` with a CSS file of custom properties: seven accent hue families with six tones each, surface and ink ramps, seven series colours and the feature-motion scale, each with a light and a dark value.
- Until a package version carrying them is published and pinned in `scripts/site-tokens.lock.json`, `site/assets/tokens-v2.css` holds the same names and values as a staging copy. After the pin moves, the hue values leave this repository and only the role mapping stays.

## Refusal codes

- `TOKENS_REFUSED`: the pinned package is not an exact version, or its bytes do not match the pinned integrity. The build keeps the previous tokens and fails.

## Authoritative types

The token source file in the provider repository is the only definition of the names and values. This repository holds no copy of the source.

## Test vectors

`tests/test_design_tokens.py::test_every_declared_pair_meets_aa_in_light_and_dark` checks that every text and background pair built from these tokens meets WCAG AA in both themes.
