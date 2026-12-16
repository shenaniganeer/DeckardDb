# ground-item-scan — feature: scan items on the ground and flag valuable ones by label colour and base name

- **Status:** open
- **Kind:** feature
- **Tags:** design
- **Impact:** development
- **Reach:** objective
- **Anchor:** 07a25a6 2026-12-15
- **Paths:** src/deckard
- **Verify:** python -c "import pathlib,sys; sys.exit(pathlib.Path('src/deckard/ground.py').exists())"
- **Expect:** zero

## Observation

While armed, read the item name labels the game draws over dropped items (the show-items key) without hovering: the label colour gives the quality (white, grey, blue, yellow, green, gold, orange) and the text gives the base or the rune. Flag the ones worth picking up against the good-base list, the grail and what the account is short of, on the companion page. The labels are short single lines in the game's font, so the tooltip glyph reader may serve; overlapping labels and labels over bright ground are the likely hard cases.

## Cost

TODO: what this breaks or wastes.
