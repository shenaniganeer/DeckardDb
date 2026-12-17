# Skills, characters and mercenaries

## The skill tree

`src/deckard/skills.py` places each class's 30 tree skills by tab, row and column from the
vendored `skilldesc` table (`SkillPage`, `SkillRow`, `SkillColumn`), named by the game strings.
A tab's name is the game's skill category; `skilldesc` numbers its pages the other way round, so
page 3 is category 1. `uv run deckard-skills <class>` prints a class's tree.

The tree prints beside each icon the skill's level with every item bonus counted, in blue when
items raise it; a skill with no hard points shows an empty box whatever the +skills. The level is
stored as printed, and hard points are worked out from it (records/decisions.md, "A skill's level
is read from the tree; its hard points are the level less the items' +skills").

## What the store keeps

Besides the items (docs/capture.md), the store keeps, per account, realm and character:

- **sheet**: the class and level the character sheet last showed; the capture loop records them
  each time it reads the sheet.
- **skill**: the level of each skill on a fully read skill tree tab; a skill with an empty box
  is not stored.
- **mercenary**: the mercenary's name, kind and level. Its items are stored like the
  character's, under container `mercenary`, keyed by slot.

The state file lists each under its own heading after the items, and the agent digest writes
them after the character's name (wording in `src/deckard/data/digest.toml`).
