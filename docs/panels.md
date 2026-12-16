# Naming the open panels

`src/deckard/panels.py` names the panels open in a 2560x1440 frame: the stash with its tab and,
on the shared tab, its page; the character sheet; the Horadric Cube; the inventory.

## Anchors

D2R draws a panel's frame, title and tab buttons pixel for pixel the same each time: on the
samples a matching region measures a mean difference of exactly 0. A panel variant (each stash
tab, the character sheet, the cube, the inventory) is known by its anchors, the 16 px patches inside its
side of the screen that are

- identical in every reference screenshot showing it,
- at least 10 levels (mean, per channel) from the same patch in every reference without it, and
  in a screenshot with no panel open,
- not flat (pixel spread 8 or more), and outside the two gold amount boxes, which differ by
  character.

A panel is open when one of its anchors matches (mean difference below 1). A tooltip covers much
of a panel while its item is read, so detection needs only one visible anchor. Two left panels
matching at once raise an error rather than pick one.

Each stash tab is its own variant, so the tab comes from whichever matches, also when a tooltip
hides the tab buttons. Personal and shared look alike except for the tab buttons, the page bar and
the gold, so they keep fewer anchors than gems, materials and runes.

## Shared stash page

Only the shared tab has pages ("Page n / 5"). The label is printed in a smaller font than tooltip
text, so the glyph reader cannot read it; it is matched whole against one sample per page, by the
same mean difference as an anchor: the capture loop's DXGI grab rounds some pixels one level off
the GDI-grabbed samples, and another page's label differs by far more. A label a tooltip covers,
or a page with no sample, gives no page.

## Rebuilding

The anchors live in `src/deckard/data/panels.npz`, cut by

    uv run deckard-panels build samples/references --ref samples/panels/cube.png \
        --ref samples/panels/menu.png --none samples/screens/shot-42.png \
        --page 1=samples/screens/shot-07.png --page 2=samples/references/stash-shared.png \
        --page 3=samples/screens/shot-06.png --page 4=samples/panels/shared-4.png \
        --page 5=samples/panels/shared-5.png

Every reference shows its variant and counts as a frame without every other one, so a further
screenshot of a panel already referenced goes elsewhere, as the page samples do, or it removes
that panel's anchors. The cube's and the character selection screen's references stay out of
`samples/references` because the frameless tooltip pass (`docs/tooltip.md`) reads that folder and
picks the cube for some shared stash frames. The selection screen ("menu") is known by its
Options to Exit buttons only, since its logo's flames move.

`tests/test_panels.py` checks that this reproduces the committed file. `deckard-panels show
<png>...` prints what is open in screenshots.
