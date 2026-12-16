# frameless-tooltip-pass-speed — Feature: bring the frameless tooltip pass from about 1 s to 0.5 s per frame

- **Status:** open
- **Kind:** feature
- **Tags:** design
- **Impact:** development
- **Reach:** objective
- **Anchor:** 2bcbf9a 2026-12-15
- **Paths:** src/deckard/tooltip.py
- **Verify:** uv run python scripts/frameless_speed.py
- **Expect:** zero

## Observation

src/deckard/tooltip.py finds frameless tooltips by their darkening in 1.11 s per frame on average over the 44 sample screenshots; the armed capture loop grabs one frame per still panel, so this pass bounds how fast a hovered item is read.

## Cost

TODO: what this breaks or wastes.
