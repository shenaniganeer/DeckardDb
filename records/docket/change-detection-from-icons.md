# change-detection-from-icons — study: spotting added, moved and removed items from cell icons without hovering

- **Status:** open
- **Kind:** study
- **Tags:** design
- **Impact:** development
- **Reach:** objective
- **Anchor:** ae542e7 2026-12-15
- **Paths:** src/deckard/capture.py
- **Verify:** python -c "import pathlib,sys; sys.exit(pathlib.Path('src/deckard/icons.py').exists())"
- **Expect:** zero

## Observation

The loop drops an item only when a fully re-read tab lacks it, so re-checking a tab means hovering every item. Recording each item's icon when read, and matching each cell's icon on a later frame, could find added, moved and removed items from one picture of the character, personal stash or shared stash, leaving only new or changed items to hover.

## Cost

TODO: what this breaks or wastes.
