# good-base-keep-or-drop — feature: good-base list and keep-or-drop verdict for picked-up items

- **Status:** open
- **Kind:** feature
- **Tags:** design
- **Impact:** development
- **Reach:** objective
- **Anchor:** ae542e7 2026-12-15
- **Paths:** src/deckard
- **Verify:** python -c "import pathlib,sys; sys.exit(pathlib.Path('src/deckard/data/good_bases.toml').exists())"
- **Expect:** zero

## Observation

A user-edited data file of good bases and socket combinations (base type, sockets, ethereal, enhanced defense, the runewords each suits). Each white, grey or socketed item read is compared with the list and with the bases already owned, giving a quick keep-or-drop verdict for something just picked up. The user plays single-player self-found.

## Cost

TODO: what this breaks or wastes.
