# owned-count-and-roll-comparison — feature: owned count and roll comparison for each item read

- **Status:** open
- **Kind:** feature
- **Tags:** design
- **Impact:** development
- **Reach:** objective
- **Anchor:** ae542e7 2026-12-15
- **Paths:** src/deckard
- **Verify:** python -c "import pathlib,sys; sys.exit(pathlib.Path('src/deckard/owned.py').exists())"
- **Expect:** zero

## Observation

For each newly read item: whether the account already holds it (same name and base), how many, where, and whether its variable rolls beat the copies owned, using the d2data roll ranges (perfect-roll share). Shown on the live companion page.

## Cost

TODO: what this breaks or wastes.
