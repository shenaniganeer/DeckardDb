# The capture loop

`uv run deckard-capture`, or Start on the portal's Capture page, runs the loop in
`src/deckard/capture.py`. Stop on that page ends only a loop the page started; the loop writes its
process id into the status file, so the page can tell that a loop started elsewhere is running. The capture key (settings.toml)
arms and disarms it. While armed it grabs the D2R window each tick through DXGI desktop
duplication (dxcam), which reads the primary monitor only. dxcam converts a grab's colours on
OpenMP threads, whose default is to spin between grabs; at the loop's tick they never sleep and
take several cores, so the loop sets `OMP_WAIT_POLICY=PASSIVE` before dxcam loads. It reads a
frame once two grabs in a
row match over the open panels (the image is still), a panel is open, and the frame differs from
the last one read, in its pixels or in the lit weapon set tab (a swap between like hands changes
only that tab). `Loop.frame` is the whole of one read, so `tests/test_capture.py` drives it with the
sample screenshots. Rulings: [records/decisions.md](../records/decisions.md).

## Where an item is

`src/deckard/data/grids.toml` holds the stash, inventory and cube grids and the equipment slots,
on a 2560x1440 frame. Each cell is judged by a ring of pixels just inside it, because item art
seldom reaches the edge:

- **Hovered**: enough of the ring is the game's green hover tint. Art can fill most of a cell, so
  a share of green pixels counts, not the median colour. The tint is a dull green (green near 94,
  less under a tooltip); green item art (skull helms, a painted shield) and set-item tooltip text
  are bright, mostly 170-255, so a pixel brighter than `GREEN_MAX` is not tint. A belt's art
  leaves as little as 0.11 of the ring tinted, while dull green art outside a hover reaches 0.07,
  so `GREEN_SHARE` sits between them. Counted as tint,
  the skull helms beside a hovered item joined its cells into one block, and no tooltip was found
  beside it.
- **Empty**: most of the ring is near black.
- **Holding an item**: anything else, blue or red tinted, or covered by art.

An item covers the cells its base item's size gives (d2data `invwidth` x `invheight`). The loop
places that rectangle where the cells' rings hold the most green, and its top-left cell keys the
item (`column,row`); for equipment, the slot's name keys it. The green cells alone do not give the
shape: item art and a tooltip break the tint inside the footprint, and the dimmer pixels of green
item art or text can still add a little outside it. The tooltip darkens
the cells under it, keeping their hue, so a hover under a tooltip still shows. Between grids and
equipment slots, a hover clear of every tooltip wins over one under a tooltip.

The tooltip is looked for only around each hovered grid item (each group of touching hovered
cells) and hovered equipment slot (`tooltip.near`, docs/tooltip.md). A frame with a hovered item
where none is found observes no grid cells, since cells under a tooltip not found would read
empty. A frame with nothing hovered, while a shown tab has cells never seen or a shown equipment
slot reads empty without being known empty (`_unseen_bare`; a weapon swap changes no grid cell),
searches the whole screen (`tooltip.find`) and observes the cells and slots when it finds no
tooltip. The Gems, Materials and
Runes tabs show no hover tint, so their frames search the whole screen.

A frameless tooltip whose side lies over empty, near-black cells shows no edge there. With no
tooltip found and a grid item hovered, the loop asks `tooltip.near` for one directly above or below
that item with the unseen side mirrored about the item's centre, and files the item only if it
proves centred under the box (ruling in records/decisions.md; sample shot-47, the Horadric Cube).
Its sides are then snapped like any frameless box's: the reader places lines from the top, so a
top one pixel off misreads every line.

## Weapon sets

The game shows one weapon set at a time, with tabs I and II above each hand slot; the active set's
tab is drawn lit. The loop judges the set by the brighter tab (`weapon_set`, boxes in
`grids.toml`), and stores a hand slot under its set, as `right hand II`. A tooltip darkens the
tabs it covers and its text can brighten one, so a hand whose tabs a tooltip touches counts only
when its lit tab is at least `LIT_RATIO` times the other (ruling in records/decisions.md); when no
hand counts, a hovered weapon is not read. The swap set
is read once the player swaps to it and hovers each weapon.

The cell ring cannot tell an empty equipment slot, since item art sits well inside the slot. An
empty slot shows the game's placeholder art instead, the same as in the empty inventory reference
(`samples/references/inventory.png`): a slot whose brightness lies within `BARE` of the
reference's, seen with no tooltip over it, is empty, and its stored item drops out. Empty slots are
not stored, so after a restart they show unread until the inventory is next open.

## When a tab is stored

For each grid tab, the loop keeps each cell's latest state and the items read so far, each with
the cells it covers. Cells under a tooltip are left out of that map, since text over them makes
empty cells look full. An item whose cells later show empty was moved, and drops out. Once every
cell holding an item has been read, `Store.replace_tab` replaces the stored tab; equipment is
stored as each slot is read. Each grid item is also stored in its cell as soon as it is read, and
until the tab is complete its progress (each cell's state and the items read this pass) is saved
in the store's `progress` table; the full replace clears it. The status file shows the cells not
yet read, and the Capture page labels such a tab "part read".

At start the loop begins each stored tab as read (`Loop.seed`): a tab is stored only once every cell
or slot has been seen, so its items' cells are read, every other cell was empty, and a count slot
not stored held none. A tab with saved progress starts where it left off instead: only the items
read in that pass count as read, since a stored item from an earlier pass may have moved. Stored
equipment starts as read too.

Every item is stored under the account and realm set on the Capture page; the loop reads nothing
until both are set. Shared stash items belong to the account under tab `shared 1` to `shared 5`. The page comes from
the label, or from the last label read while the stash stayed on the shared tab.

## Gems, Materials and Runes

These tabs hold one slot per item type (`src/deckard/data/slots.toml`) with the count printed in
small white digits at the slot's bottom right; a slot with none shows no count.
`src/deckard/counts.py` reads every slot no tooltip covers, since a tooltip's darkening would hide
a count. Once every slot has been seen, the tab is stored. A tab with slots listed under
`[unnamed]` is not read.

The digits are drawn pure white over the icon. They are matched right to left from the slot's
corner against templates in `src/deckard/data/digits.npz`, allowing a few pixels of icon showing
through and a row of shift between slots. A narrow digit fitting inside a wider one (a 1 in the
upright of a 4) loses to the digit covering the most ink. Rebuild the templates with

    uv run deckard-counts build samples/expected/counts.json samples/references

which fails unless every checked count reads back.
