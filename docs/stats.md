# Advanced stats

`src/deckard/stats.py` totals a character's advanced stats; `uv run deckard-stats <character>`
prints them for weapon sets I and II.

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

The totals fail, naming every item, for an item read before records kept their stat lines, an
unidentified item, a line no game string writes, a line whose string several figures share, a
set bonus that rolls a range or grows with level, and the one set piece whose bonuses depend on
which other pieces are worn (Civerb's Ward).
