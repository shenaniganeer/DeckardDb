# loot-filter-construction — feature: loot filter built from the good-base list, the grail and what the account owns

- **Status:** open
- **Kind:** feature
- **Tags:** design
- **Impact:** development
- **Reach:** objective
- **Anchor:** 07a25a6 2026-12-15
- **Paths:** src/deckard
- **Verify:** python -c "import pathlib,sys; sys.exit(pathlib.Path('src/deckard/lootfilter.py').exists())"
- **Expect:** zero

## Observation

Build a loot filter from what the store knows: the good-base list (good-base-keep-or-drop), grail items not yet found (grail-tracker), runes and gems the account is short of, and what the character can use. The filter format is open: whichever filter the game, or a tool the user runs with it, accepts. The user plays self-found, so value means use to the account, not trade price.

## Cost

TODO: what this breaks or wastes.
