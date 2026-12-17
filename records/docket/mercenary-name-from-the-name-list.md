# mercenary-name-from-the-name-list — Feature: match a misread mercenary name against the game's fixed list of mercenary names, as the kind is matched, if OCR misreads a name the I-for-1 fix does not cover.

- **Status:** open
- **Kind:** feature
- **Tags:** design
- **Impact:** development
- **Reach:** output
- **Anchor:** fbc0399 2026-12-17
- **Paths:** 
- **Verify:** git grep -q MERC_NAMES -- src/deckard/sheet.py
- **Expect:** nonzero

## Observation

User, 2026-12-17: the game has a fixed list of mercenary names to best-match against if names are misread in future; today sheet._mercenary only turns a 1 into an I.

## Cost

TODO: what this breaks or wastes.
