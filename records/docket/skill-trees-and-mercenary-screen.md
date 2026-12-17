# skill-trees-and-mercenary-screen — feature: read the skill trees (levels per tab, hard points less the items' +skills) and the mercenary screen

- **Status:** planned
- **Plan:** records/plans/skill-trees-and-mercenary-screen.md
- **Kind:** feature
- **Tags:** design
- **Impact:** development
- **Reach:** objective
- **Anchor:** fbcbe08 2026-12-16
- **Paths:** src/deckard/skills.py, src/deckard/capture.py, src/deckard/panels.py
- **Verify:** python -c "import pathlib,sys; sys.exit(not pathlib.Path('records/plans/skill-trees-and-mercenary-screen.md').exists())"
- **Expect:** zero

## Observation

The first version reads item tooltips, the character sheet, the stash and the inventory. Skill points and the mercenary's level and equipment are not read, so the chat cannot answer build or mercenary questions from the account's state.

## Cost

Questions about builds, breakpoints and mercenary gear are answered without the character's skills or the mercenary's items.
