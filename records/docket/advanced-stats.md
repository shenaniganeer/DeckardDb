# advanced-stats — feature: compute a character's advanced stats from class, level, gear, skills and attributes, and deduce hard points from the displayed values

- **Status:** open
- **Kind:** feature
- **Tags:** design
- **Impact:** development
- **Reach:** objective
- **Anchor:** fb5044f 2026-12-17
- **Paths:** src/deckard
- **Verify:** python -c "import pathlib,sys; sys.exit(pathlib.Path('src/deckard/stats.py').exists())"
- **Expect:** zero

## Observation

Compute the figures the game's Advanced Stats panel gives (faster cast rate, faster hit recovery, attack speed, run/walk, magic and gold find, life and mana leech, crushing blow, deadly strike, open wounds, resistances, absorb and reduction, life, mana, defence and attack rating) from the character's class and level, its equipped items and inventory charms, its skills (passives and auras that change these figures) and its attribute allocations. Work the other way where the screen shows a net figure: hard skill points are a skill's displayed level less the items' +skills (all skills, class, tab and single-skill), and hard attribute points are a displayed attribute less the items' bonuses, so the player need not tell the app how they spent their points. Needs, beyond what is stored now: each item's fixed stats (uniqueitems, setitems and runes tables, or the tooltip's full lines), set bonuses for the worn pieces, what is in each socket, the class's base stats and per-point gains (d2data charstats, not yet vendored), and the skill levels from the skill-trees entry. The deduction must fail loudly where an item is unread or a socket's contents are unknown, rather than attribute the gap to hard points.

## Cost

Build, breakpoint and gear-swap questions are answered without the character's totals, and the player's own point allocation is not known.
