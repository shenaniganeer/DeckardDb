# Plan: read the skill trees and the mercenary screen

Docket entry: skill-trees-and-mercenary-screen. The capture loop reads item tooltips, the
character sheet, the stash and the inventory; the chat cannot answer build or mercenary questions
because the character's skill points and the mercenary's level and gear are never read. The tree
gives each skill's level, and its hard points are deduced from the level and the stored items
(records/decisions.md, "The skill tree's number is the skill's level, and hard points are deduced
from it").

## Assumptions

- The skill tree's frame and tab buttons are drawn alike for every class, so one panel variant
  detects it, and the lit tab button tells which tab is shown. Phase 2 tests this on the samples;
  if the frames differ per class, each class becomes its own variant and needs its own sample.
- A skill's place in the tree is its `SkillPage`, `SkillRow` and `SkillColumn` in the vendored
  `skilldesc` table; all eight classes have 30 placed skills there.
- The number under a skill icon is its level, items' `+skills` included; a skill at level 0
  shows no number. Phase 2's samples test this: a tree on a character wearing `+skills` must show
  numbers above its hard points. If the number is the hard points instead, phase 3 stores it as
  such and the ruling goes back to the user.
- The mercenary's items are read by the same tooltip reader as the character's.

## Phases

### 1. Store the class, skills and mercenary

- **Status:** done
- **Intent:** `deckard.skills.tree(cls)` places each class's skills by tab, row and column from
  `skilldesc`, and the store keeps each character's class and level (from the sheet the loop
  already reads), its skills' hard points, and its mercenary's name, kind, level and items
  (`container = 'mercenary'`, keyed by slot), all printed in the state file and the digest.
- **Files:** src/deckard/skills.py, src/deckard/store.py, src/deckard/capture.py,
  src/deckard/digest.py, tests/test_skills.py, tests/test_store.py.
- **Check:** `uv run pytest tests/test_skills.py tests/test_store.py` passes: `tree` places all
  30 skills of every class with no two in one cell, and stored characters, skills and mercenaries
  come back from the store and appear in the state file and the digest.

### 2. Capture samples live, and name the two screens

- **Status:** blocked by a live capture with the user in game
- **Intent:** with the user opening each screen in game, `deckard-snap` saves the skill tree on
  each tab (and one tab of a second class) and the mercenary screen bare, with an item hovered and
  with an empty slot; `deckard.panels` then names the skill tree with its lit tab and the
  mercenary screen, from new variants in `panels.npz` whose rebuild command docs/panels.md gives.
- **Files:** src/deckard/panels.py, src/deckard/data/panels.npz, docs/panels.md,
  tests/test_panels.py.
- **Check:** `uv run pytest tests/test_panels.py` passes, and `deckard-panels show` names the
  panel and tab on each new sample.

### 3. Levels from the tree, hard points from the items

- **Status:** blocked by phase 2
- **Intent:** the loop reads each skill icon's number in the tree's boxes (`grids.toml`) and
  stores a tab's levels once every icon is seen (the store's `skill.hard` column becomes `level`),
  and `deckard.skills.hard_points` subtracts the `+skills` lines of the character's stored items,
  failing with the item's name while one is unread.
- **Files:** src/deckard/skills.py, src/deckard/store.py, src/deckard/capture.py,
  src/deckard/data/grids.toml, docs/skills.md, tests/test_skills.py, tests/test_store.py,
  tests/test_capture.py.
- **Check:** `uv run pytest tests/test_skills.py tests/test_store.py tests/test_capture.py`
  passes, reading every sample tab's levels as the expected file gives them and deducing hard
  points on a hand-built store.

### 4. The mercenary screen

- **Status:** blocked by phase 2
- **Intent:** the loop reads the mercenary's name, kind and level as it reads the character
  sheet, and stores each hovered equipment slot's item under the mercenary, judging empty slots
  by their placeholder art as for the character.
- **Files:** src/deckard/capture.py, src/deckard/sheet.py, src/deckard/data/grids.toml,
  tests/test_capture.py.
- **Check:** `uv run pytest tests/test_capture.py` passes on the mercenary samples.

### 5. Docs and close

- **Status:** open
- **Intent:** docs/skills.md and docs/capture.md describe the two readers, and the plan is
  deleted with the entry closed.
- **Check:** `turbine run docket.cli sweep --id skill-trees-and-mercenary-screen --confirm` reads
  GONE.
