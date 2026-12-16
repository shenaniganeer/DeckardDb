# speed-breakpoints — feature: FCR, FHR and IAS breakpoints per class against the character's gear

- **Status:** open
- **Kind:** feature
- **Tags:** design
- **Impact:** development
- **Reach:** objective
- **Anchor:** ae542e7 2026-12-15
- **Paths:** src/deckard
- **Verify:** python -c "import pathlib,sys; sys.exit(pathlib.Path('src/deckard/breakpoints.py').exists())"
- **Expect:** zero

## Observation

The breakpoint tables for faster cast rate, faster hit recovery and attack speed per class (and weapon type for attack speed), compared with the totals from the character's equipped items, showing the current and next breakpoint. The user asked for this.

## Cost

TODO: what this breaks or wastes.
