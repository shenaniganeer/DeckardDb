# Decisions

Rulings that bind DeckardDb's design. Each names what it rules, its date and who decided. The
data outranks a ruling: a contradiction goes to the user with a proposed revision.

## The app observes the game only through screen capture and key listening (2026-12-15, User)

No process memory reading, DLL injection, packet capture, synthetic input to the game or overlay
drawn on the game window. Results show in the app's own window or the portal. Basis: D2R terms of
service; the app stays a passive observer like OBS.

## Capture runs while armed by a toggle key and reads only open panels (2026-12-15, User)

One key arms and disarms watching. While armed the app samples a few fixed pixels per frame to
detect an open panel (inventory, stash, character sheet), and grabs and parses the screen only when
a panel is open and the image is still. Nothing runs between panels. Basis: continuous full-screen
analysis costs CPU during play; a key per item costs hundreds of presses per stash.

## The toggle key is Scroll Lock (2026-12-15, User)

The game also receives the key, so it must be one D2R leaves unbound. The app never sends keys.
The key is a setting in the app's settings file.

## SQLite holds the item records and the state file is generated from it (2026-12-15, User)

`deckard_state.md` is rewritten from the database after every change and is never edited in place.
Basis: replacing a stash tab's items in a pipe-delimited file breaks easily; SQLite ships with
Python.

## Tooltips are read by matching the game font's glyphs and a rules parser checked against game item tables (2026-12-15, User)

The glyphs are learned from checked sample transcripts; a character the samples lack is taught by
adding a sample that shows it. Text colour gives rarity; each stat line is matched to the item
tables and an impossible roll is reported, never stored. Basis: deterministic, fast, no GPU load
beside D2R and no background model server; Windows OCR, measured on the samples, read about half
the lines and dropped numbers.

## A parsed item record holds identity, variable rolls and a review list (2026-12-15, User)

One record per tooltip: `name` and `base` as game names, with the base's item code; `rarity`
(unique, set, runeword, rare, crafted, magic, superior or normal); `ethereal`; `sockets`;
`rolls`, each variable stat with its value, which for uniques, sets and runewords holds only
stats whose table range has a different minimum and maximum, with that range, and for magic, rare
and crafted items every stat line; and `review`, each line that matched no game string, that no
table property of the item explains (a socketed gem's or jewel's stats), or whose number lies
outside its range, with the reason. A record with review entries is still stored.
Durability, current defense and requirements are not stored: they follow from the base and the
rolls.

## The learned glyph file is committed with the code (2026-12-15, User)

`src/deckard/data/glyphs.npz` holds only black-and-white glyph bitmaps, so the app and its test
run without the sample library; it is rebuilt from the samples when they change.

## Item tables come from blizzhackers/d2data, pinned to one commit (2026-12-15, User)

The parser takes stat wording, roll ranges and item definitions from
https://github.com/blizzhackers/d2data at a pinned commit; the pin moves after each game patch.
Basis: current with the latest patch, MIT-licensed code, and no extraction from the user's own
game files.

## d2data is pinned at commit 51e7826e67515f4a84583ebaa882339aeeb99758 (2026-12-15, User)

The newest d2data commit when the parser was first built, dated 2026-11-24.

## The test sample library stays local and untracked until its content is settled (2026-12-15, User)

Samples live in `samples/` at the repository root, which git ignores. When the library is committed
it holds only cropped, compressed regions of the game window: nothing from outside D2R and no
character or account name. A character sheet sample comes from a throwaway character the user
creates for it.

## Parsing is local and only chat questions go to Gemini (2026-12-15, User)

Game conversations and queries run on Gemini; development runs in Claude.

## The chat uses the newest Gemini Flash model the key offers (2026-12-15, User)

The user asked for whatever gemini.google.com gives by default, which is a Flash model. The API
does not serve the `gemini-flash-latest` alias to the user's key, so the chat picks the
highest-numbered plain Flash model from the key's model list each time it asks; Lite, image and
preview models are left out. `settings.toml` can name a fixed model instead.

## The character sheet is read with Windows' built-in text recognition (2026-12-15, User)

The sheet's name and level line use fonts the tooltip glyph reader does not know. Windows' own
OCR reads both sample characters' name, level and class at 2x scale with nothing to install; the
class must be one of the game's class names. It is not used for tooltips: on the sample tooltips
it read 34% of lines exactly, against every line for the glyph reader.

## A misread class is the class name closest to the reading (2026-12-16, User)

Windows' OCR reads the M of NECROMANCER as "TO", "rn" or "IT!" at every scale tried, on a live
frame of a level-88 Necromancer's sheet (samples/panels/sheet-necromancer.png). The class names
differ from each other by at least four letters, and each misreading is one to three letters from
Necromancer. The class is the name at most three letters (edits) from the reading, when every
other name is at least three further; any other reading still raises.

## The state file writes rolls in the game's own wording (2026-12-15, User)

Each item's roll lines appear as the tooltip prints them, not in trading shorthand, so Gemini
reads them without a glossary.

## A stash tab's record is replaced when every occupied cell has been read (2026-12-15, User)

Empty cells are a uniform colour, so the app knows which cells hold items. Once each occupied cell's
tooltip is read, the tab's stored items are replaced by what was read, and items no longer there
drop out. The app shows the cells not yet read.

## The first version reads item tooltips, the character sheet and the stash and inventory grids (2026-12-15, User)

Skill trees and the mercenary screen come in the next version. The character sheet names the active
character; items read after it belong to that character. Shared stash tabs belong to the account.

## The user sets the current realm and every item is recorded under it (2026-12-15, User)

Online, offline, ladder, non-ladder, hardcore and softcore keep separate stashes the screen does not
always name. The app shows the current realm.

## The realm is picked from a list, and every item is recorded under a declared account (2026-12-16, User)

The Capture page offers the realms in `src/deckard/data/realms.toml`: online or offline, softcore
or hardcore, and for online, ladder or non-ladder. The user also declares the account, so one
installation can hold more than one player's items; the account leads the store's key.

## Tooltips with no frame are found by their darkening, checked against empty-panel screenshots (2026-12-15, User)

The game draws a tooltip's frame inconsistently, and no setting controls it, so a frameless method
is required. The frame finder stays the first check. The panel art is told apart from a tooltip
edge by position, using a screenshot of each panel with no tooltip (`samples/references`). A
tooltip the method cannot place is reported unlocated, never given a guessed box.

## The parser reads a tooltip into coloured lines, and the item record is built from them (2026-12-15, User)

Each tooltip line is a list of text spans, each with its colour (white, blue, gold, yellow, green,
grey, red, orange), so a line can mix colours ("Defense: " white, "331" blue). Blank lines are kept
as empty lines; the click hints below the divider are a separate list. Small-capital text is
written lower case. Panel text showing through the tooltip is not a tooltip line. The expected
transcripts in `samples/expected/transcripts.json` use this form.

## A covered shared stash page label means the last page read (2026-12-15, User)

While a tooltip covers the "Page n / 5" label, the capture loop files the item under the last page
it read while the stash stayed open on the shared tab. Changing page means clicking the page
arrows, which leaves the label uncovered, so a page change is always seen.

## The Gems, Materials and Runes tabs are read whole from their slots and printed counts (2026-12-16, User)

Each item type has a fixed slot on these tabs and its count is printed on the slot; the tooltip
gives no count. One still frame of the tab gives every item and count: the item from the slot's
position (a slot list confirmed by the user), the count from a small-digit reader trained on the
sample counts the user checks. No hovering is needed on these tabs.

## The shared stash and the Gems, Materials and Runes tabs belong to the account within one realm (2026-12-16, User)

Every character of one realm shares them: online softcore non-ladder, online softcore ladder,
online hardcore, online hardcore ladder and offline each have their own. They are stored under the
account (no character) and the realm the user has set, so the realm must name the mode and
ladder. Today the user plays only online softcore non-ladder.

## The realm and the cells not yet read show on a Capture page in the portal (2026-12-16, User)

The capture loop writes a status file; the portal's Capture page shows whether capture is armed,
the active character, the realm with a field to change it, and each tab's grid with the cells not
yet read. The app has no window of its own.

## Item art may come from captures, online libraries or the closed game's files (2026-12-16, User)

The project is for personal use, so art for renders may be cut from screenshots, taken from an
online art library, or read from the game files while the game is closed. Reading game files
while the game runs stays out, under the screen-capture-only ruling.

## The player plays single-player self-found and does not trade (2026-12-16, User)

Trade values and price sites are out of scope; keep-or-drop verdicts weigh the player's own needs.

## The hovered item is placed by the game's green cell tint (2026-12-16, User)

The game tints the hovered item's cells green in the stash, inventory, cube and equipment slots;
occupied cells are tinted blue or red and empty cells are black. The green rectangle gives the
item's top-left cell, keyed `column,row`, or its equipment slot. Shared stash items belong to the
account under tab `shared 1` to `shared 5`.

## Capture takes the way that costs the game least (2026-12-15, User)

Asked how to cut capture's cost to the game's frame rate, the user chose whichever way affects
the game least. Capture grabs frames through DXGI desktop duplication (dxcam), about 2.5 ms a
grab, in place of a GDI grab (mss) at about 22 ms that also stalls the game's drawing.

## The word decides between I and 1 (2026-12-15, User)

The tooltip font draws the letter I and the digit 1 almost alike, and a glyph match can tip
either way (Immortal King's Detail read as "1mmortal"). A 1 in a word whose other characters
include letters and no digits reads as I; an I in a word whose other characters include digits
and no letters reads as 1. The Immortal King's Detail tooltip is sample shot-45.

## A tooltip pushed against the screen edge has its far side placed by centring its text (2026-12-16, User)

A tooltip above a Grand Charm in the inventory's top row (Kelthana, sample shot-50) is pushed
against the screen's right edge, and its left side lies over equipped item art, which the empty
inventory reference cannot compare. The game centres a tooltip's body text: on every sample
tooltip, the space between its matched glyphs and its left side differs from that on its right
side by -2 to 5 px. So when no box is found at a hovered item and one side lies against the
screen's edge, the far side is placed as far out from the widest line's ink as the near side is;
the box must still darken its interior and show its top and bottom edges, and sit at the item.

## A tooltip side that cannot be seen is mirrored about the hovered item (2026-12-15, User)

A frameless tooltip's side over empty, near-black cells shows no darkening, so the box cannot be
found (the Horadric Cube's tooltip, sample shot-47). The game centres a tooltip drawn directly
above or below a grid item on that item, unless the screen edge pushes it aside: within 2 px in
every such sample. So when one side is missing, it is placed by mirroring the other about the
hovered item's centre, only for an item in a grid (not an equipment slot), with the tooltip
directly above or below it, the visible side clear of the screen edge and the mirrored side
inside the screen; and the item read must prove centred under the box, or it is not read. The
user warned that not all tooltips are centred on their item.

## The tooltip is looked for only around the hovered item (2026-12-15, User)

A whole-screen search for a frameless tooltip took ~1.4 s a frame, the largest share of a read
once glyph matching was fast. A tooltip's top lies at its hovered item's bottom, or its bottom at
the item's top, and it spans the item's centre column (Grief and Oath, equipped: top row 553, their
slots end at row 556). A tooltip too tall to fit either way is drawn up from the screen's bottom
edge over its item (the belt, gloves, Aldur's Advance, Insight and Immortal King's Detail
samples); the user added this placement on 2026-12-16. So the search covers only the rows on one
side of each hovered grid item or equipment slot, or, for that third placement, the rows up from
the screen's bottom edge. A tooltip with no hovered item is not found. In a frame with a hovered
item where no tooltip is found, the loop observes no grid cells, since a tooltip it did not find
would make the cells under it read empty (user, 2026-12-16); a frame with nothing hovered follows
"A tab's cells are seen before any item is hovered". The Gems, Materials and Runes tabs show no
hover tint, so their frames keep the whole-screen search.

## A tab's cells are seen before any item is hovered (2026-12-16, User)

A shared stash page showed every cell unread until several items had been hovered, because frames
with nothing hovered observed no cells. In a frame with no hovered cell, while a shown grid tab
still has cells never seen, the whole screen is searched for a tooltip (about 1.4 s a frame, only
until the tab is seen), and the tab's cells are observed when none is found.

## A gold base item with no unique entry is a quest item (2026-12-16, User)

The Standard of Heroes has a gold name but no uniqueitems entry; d2data gives its base row the
`ques` type and flags it `unique`, not `quest`. A gold name that is a base row flagged `quest`, or
flagged `unique` with no uniqueitems entry of that name, is read as that base with rarity "quest".

## Unique and set entries sharing a name and base are told apart by their stat lines (2026-12-16, User)

The item tables hold eight Rainbow Facets with the same name and Jewel base; they differ by element
and by casting their skill on death or on level-up. The entry kept is the one whose props explain
every stat line on the tooltip, the cast skill and its trigger included; when none or several do,
the read fails loudly. The user confirmed the Facets are separated by element.

## A part-read tab's reads survive a restart of capture (2026-12-16, User)

Each item is stored in its cell as soon as it is read, and an unfinished grid tab's progress is
restored when capture starts, so after a Stop and Start only the items still unread need hovering.
The full replace once every occupied cell is read still drops items no longer there; until then
the store can hold an item from an earlier read in a cell not yet re-checked, and the Capture page
shows the tab as part read.

## An unidentified item is known by its base and rarity (2026-12-16, User)

An unidentified item's tooltip names only its base, in its rarity's colour, with a red
"Unidentified" line; its stats cannot be known until it is identified. It is stored with that
base and rarity and flagged `unid`. A unique or set item takes the name of the one entry on its
base (Mesh Boots in set green is Natalya's Soul); where several entries share the base, as among
rings and amulets, the name stays empty and the entries are kept as candidates, shown as
"unidentified <base>". The user confirmed that not every item can be told apart, jewellery in
particular.

## A read item counts as moved only when every cell it covers reads empty (2026-12-16, User)

Dark item art can make a cell read empty while the item is still there: Griswold's Heart, 2x3 in
the personal stash, reads empty at one of its six cells in every frame, so dropping an item at its
first empty cell dropped the Heart each time the stash was looked at. A moved or removed item
empties every cell it covered; an item put in its place is read and replaces any read item it
overlaps. The Capture page shows a cell under a read item as read, whatever its own state.

## A changed cell is seen with nothing hovered (2026-12-16, User)

A removed item showed on the Capture page only after the next item was read, because a frame with
nothing hovered observed a fully seen tab's cells not at all. In a frame with no hovered cell,
when a shown cell reads otherwise than last seen, the whole screen is searched for a tooltip, as
for a tab not yet seen, and the cells are observed when none is found; the status is written with
the change.

## The Capture page's stash follows the game's (2026-12-16, User)

The stash tile turns to the tab, and on the shared tab the page, the game last showed. A tab
picked on the page holds until the game shows another.

## Character selection clears the character (2026-12-16, User)

When the game returns to the character selection screen, known by its Options to Exit buttons,
the loop forgets the character, so the Capture page drops its equipment, inventory and personal
stash and shows only the shared tabs. There the loop reads the highlighted entry of the character
list (framed in gold), and the character it names is played once the game leaves the screen. The
character sheet still names the character, and overrides the list, so capture started while a
character is already played works as before. The rest of the list is not read: it scrolls, so
it never shows every character.

## A two-handed weapon fills both hands of its set (2026-12-16, User)

The game draws a greyed copy of a two-handed weapon in the other hand of its weapon set; that hand
is neither empty nor its own item. The Capture page shows it as held by the weapon. A weapon a
Barbarian may hold in one hand (`1or2handed` in the weapons table) fills only its own hand, since
the other hand may hold an item.

## A weapon set tab under a tooltip is read when it stands out (2026-12-16, User)

A weapon's tooltip can cover the I/II tabs above both hands (Valen's Horazon's Secrets in the left
hand). Under the tooltip's darkening the lit tab still measured 78-83 against the unlit tab's 18
(92 and 42 when clear), but a tooltip's text can cross a tab. A hand whose tabs a tooltip touches
therefore counts only when its lit tab is at least twice the other's brightness; otherwise the
hovered weapon is not read. Shot 17's ring tooltip dims the lit tab to 47 against 36 and does not
count.

## The agent digest writes items in trade shorthand (2026-12-16, User)

The Chat page's Copy for an agent button copies the picked characters' and the shared stash's
items as compact text to paste into another agent's prompt (`deckard-digest`; wording in
`src/deckard/data/digest.toml`). Uniques, set items and runewords are written by name, their fixed
stats left to the agent's knowledge; magic, rare, crafted and superior items by a rarity letter
and their base; rolls in trade shorthand; grid cells omitted and identical items merged. The whole
account of 637 items is about 21,000 characters against 200,000 as stored JSON. The state file,
which the Chat page's own questions send, keeps the game's wording.

## A roll in the digest shows its value against the top of its range (2026-12-16, User)

`edef132/140`, so the agent can judge a roll without recalling ranges, at about 15% more text.
A damage pair (two rolls of one line) shows no range.

## A digest line with no shorthand is written in the game's words and counted (2026-12-16, User)

A roll whose key has no entry in the digest wording, or whose entry's pattern does not match the
line, is written quoted as the game prints it, and the Chat page reports how many lines it wrote so.

## The digest names items in full, not by nickname (2026-12-16, User)

Harlequin Crest, never Shako: a full name cannot be misread, and nicknames would need a table the
user keeps.

## The grail counts an item while the account holds it (2026-12-16, User)

The grail is worked out from the item store as it stands: a unique, set item or runeword is found
while some character or shared tab of the account and realm holds it, and nothing records an item
after it leaves. No found-log is kept.

## The grail is a list of rare chase items, not every findable item (2026-12-16, User)

`src/deckard/data/grail.toml` holds the user's holy grail list of rare uniques, set items and
runewords, written by another agent to the format in docs/grail.md. Held items the list leaves out
show in the Grail box as a count, listed when clicked.

## The skill tree's number is the skill's level, and hard points are deduced from it (2026-12-17, User)

The number under a skill icon is taken as the skill's displayed level, items' `+skills` included;
the first skill tree samples confirm it. The capture loop reads only that number; it does not
hover skills for their tooltips. A skill's hard points are its level less the `+skills` of the
items the store holds for the character (all skills, class, tab and single skill), and the
deduction fails, naming the item, while any of those items is unread.

## Passive skills and item auras count in the totals, and a class aura only when named (2026-12-17, User)

A character's advanced stats add its passive skills' effects and the auras its equipped items
grant, which are always on. A class aura (a Paladin's) counts only when the player names it for
the figures, since which one runs is a choice made in play.

## Skill attack speed and skill run speed are figures of their own (2026-12-17, User)

Auras and passives (Fanaticism, Vigor, Increased Speed) raise `attackrate` and `velocitypercent`,
which the game keeps apart from the items' attack speed and run/walk and works into breakpoints
on their own. The advanced stats show them as "Skill attack speed" and "Skill run speed", filled
from the passive skills and the auras that act on the player.

## Hard skill points are deduced against the weapon set that fits the tree (2026-12-17, User)

A skill tree's levels include the +skills of the weapon set lit when it was read, which the store
does not record. The deduction is tried with both sets and keeps the set that leaves every skill
the tree shows at least one hard point; when both sets fit or neither does, it fails naming both.

## Quest rewards are captured per character and the figures computed from them (2026-12-17, User)

The Golden Bird's +20 life and Anya's +10 to all resistances, once per difficulty, are not on any
item. The app captures which of those quests each character has done and computes life and
resistances from them, rather than deducing them from the sheet's figures or leaving them out.

## A mercenary's kind is the one whose first word the level line holds (2026-12-17, User)

Windows' OCR misreads the M of "Mercenary" on every sample ("DESERT ITIERCEN"ARY"), four edits
from the name, beyond the class's three. The four kinds' first words (Rogue, Desert, Iron,
Barbarian) are distinct, so the kind is the one whose first word the level line holds; a line
holding none, or more than one, raises.

## A skill tree number may be white (2026-12-17, User)

The tree prints a character's levels in white when no item adds to its skills, and those are
read too.

## An item record holds every stat line its tooltip prints (2026-12-17, User)

Totals and deductions (the advanced stats) add up the lines the tooltip prints, fixed stats
included, not fixed stats rebuilt from the item tables: the tooltip already merges socketed
gems, runes and jewels, ethereal bonuses and fixed stats into its lines, so a socket's contents
need not be known. Set bonuses for worn pieces come from the sets table.
