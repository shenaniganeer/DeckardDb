# Skills, characters and mercenaries

## The skill tree

`src/deckard/skills.py` places each class's 30 tree skills by tab, row and column from the
vendored `skilldesc` table (`SkillPage`, `SkillRow`, `SkillColumn`), named by the game strings.
A tab's name is the game's skill category; `skilldesc` numbers its pages the other way round, so
page 3 is category 1. `uv run deckard-skills <class>` prints a class's tree.

The tree prints beside each icon the skill's level with every item bonus counted, in blue when
items raise it; a skill with no hard points shows an empty box whatever the +skills. The level is
stored as printed, and hard points are deduced from it (records/decisions.md, "The skill tree's
number is the skill's level, and hard points are deduced from it").

### Reading the numbers

Windows' text recognition reads almost none of the numbers, so `skills.read` matches them against
digit templates (`data/skill_digits.npz`). Each number is centred in a box beside its icon, whose
place by row and column is the `[skill_tree]` table of `data/grids.toml`. A digit is a run of
blue pixels between blank columns; it matches the template it differs from least, within `MISS`.
A box with no blue is level 0, and one with white ink instead raises: every sample number is
blue, and no template exists for another colour.

The templates are learnt from the samples whose levels were checked by eye,
`samples/expected/skills.json` (`{sample: {"row,column": level}}`, empty boxes left out):

    uv run deckard-skills --build samples/expected/skills.json samples/panels
    uv run deckard-skills --show samples/panels/skills-cold-spells.png

### Which tab is shown

`deckard.panels` gives the lit tab's place on screen, 0 at the left. The leftmost tab holds
`skilldesc` page 3 for every class sampled (Necromancer, Paladin, Sorceress, Warlock), so
`skills.shown(cls, index)` takes page 3 less the index. The Warlock's tab labels run the other
way: its leftmost tab reads Chaos on screen, while `tab_name` names page 3 Demon.

The capture loop reads the shown tab while the character's class is stored from its sheet, keeps
each box's level once seen clear of tooltips, and stores the tab once all 18 boxes are seen. A
level in a box where the class has no skill raises: the tree shown is another character's.

### Hard points

`skills.hard_points` takes each stored level less the `+skills` of the items
`skills.bonus_items` picks (records/decisions.md, "Hard points subtract worn gear in the active
weapon set and inventory charms"). A line counts toward a skill when it is `+N to All Skills`,
`+N to <class> Skill Levels`, `+N to <tab> Skills (<class> Only)` for the skill's tab, or
`+N to <skill> (<class> Only)`. A tab line's words differ from the tab's name ("Cold Skills" for
Cold Spells), so it names the class's tab sharing the most words. Skills granted to other classes
(`+N to Teleport` with no class) are not counted. An unidentified item, or a skill left below 1,
raises.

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
