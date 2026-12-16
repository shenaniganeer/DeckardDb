# levelling-build-guide — feature: detect level-ups and guide stat and skill point allocation from a chosen build

- **Status:** open
- **Kind:** feature
- **Tags:** design
- **Impact:** development
- **Reach:** objective
- **Anchor:** 0cfbe02 2026-12-15
- **Paths:** src/deckard
- **Verify:** python -c "import pathlib,sys; sys.exit(pathlib.Path('src/deckard/builds.py').exists())"
- **Expect:** zero

## Observation

Notice a level-up: the level read from the character sheet rises, or the game's new-stats and new-skills buttons appear on the HUD. The user picks a build guide for the character, kept as a user-edited data file per build: the stat targets (strength for gear, dexterity for block, the rest in vitality, or whatever the guide says) and the skill point order by level. At each level-up the companion page says where this level's stat and skill points go, checked against the character's current stats and the gear's requirements. Reading allocated skill points needs the skill trees, which the first-version plan leaves for the next version.

## Cost

TODO: what this breaks or wastes.
