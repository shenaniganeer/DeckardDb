# Plan: advanced stats and hard points

Docket entry: advanced-stats. The chat cannot answer build, breakpoint or gear-swap questions
because no character's totals are known, nor how the player spent their points. Totals add the
lines each tooltip prints (records/decisions.md, "An item record holds every stat line its
tooltip prints"); hard skill points come from the tree's levels (records/decisions.md, "The skill
tree's number is the skill's level, and hard points are deduced from it").

Rulings: records/decisions.md, "Passive skills and item auras count in the totals, and a class
aura only when named" and "Quest rewards are captured per character and the figures computed from
them". Hard skill points moved here from the skill trees plan (user, 2026-12-17).

## Assumptions

- Quest rewards are captured from the game's Quests panel, which shows the current difficulty's
  quests; each difficulty's rewards are known once the panel has been read in it. No sample of
  the panel exists yet.
- The player names a class aura for the figures on the command line (`--aura`); nothing stores
  it.

- The figures are worked out for each weapon set, I and II, since the store does not record which
  set is lit, and a gear-swap question wants both.
- Resistances are given before any difficulty penalty and after the Nightmare and Hell
  penalties (-40 and -100), since the store does not know the difficulty.
- Only always-on effects count: items, set bonuses, charms in the inventory, auras an item grants
  when equipped, and passive skills. Buffs cast in play (Battle Orders, Shout, Fade's timed
  resistances) do not.
- A stored record from before phase 1 lacks its full stat lines; the totals fail naming each such
  item, so it is hovered again, rather than its fixed stats being rebuilt from the item tables.
- The sheet's attribute numbers can be read by Windows' text recognition, as its name and level
  are; `samples/panels/sheet-necromancer.png` is the first test. Should it misread them, the
  numbers need digit templates and samples, and phase 5 stops for them.

## Phases

### 1. Every stat line in the item record

- **Status:** done
- **Intent:** `deckard.item.build` adds `stats` to the record, every blue stat line the tooltip
  prints with its game string key and numbers, fixed stats and socket contents included, and
  `defense`, the number the tooltip's Defense line prints. `rolls` and `review` are unchanged.
- **Files:** src/deckard/item.py, tests/test_item.py.
- **Check:** `uv run pytest tests/test_item.py` passes: on every sample transcript the record's
  `stats` holds each blue stat line of the tooltip once, and an armour's `defense` is the printed
  number.

### 2. Vendor the class table

- **Status:** done
- **Intent:** `charstats` joins the vendored d2data tables at the pinned commit, copied from that
  commit's `json/charstats.json`.
- **Files:** src/deckard/tables.py, src/deckard/data/d2data/charstats.json.
- **Check:** `source.json` still names commit 51e7826e, and `tables.table("charstats")` gives
  every class's starting attributes and per-level and per-point gains.

### 3. Totals from the items

- **Status:** done
- **Intent:** `deckard.stats.items(tabs, account, realm, character, weapon_set)` sums each stat
  over the equipped pieces (the hands of that weapon set only), the charms in the inventory, and
  the set bonuses the worn pieces earn (`setitems` partial bonuses by pieces worn, `sets` full
  bonus). A line's game string key names its stat through `itemstatcost`; a per-level line counts
  at the number it printed. It fails naming the item for a record with no `stats`, an
  unidentified item, or a line no string writes or several figures share (docs/stats.md). `uv run deckard-stats
  <character>` prints faster cast rate, faster hit recovery, attack speed, run/walk, magic and
  gold find, life and mana leech, crushing blow, deadly strike, open wounds, resistances, absorb
  and damage reduction, by weapon set.
- **Files:** src/deckard/stats.py, pyproject.toml, tests/test_stats.py.
- **Check:** `uv run pytest tests/test_stats.py` passes on a hand-built store: each figure, a
  set's partial and full bonuses, a per-level line, only the named weapon set's hands, and each
  of the three failures naming its item.

### 4. Class figures

- **Status:** blocked by phase 8's quest rewards for the life and resistance figures
- **Intent:** life, mana, stamina, defence and attack rating from the class's `charstats` row,
  the level, the attributes (phase 5), the quest rewards (phase 8) and the item totals: the
  tooltip's `defense` summed with the dexterity bonus and enhanced-defence lines; attack rating
  from the class's base, dexterity and the attack rating lines. A character whose quests are not
  captured fails, naming the difficulty.
- **Files:** src/deckard/stats.py, tests/test_stats.py.
- **Check:** `uv run pytest tests/test_stats.py` passes, and on the sample Necromancer, once its
  items and quests are captured, the figures equal the sheet's (life 1452, mana 640, stamina 626,
  defence 1667, attack rating 339).

### 5. Attributes from the sheet, and hard attribute points

- **Status:** blocked by a character sheet sample with a 9 in an attribute box: Windows' text
  recognition reads 2 of the 4 numbers on `sheet-necromancer.png` and 1 of 4 on
  `references/character.png` at 2x to 4x, so the numbers need digit templates, and the samples
  show only 0 to 8
- **Intent:** the sheet reader also reads strength, dexterity, vitality and energy, and the store
  keeps them with the class and level. `deckard.stats.hard_attributes` is each attribute less
  the items' bonuses and the class's starting value, failing as phase 3 does on an item it
  cannot count.
- **Files:** src/deckard/sheet.py, src/deckard/store.py, src/deckard/capture.py,
  src/deckard/stats.py, tests/test_sheet.py, tests/test_store.py, tests/test_stats.py.
- **Check:** `uv run pytest tests/test_sheet.py tests/test_store.py tests/test_stats.py` passes,
  reading 161, 58, 475 and 41 from `sheet-necromancer.png`.

### 6. Passive skills and item auras

- **Status:** done
- **Intent:** `data/stats.toml` gains "Skill attack speed" (`attackrate`) and "Skill run speed"
  (`velocitypercent`) (records/decisions.md, "Skill attack speed and skill run speed are figures
  of their own"), and the totals add: the `passivestat` effects of the character's skills flagged
  `passive` or `aura` in the skills table (Natural Resistance; a Paladin resist aura's passive
  maximum resistance), at their level for the weapon set (hard points from `hard_skills` plus the
  set's `item_skills`); the `aurastat` effects of auras items grant (`ModitemAura` lines: texts
  the aura, number its level); and a class aura's only when `--aura` names it. Only auras that act
  on the player count: in the skills table every Paladin aura on allies has bit 0x10000 of
  `aurafilter` (73731, 73729) and none on enemies does (42371, 42883, 303747, 59270, 4354). One
  aura from two sources counts once, at the higher level. The calc expressions take `lnXY`
  (parX + (lvl-1)*parY), `dmXY` (parX + (parY-parX)*((110*lvl)//(lvl+6))//100), `parN`, `lvl`,
  `min`, `max`, integer `+ - * /`, and `skill('Name'.blvl)` (hard points), through an AST walk
  that refuses anything else, naming the skill.
- **Files:** src/deckard/stats.py, src/deckard/data/stats.toml, docs/stats.md,
  tests/test_stats.py.
- **Check:** `uv run pytest tests/test_stats.py` passes: Natural Resistance at level 1 gives 12%
  and at level 20 67% to each resistance; Salvation at level 1 gives 60%; an item's level 1
  Fanaticism aura gives 14 skill attack speed and no item attack speed; Conviction from an item
  changes no figure.

### 7. Hard skill points

- **Status:** done
- **Intent:** `deckard.stats.hard_skills` is each stored skill level less the items' `+skills`
  (all skills, class, tab and single skill), failing as phase 3 does on an unread item.
- **Files:** src/deckard/stats.py, tests/test_stats.py.
- **Check:** `uv run pytest tests/test_stats.py` passes on a hand-built store with each kind of
  `+skills` line.

### 8. Quest rewards from the Quests panel

- **Status:** blocked by samples of the Quests panel in each difficulty, showing the Golden Bird
  and Prison of Ice quests done and not done
- **Intent:** `deckard.panels` names the Quests panel and its difficulty, the capture loop reads
  whether the Golden Bird and Prison of Ice quests are done, and the store keeps each
  character's rewards by difficulty.
- **Files:** src/deckard/panels.py, src/deckard/data/panels.npz, src/deckard/capture.py,
  src/deckard/store.py, docs/panels.md, tests/test_panels.py, tests/test_capture.py,
  tests/test_store.py.
- **Check:** `uv run pytest tests/test_panels.py tests/test_capture.py tests/test_store.py`
  passes, reading each sample's difficulty and the two quests as the expected file gives them.

### 9. The chat sees the figures

- **Status:** open
- **Intent:** the state file and the agent digest give each character's figures by weapon set
  and its hard skill points, as `deckard.stats.totals` gives them, and a character whose figures
  fail gives the failure in their place. Built ahead of phases 4, 5 and 8 (user, 2026-12-17);
  their figures join it as each lands.
- **Files:** src/deckard/store.py, src/deckard/digest.py, src/deckard/data/digest.toml,
  docs/stats.md, tests/test_store.py, tests/test_digest.py.
- **Check:** `uv run pytest tests/test_store.py tests/test_digest.py` passes: a stored character
  with items and a tree gives its figures and hard points, and one with an unread item gives the
  failure naming it.

### 10. Docs and close

- **Status:** blocked by phases 4, 5 and 8
- **Intent:** docs/stats.md describes the whole method; the plan is deleted and the entry closed.
- **Files:** docs/stats.md.
- **Check:** `turbine run docket.cli sweep --id advanced-stats --confirm` reads GONE.
