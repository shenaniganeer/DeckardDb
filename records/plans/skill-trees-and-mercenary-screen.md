# Plan: read the skill trees and the mercenary screen

Docket entry: skill-trees-and-mercenary-screen. The capture loop reads item tooltips, the
character sheet, the stash and the inventory; the chat cannot answer build or mercenary questions
because the character's skills and the mercenary's level and gear are never read. The tree's
number is a skill's level with item bonuses; hard points are deduced from it
(records/decisions.md, "The skill tree's number is the skill's level, and hard points are deduced
from it"). Samples: `samples/panels/skills-*.png` and `samples/panels/mercenary*.png`, one
Necromancer.

## Assumptions

- The skill tree's frame is drawn alike for every class, so one panel variant detects it, and the
  lit tab button tells which tab is shown. The samples hold one class only; a second class that
  the variant misses needs a sample of its own.
- A skill's place in the tree is its `SkillPage`, `SkillRow` and `SkillColumn` in the vendored
  `skilldesc` table; all eight classes have 30 placed skills there.
- The mercenary's items are read by the same tooltip reader as the character's.

## Phases

### 1. Store the class, skills and mercenary

- **Status:** done
- **Intent:** `deckard.skills.tree(cls)` places each class's skills by tab, row and column from
  `skilldesc`, and the store keeps each character's class and level (from the sheet the loop
  already reads), its skill levels, and its mercenary's name, kind, level and items
  (`container = 'mercenary'`, keyed by slot), all printed in the state file and the digest.
- **Files:** src/deckard/skills.py, src/deckard/store.py, src/deckard/capture.py,
  src/deckard/digest.py, tests/test_skills.py, tests/test_store.py.
- **Check:** `uv run pytest tests/test_skills.py tests/test_store.py` passes: `tree` places all
  30 skills of every class with no two in one cell, and stored characters, skills and mercenaries
  come back from the store and appear in the state file and the digest.

### 2. Name the skill tree and the mercenary screen

- **Status:** done
- **Intent:** `deckard.panels` names the skill tree with its lit tab and the mercenary screen,
  from new variants in `panels.npz` whose rebuild command docs/panels.md gives.
- **Files:** src/deckard/panels.py, src/deckard/data/panels.npz, docs/panels.md,
  tests/test_panels.py.
- **Check:** `uv run pytest tests/test_panels.py` passes, and `deckard-panels show` names the
  panel and tab on each new sample.

### 3. Levels from the tree

- **Status:** done
- **Intent:** the loop reads each skill icon's number in the tree's boxes (`grids.toml`) with
  digit templates learnt from the samples, and stores a tab's levels once every box is seen.
- **Files:** src/deckard/skills.py, src/deckard/capture.py, src/deckard/data/grids.toml,
  docs/skills.md, tests/test_skills.py, tests/test_capture.py.
- **Check:** `uv run pytest tests/test_skills.py tests/test_capture.py` passes, reading every
  sample tab's levels as the expected file gives them.

### 3b. Hard points from the items

- **Status:** done
- **Intent:** `deckard.skills.hard_points` subtracts the `+skills` lines of the character's
  stored items from each stored level, failing with the item's name while one is unread.
- **Files:** src/deckard/skills.py, docs/skills.md, tests/test_skills.py.
- **Check:** `uv run pytest tests/test_skills.py` passes, deducing hard points on a hand-built
  store.

### 3c. White numbers

- **Status:** blocked by a skill tree sample whose numbers are white (a character wearing no
  `+skills` item)
- **Intent:** `skills.read` reads white numbers as it reads blue ones (records/decisions.md, "A
  skill tree number may be white"), from templates learnt on that sample.
- **Files:** src/deckard/skills.py, src/deckard/data/skill_digits.npz, docs/skills.md,
  tests/test_skills.py.
- **Check:** `uv run pytest tests/test_skills.py` passes with the white sample in
  samples/expected/skills.json.

### 4. The mercenary screen

- **Status:** done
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
