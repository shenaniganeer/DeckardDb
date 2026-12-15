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
   pixel-aligned with the samples) is the one the frame matches most. Against it, a pixel is
   darkened (frame/reference 0.36-0.60) or unchanged (within 6%). A box is kept when its interior
   is darkened and, on each side, the strip just inside is darkened and the strip just outside
   unchanged. This check rejects the stash grid and the slot boxes, which the adjacent-pixel
   test alone accepts.
3. **Bottom on a slot border.** A tooltip's bottom usually lies on the hovered item's slot
   border, where the panel art changes at the same line and adjacent pixels say nothing. A bottom
   side passes on the reference strips alone when both strips hold enough comparable art.
4. **Placement.** Each side moves, by a few pixels at most, to the last darkened line in the
   reference comparison. The box is the outermost darkened pixel on each side.

Slot interiors are not comparable to the reference. Empty slots are black, the blue or red behind
an item is the game's usable/unusable tint, and equipment slots in the reference show ghost icons.
The comparison relies on the fixed art around them.

A frameless box that overlaps a framed one is the same tooltip, and only the framed one is kept.
