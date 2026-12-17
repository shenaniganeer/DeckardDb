# Finding item tooltips

`src/deckard/tooltip.py` finds a tooltip's box in a frame in two passes. The rulings it follows are
in `records/decisions.md` ("Tooltips with no frame are found by their darkening").

## Framed tooltips

A framed tooltip has a one-pixel neutral grey border, (99, 99, 99) on every sample, and one grey
divider row above the click hints. A side and the bottom border meeting at a corner fix the box.
The game draws the frame and the click hints inconsistently and independently of each other: the
same item can show either way.

## Frameless tooltips

A tooltip scales the brightness of everything under it by 0.47 in every channel, with no offset.

1. **Candidate sides.** A pixel pair across a line is an edge match when inside/outside brightness
   lies in 0.36-0.60, and a contradiction at 0.80 or more. A line holding a long enough run of
   matches is a candidate side. Boxes are assembled from left, right, top and bottom lines, and
   each side needs enough matches along its own span.
2. **The reference.** A screenshot of the same panel with no tooltip (`samples/references`,
   pixel-aligned with the samples) is the one the frame matches most among those showing the left
   panel and stash tab `deckard.panels` detects on the frame (a reference's file stem names them:
   `stash-<tab>`, `character...`, `cube`, `inventory`); a panel or tab the frame cannot name rules
   nothing out, and no reference fitting is an error. Chosen by look alone, the Cube's reference
   won on some shared stash frames and gave false boxes. Against it, a pixel is
   darkened (frame/reference 0.36-0.60) or unchanged (within 6%). A box is kept when its interior
   is darkened and, on each side, the strip just inside is darkened and the strip just outside
   unchanged. This check rejects the stash grid and the slot boxes, which the adjacent-pixel
   test alone accepts.
3. **Top or bottom on a slot border.** A tooltip's bottom usually lies on the hovered item's
   slot border, where the panel art changes at the same line and adjacent pixels say nothing; so
   may a top over the stash grid. A row where the darkened art in the reference comparison rises
   threefold is a candidate top, and one where it falls threefold a candidate bottom, beside the
   edge lines; a top or bottom passes on the reference strips alone when both strips hold enough
   comparable art.
   **A side on the panel's dark border or over the game world** (a tooltip pushed against the
   screen edge) has too few usable adjacent pixels, and the moving world outside it matches the
   reference only in part. When the opposite side passes on its edges within 4 px of the
   screen's edge, the far side passes where the darkened share of comparable art is high just
   inside and low just outside. Anywhere else this test admits slot borders as sides.
4. **Placement.** Each side moves, by a few pixels at most, to the last darkened line in the
   reference comparison. The box is the outermost darkened pixel on each side.

Slot interiors are not comparable to the reference. Empty slots are black, the blue or red behind
an item is the game's usable/unusable tint, and equipment slots in the reference show ghost icons.
The comparison relies on the fixed art around them, except for the red tint: it is fixed
(`RED_CELL`) and bright enough to compare, so a red pixel (green and blue at most 0.4 of its red),
darkened or not, is compared to it. A character who can use none of a stash's items (a mule) shows
a grid of red cells, and a tooltip over that grid has no other comparable art.

A frameless box that overlaps a framed one is the same tooltip, and only the framed one is kept.

## Around the hovered item

The capture loop looks for a tooltip only around the hovered items (`tooltip.near`; ruling in
`records/decisions.md`, "The tooltip is looked for only around the hovered item"). The game places
a tooltip spanning its item's centre column, in one of three places:

- **below**: its top within 8 px inside or 6 px outside the item's bottom;
- **above**: its bottom likewise at the item's top;
- **pushed**: its bottom at the screen's bottom edge and its top above the item's bottom, when it
  fits neither below nor above (belts, gloves and tall items low in the stash).

For each place in turn, the 21 rows out from the item's edge are probed against the reference.
The tooltip's near side lies among them, and the rows inside that side hold no text. A row
counts when it reads darkened around the item's centre column. Over stash cells holding items,
only the cell borders give evidence, so a single row can carry it. A walk outward 48 px at a
time along the counted rows stops at the first stretch where unchanged art outweighs darkened
three to one. Art the reference cannot compare is walked over, and matches it by chance in a few
pixels. The window is those columns
plus 64 px, over the rows on the tooltip's side of the item (every row for a pushed one). The
framed search runs over the window's rows at full width, since a framed tooltip's darkening can
fall short of its frame, and the frameless search inside the window. Screen-edge tests use the
frame's edges. A box is kept only when it sits as the window's place says, since a window cuts a
tooltip placed otherwise. A find takes ~0.1-0.2 s, a pushed tooltip up to ~0.8 s, where the
whole frame took ~1.4 s.

When neither search finds a box and one side lies against the screen's edge, the far side may lie
over art the reference cannot compare, such as equipped items (sample shot-50). `_centred` takes
the top and bottom edges along the 100 px beside the near side, reads the body lines' glyphs in
the rows between, and places the far side as far out from the widest line's ink as the near side
is: the game centres the text, within -2 to 5 px on every sample (ruling in
`records/decisions.md`, "A tooltip pushed against the screen edge has its far side placed by
centring its text"). This costs a glyph read per candidate box, ~1-2 s.

# Reading a tooltip

`src/deckard/parser.py` reads a tooltip's box into coloured lines by matching the game font's
glyphs, learned from the checked transcripts in `samples/expected/transcripts.json`. The rulings
it follows are in `records/decisions.md` ("Tooltips are read by matching the game font's glyphs").
General OCR misreads this font: it splits the small capitals, reads the crossed O as Ø and the 1
as I, and drops whole numbers.

## Layout

- **Colours.** Text is drawn in eight exact colours (`TEXT` in the module) and the click hints in
  a ninth, (209, 209, 209). A pixel within 10 of one, per channel, is ink. The item art and the
  panel showing through a tooltip rarely match exactly, so the colour mask removes them, except
  for grey (150, 150, 150), which art often matches.
- **Lines.** Body lines lie on a 36 px pitch from the box top, with ink in rows 16-35 of each band.
  The body ends 16 px below its last band at the hint divider, or 15 px at the frame. Hints lie on
  the same pitch from the divider. A frameless box is found with no divider; when its height is
  lines plus both feet (32 px), the divider is placed above the most trailing lines, on the hint
  pitch, whose ink is mostly hint grey. A box that does not fit this layout raises.

## Matching

A glyph is a bitmap of ink, the line window's height by the glyph's width. The game places text at
fractions of a pixel, so one character has several bitmaps.

A line is read left to right by dynamic programming over its columns. Skipping a column costs its
ink. Placing a glyph costs its mismatched pixels plus a fixed cost per glyph, and the reading with
the least total cost is kept. A gap of 15 px or more between glyphs is a word space; gaps within a
word are narrower. A glyph's colour is the most common colour of its ink, and consecutive glyphs of
one colour form a span.

Two rules remove art read as text:
- Grey glyphs are dropped from a line that holds any other colour. Grey text in the samples
  always fills a whole line, an item's base name.
- A word made only of `.`, `,` and `'` is dropped at either end of a line.

## Learning the glyphs

`uv run deckard-glyphs <samples>` writes `src/deckard/data/glyphs.npz`. It learns in two passes:
1. It cuts glyphs from lines whose empty columns split them into exactly one piece per character.
2. It reads every line with those glyphs and adds the placed glyphs of each line read exactly.

`tests/test_parser.py` checks that the file is current and that every sample tooltip reads as
transcribed. `uv run deckard-glyphs <samples> --holdout` reads each screenshot with glyphs learned
from the others and lists the lines it misreads. Its misses are characters that appear in only
one or two screenshots, which is why a new sample showing a rare character is worth adding.

# Matching lines to game strings

`src/deckard/lines.py` finds the game string behind a line's text in the vendored d2data string
table (`src/deckard/tables.py`, `allstrings-eng`; the smaller `localestrings-eng` lacks the item
property strings). The text is compared case-insensitively with spaces collapsed, because the
game's own capitalization of a string and the tooltip's small capitals differ.

- **Format strings.** A string with placeholders becomes a pattern: `%d`, `%i` and `%+d` match a
  number, `%s` and the positional `%0`-`%9` match text (a skill, a weapon speed, a monster), and
  `%%` matches `%`. A pattern needs two literal letters, so a bare `%s` matches nothing.
- **Plain strings.** A string without placeholders matches the whole line, or the line with one
  number, signed and with an optional `%`, before or after it ("+20 to Strength", "Cold Absorb
  +20%"). Most item stat strings are plain; the game adds the number.
- **Affixes.** A rune or gem slot prefix ("Helms:"), a class-only suffix ("(Barbarian Only)") and
  "(Based on Character Level)" are cut off first and reported beside the match.
- **Order.** Whole-line strings come first, then patterns with more literal letters; at a tie,
  the pattern with fewer text placeholders, so "+4 to Critical Strike" is a single skill and not a
  class skill.

Item names are composed (magic prefix and suffix, rare name pairs, "Superior", a runeword's
runes), and no single string matches them.

# Identifying the item

`src/deckard/item.py` builds the item record (form ruled in `records/decisions.md`, "A parsed
item record holds identity, variable rolls and a review list") from a tooltip's lines.

## Rarity and name

The name line's colour gives the rarity:

| Name colour | Rarity | Lines read |
|---|---|---|
| any, a red "Unidentified" line | the colour's rarity, unidentified | base (records/decisions.md, "An unidentified item is known by its base and rarity") |
| gold, third line the quoted runes, name a runeword's | runeword | name, grey base, runes |
| gold, naming a base item d2data flags `quest` (Horadric Cube), or flags `unique` with no unique entry of its name (Standard of Heroes) | quest | name |
| gold | unique | name, gold base; quoted runes on the third line when runes fill its sockets |
| green | set | name, green base |
| yellow | rare | name pair, yellow base |
| orange, second line orange | crafted | name pair, orange base |
| blue | magic | prefix, base and suffix in one line |
| white, grey or orange (runes) | superior when the name starts "Superior", else normal | name |

- A unique with runes in its sockets shows them quoted on its third line, as a runeword does
  (Heaven's Light with a Shael); the runes' props join the entry's, since the tooltip sums a
  stat both give into one line.
- A unique or set name is the display string of the entry's `index`, which is a string key; the
  entry kept is the one whose base displays as the base line ("Aldur's Rhythm" is keyed
  "Aldur's Gauntlet"). The base code is the entry's, so a Renewed sunder charm, which shows
  "Grand Charm", has its own code. An item a cube recipe upgraded shows its base's exceptional or
  elite version (Death's Guard, a Sash in the table, as a Demonhide Sash): with no entry on the
  base shown, the entry kept is the one whose base has that version (the base row's `normcode`,
  `ubercode`, `ultracode`), and the code is the base shown. Where several entries share the name and base (the eight
  Rainbow Facets, by element and by casting on death or on level-up), the one kept is the entry
  whose props explain every stat line, the cast skill named included; none or several is an
  error (ruling "Unique and set entries sharing a name and base are told apart by their stat
  lines").
- A runeword is the `runes` row whose `Name` displays as the name and whose runes spell the quoted
  line, by each rune's letter string (`r05L`, "Eth").
- A base name several items share is the item whose `namestr` is its own code.
- A rare name pair must be a `rareprefix` and a `raresuffix` name, and a magic name a base with an
  optional `magicprefix` before it and `magicsuffix` after it; any other part goes to review.

## Rolls

Only blue lines are stats; socket and ethereal lines set `sockets` and `ethereal`.

For a unique, set or runeword, each line is explained by the entry's props: a prop writes the
strings of its stats (`properties` stat1-7, then `itemstatcost` descstrpos, descstrneg and the
dgrp strings), plus the few strings the game composes from a prop's arguments (`_EXTRA_KEYS`).
- A runeword's props include its runes' mods for the base (`gems`, weapon, helm or shield mods),
  and props of one stat add, as the game adds them (Oath's attack speed is the runeword's 30 and
  Shael's 20).
- A property group (`propertygroups`, the Renewed charms' affixes) offers alternatives; the line
  takes one.
- A line naming a skill takes only the prop of that skill.
- A line no entry prop writes may come from a superior base (`qualityitems` mods for weapons,
  shields or armour): Rhyme's enhanced defense and Oath's durability do.
- A damage range from two props ("Adds 1-4 cold damage") checks each number against its prop.

A line is a roll when its range has a different minimum and maximum, and goes to review when its
value lies outside the range or no prop writes it. A socketed gem's or jewel's stats show in the
item's lines and go to review. Props whose min and max are not a value range (on-hit and charged
skills, damage pairs, repair rate) and per-level lines are not checked.

A superior item is checked against the superior mods. Magic, rare and crafted items keep every
stat line with its numbers, unchecked: affix range checks are not built.

Besides the rolls, every record keeps `stats`, each blue stat line the tooltip prints, fixed
stats and socket contents included, with its game string key (the one that matched a prop, where
the item has table entries), its numbers, the texts its placeholders matched (a skill's name) and
`per_level` for a "(Based on Character Level)" line; a line no string writes has key `null`. The
socket and ethereal lines are not stats. `defense` is the number the tooltip's Defense line
prints, enhanced defense included (records/decisions.md, "An item record holds every stat line
its tooltip prints").
