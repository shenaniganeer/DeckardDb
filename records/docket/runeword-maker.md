# runeword-maker — feature: what runewords can I make, and what is missing for a given one

- **Status:** open
- **Kind:** feature
- **Tags:** design
- **Impact:** development
- **Reach:** objective
- **Anchor:** ae542e7 2026-12-15
- **Paths:** src/deckard
- **Verify:** python -c "import pathlib,sys; sys.exit(pathlib.Path('src/deckard/runewords.py').exists())"
- **Expect:** zero

## Observation

From the runes tab counts and the socketed bases owned: runewords makeable now, and for a named runeword the runes and base missing, counting Horadric Cube rune upgrades. d2data's runes table gives each runeword's runes, base types and sockets; flag ladder-only runewords.

## Cost

TODO: what this breaks or wastes.
