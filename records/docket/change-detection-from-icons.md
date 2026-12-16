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

The user asked (2026-12-15) for the outcome: when an item is added to a tab, the loop notices it
against the last view of that tab and the portal says "scan that one". Cell occupancy alone finds
an item put into empty cells. Icons are needed only for an item that replaces another in the same
cells, or that moves into cells another item has just left. Two items with the same art (two of
one unique) stay indistinguishable without a hover.

The user asked again (2026-12-16) for changes found by differences in art where the cell pattern
stays the same: a full inventory or stash page reorganized, or one item swapped for a different
one of the same shape. Today the loop notices only cells that change between empty and occupied
(records/decisions.md, "A changed cell is seen with nothing hovered"), so either case keeps the
old reads until each item is hovered again.

## Cost

TODO: what this breaks or wastes.
