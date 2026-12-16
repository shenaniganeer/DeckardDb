# stash-cleanup — feature: stash cleanup suggestions and stale-tab warnings

- **Status:** open
- **Kind:** feature
- **Tags:** design
- **Impact:** development
- **Reach:** objective
- **Anchor:** ae542e7 2026-12-15
- **Paths:** src/deckard
- **Verify:** python -c "import pathlib,sys; sys.exit(pathlib.Path('src/deckard/cleanup.py').exists())"
- **Expect:** zero

## Observation

List duplicates, items no build, base list or runeword wants, and sets one piece short; warn when a tab has not been re-read in a long while, so the item list does not silently go stale.

## Cost

TODO: what this breaks or wastes.
