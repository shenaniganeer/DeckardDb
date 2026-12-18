# Advanced stats

`src/deckard/stats.py` totals a character's advanced stats; `uv run deckard-stats <character>
[--aura <name>]` prints them for weapon sets I and II.

## Totals from the items

The items counted are the equipped pieces, with only the hands of the weapon set (the store keeps
hands as `right hand I`, `left hand II`), and the charms in the inventory (base types that are
`char` in `itemtypes`). Each counts by its record's `stats`, the lines its tooltip printed
(docs/tooltip.md, "Identifying the item"), so a socket's contents and an ethereal bonus are
already in them.

A figure and the stats that add into it are listed in `src/deckard/data/stats.toml`. A line adds
into a figure when its game string is the `descstrpos` or `descstrneg` of one of the figure's
stats in `itemstatcost`, or the group string (`dgrpstrpos`) of several, as "All Resistances"
is for the four resistances. A line written with a negative string that differs from the
positive one prints the magnitude and counts negative. A per-level line counts at the number it
printed, which is its value at the level the character had when it was read. A line no figure
names is not counted.

Set bonuses come from the item tables, not the tooltip: a worn piece's `setitems` bonus `k`
(`aprop{k}a`, `aprop{k}b`) holds once `k + 1` pieces of its set are worn, a set's `PCode{n}`
bonuses once `n` are, and its `FCode` bonuses when every piece is.

## Hard skill points

`hard_skills` takes each skill level the skill tree printed (docs/skills.md) less the +skills of
the counted items: all skills and the class's skills (`charstats` `StrAllSkills`), its tab
(`StrSkillTab{i}` writes skill page `i`; its wording need not match the tab's name, as the
Barbarian's "Masteries" for Combat Masteries), and the single skill a line names. Several
string keys print one wording (`ModStre8o` and `StrSklTabItem7` both write "+%d to Poison and
Bone Skills"), so a line counts by its string's wording, not by one key. The weapon set is the one
that leaves every skill the tree shows at least one hard point (records/decisions.md, "Hard skill
points are deduced against the weapon set that fits the tree"); when both sets give the same
points, the swap carries no +skills that matter and the points are given for "I and II".

## Skill effects

`totals` adds to each weapon set's item totals the effects of the character's skills
(records/decisions.md, "Passive skills and item auras count in the totals, and a class aura only
when named"). A skill's level for a weapon set is its hard points plus that set's +skills; only
skills the tree shows count, each with at least one hard point.

- A skill flagged `passive` or `aura` in the skills table adds its `passivestat` effects, as
  Natural Resistance does, and a Paladin resist aura its passive maximum resistance.
- An aura an item grants ("Level 12 Fanaticism Aura When Equipped", string `ModitemAura`) adds
  its `aurastat` effects at the printed level; `--aura` names the class aura the character runs,
  at its level. One aura from two sources counts once, at the higher level.
- An aura counts only when it acts on the player: bit `0x10000` of its `aurafilter`, which every
  Paladin aura on allies has and none on enemies does. Conviction from an item changes nothing.
- An item's aura is looked up among the player classes' skills by its printed name; monster
  skills share some names (Resist Fire, Conviction).

Auras and passives fill "Skill attack speed" (`attackrate`) and "Skill run speed"
(`velocitypercent`), which the game keeps apart from the items' attack speed and run/walk
(records/decisions.md, "Skill attack speed and skill run speed are figures of their own").

A calc is worked out only for a stat a figure names. It takes integers, `+ - * /` (division
truncates toward zero), `lvl`, `parN` (the row's `ParamN`), `lnXY` (`parX + (lvl-1)*parY`),
`dmXY` (`parX + (parY-parX)*((110*lvl)//(lvl+6))//100`), `min`, `max` and `skill('Name'.blvl)`,
the named skill's hard points. Anything else is refused, naming the skill.

## Where the figures go

`every_character` works out each stored character's figures with no class aura, since none is
stored. The state file gives them under "Advanced stats" (one line per weapon set, non-zero
figures only) and "Hard skill points" (with the weapon set they fit), and the agent digest as the
`Hard`, `Adv1` and `Adv2` lines after the skill levels (codes in `src/deckard/data/digest.toml`).
A character whose figures fail gets the failure in their place: "cannot be worked out" in the
state file, `Adv!` in the digest. The state file is rewritten after every store change, so the
figures follow each item read.

## Failures

The totals fail, naming every item, for an item read before records kept their stat lines, an
unidentified item, a line no game string writes, a line whose string several figures share, a
set bonus that rolls a range or grows with level, and the one set piece whose bonuses depend on
which other pieces are worn (Civerb's Ward). The figures also fail for a character with no stored
character sheet or skill tree, a named aura it has no hard points in, an item aura no class skill prints, and a calc
outside the terms above.
