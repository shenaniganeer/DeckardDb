# Skills, characters and mercenaries

## The skill tree

`src/deckard/skills.py` places each class's 30 tree skills by tab, row and column from the
vendored `skilldesc` table (`SkillPage`, `SkillRow`, `SkillColumn`), named by the game strings.
A tab's name is the game's skill category; `skilldesc` numbers its pages the other way round, so
page 3 is category 1. `uv run deckard-skills <class>` prints a class's tree.

The number under a skill icon is the skill's level, items' `+skills` included; its hard points
are that level less the `+skills` of the character's stored items, never read from its tooltip
(records/decisions.md, "The skill tree's number is the skill's level, and hard points are
deduced from it").

## What the store keeps

Besides the items (docs/capture.md), the store keeps, per account, realm and character:

- **sheet**: the class and level the character sheet last showed; the capture loop records them
  each time it reads the sheet.
- **skill**: the hard points of each skill on a fully read skill tree tab; a skill with none is
  not stored.
- **mercenary**: the mercenary's name, kind and level. Its items are stored like the
  character's, under container `mercenary`, keyed by slot.

The state file lists each under its own heading after the items, and the agent digest writes
them after the character's name (wording in `src/deckard/data/digest.toml`).
