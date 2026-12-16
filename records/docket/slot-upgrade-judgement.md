# slot-upgrade-judgement — study: judging whether an item is an upgrade over what a character wears

- **Status:** open
- **Kind:** study
- **Tags:** design
- **Impact:** development
- **Reach:** objective
- **Anchor:** ae542e7 2026-12-15
- **Paths:** src/deckard
- **Verify:** python -c "import pathlib,sys; sys.exit(pathlib.Path('docs/upgrades.md').exists())"
- **Expect:** zero

## Observation

Whether a read item beats the equipped item in its slot depends on the build and its goals, so scoring needs rulings first: per-class stat weights, breakpoints, resistances. The study proposes a scoring the user rules on.

## Cost

TODO: what this breaks or wastes.
