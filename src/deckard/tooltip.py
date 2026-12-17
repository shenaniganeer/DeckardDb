"""Finds item tooltips in a D2R frame.

A framed tooltip has a one-pixel neutral grey top and bottom border, a left and right border, and
one divider row above the click hints. A tooltip drawn with no frame is found by the darkening it
lays over the panel, checked against a screenshot of the same panel with no tooltip
(method: docs/tooltip.md).
"""

from collections import defaultdict
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import numpy as np
from PIL import Image

# The frame measured (99, 99, 99) on every framed tooltip in the 2560x1440 samples.
GREY_LO, GREY_HI = 80, 120
MAX_SPREAD = 3     # max channel minus min channel, for a neutral grey
MIN_SIDE = 100     # px; shorter grey runs are UI ornament, not a tooltip border
SLACK = 4          # px; frame rows and columns end within this of each other


@dataclass(frozen=True)
class Tooltip:
    """Pixel box inside the frame; `body_bottom` is the divider above the click hints, or the
    bottom border when the tooltip has no hints."""

    left: int
    top: int
    right: int
    bottom: int
    body_bottom: int


def _runs(mask: np.ndarray) -> list[tuple[int, int, int]]:
    """(line index, start, length) of each run of at least MIN_SIDE along axis 1."""
    out = []
    for i in np.flatnonzero(mask.sum(1) >= MIN_SIDE):
        d = np.diff(np.concatenate(([0], mask[i].astype(np.int8), [0])))
        starts, ends = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
        for s, e in zip(starts, ends):
            if e - s >= MIN_SIDE:
                out.append((int(i), int(s), int(e - s)))
    return out


def find(rgb: np.ndarray, references: dict[str, np.ndarray] | None = None,
         beside: tuple[int, int, int, int] | None = None) -> list[Tooltip]:
    """Tooltips in an H x W x 3 uint8 frame: framed ones, then, given `references` from
    `load_references`, frameless ones that overlap no framed one. A frameless tooltip's box is its
    outermost darkened pixel on each side, and its `body_bottom` is its bottom.

    Given `beside`, the pixel box of a hovered grid item, and no tooltip found, a frameless
    tooltip directly above or below that item with one side unseen is found by mirroring its
    other side about the item's centre (records/decisions.md, "A tooltip side that cannot be seen
    is mirrored about the hovered item"); the caller checks the item read is centred under it."""
    framed = _framed(rgb)
    if references is None:
        return framed
    R = _reference(rgb, references)
    out = list(framed)
    for l, t, r, b in _frameless(rgb, R):
        if not any(l <= f.right and f.left <= r and t <= f.bottom and f.top <= b for f in framed):
            out.append(Tooltip(l, t, r, b, b))
    if not out and beside is not None:
        out = [Tooltip(l, t, r, b, b) for l, t, r, b in _frameless(rgb, R, beside)]
    return out


def near(rgb: np.ndarray, references: dict[str, np.ndarray],
         items: list[tuple[int, int, int, int]], mirrored: bool = False) -> list[Tooltip]:
    """Tooltips placed at one of the hovered items `items` (pixel boxes), looked for only around
    them (records/decisions.md, "The tooltip is looked for only around the hovered item"): a
    tooltip spans its item's centre column and lies directly below or above it, or, pushed up by
    the screen's bottom edge, reaches that edge over the item. Framed ones first, then frameless
    ones; with `mirrored`, only a frameless one with one side mirrored about an item, as `find`
    gives with `beside` (method: docs/tooltip.md)."""
    H = rgb.shape[0]
    R = _reference(rgb, references)
    found: list[Tooltip] = []
    for item in items:
        for side, (x0, y0, x1, y1) in _windows(rgb, R, item):
            if mirrored:
                if side != "pushed":
                    found += [Tooltip(l, t, r, b, b)
                              for l, t, r, b in _frameless(rgb, R, item, (x0, y0, x1, y1))]
            else:
                # A framed tooltip's darkening differs from a frameless one's, so the span read
                # may fall short of it: its frame is looked for across the window's full rows.
                found += [f for f in (Tooltip(f.left, f.top + y0, f.right, f.bottom + y0,
                                              f.body_bottom + y0)
                                      for f in _framed(rgb[y0:y1 + 1]))
                          if _placed((f.left, f.top, f.right, f.bottom), item, side, H)]
                for text in (False, True):
                    if not found:
                        found += [Tooltip(l, t, r, b, b) for l, t, r, b in
                                  _frameless(rgb, R, window=(x0, y0, x1, y1), text=text)
                                  if _placed((l, t, r, b), item, side, H)]
            if found:
                break
    keep = []
    for f in found:
        box = (f.left, f.top, f.right, f.bottom)
        if not any(max(abs(x - y) for x, y in zip(box, (k.left, k.top, k.right, k.bottom))) <= NEAR
                   for k in keep):
            keep.append(f)
    return keep


def load_references(folder: Path) -> dict[str, np.ndarray]:
    """Brightness (channel mean, H x W float32) of each screenshot of an empty panel in `folder`,
    by file stem."""
    refs = {p.stem: _brightness(np.asarray(Image.open(p).convert("RGB")))
            for p in sorted(folder.glob("*.png"))}
    if not refs:
        raise FileNotFoundError(f"no reference screenshots in {folder}")
    shapes = {name: r.shape for name, r in refs.items()}
    if len(set(shapes.values())) > 1:
        raise ValueError(f"reference screenshots differ in size: {shapes}")
    return refs


def _framed(rgb: np.ndarray) -> list[Tooltip]:
    a = rgb.astype(np.int16)
    spread = a.max(2) - a.min(2)
    grey = (spread <= MAX_SPREAD) & (a[..., 0] >= GREY_LO) & (a[..., 0] <= GREY_HI)
    rows = _runs(grey)
    cols = _runs(grey.T)

    # A side and the bottom border meeting at a corner fix the box. The top border can merge with
    # nearby grey and either side can break where bright pixels touch it, so neither is required.
    # Keyed by the bottom-left corner; when the two sides start a few px apart, the lower start is
    # the top border.
    found: dict[tuple[int, int], Tooltip] = {}
    for cx, top, length in cols:
        bottom = top + length - 1
        for y, x, w in rows:
            right = x + w - 1
            if abs(y - bottom) > SLACK or (abs(x - cx) > SLACK and abs(right - cx) > SLACK):
                continue
            inner = sorted(r[0] for r in rows
                           if top + SLACK < r[0] < y - SLACK and abs(r[1] - x) <= SLACK
                           and abs(r[2] - w) <= SLACK)
            key = (x, y)
            if key not in found or top > found[key].top:
                found[key] = Tooltip(x, top, right, y, inner[0] if inner else y)
    return list(found.values())


# Frameless tooltips. Brightness is the channel mean; a tooltip scales what is under it by 0.47.
DARK_LO, DARK_HI = 0.36, 0.60  # frame/reference, or inside/outside across an edge: darkened
NO_EDGE = 0.80                 # inside/outside at or above this: no edge between the pixels
MIN_OUT = 40                   # outside brightness below this says nothing about an edge
WIN, WIN_MATCH = 48, 6         # px window along a line; edge matches it needs to count as edge
MIN_RUN = 50                   # px of windowed edge a line needs to be a candidate side
MIN_MATCH, PURITY = 20, 0.75   # a side: edge matches along it, and their share of match+contra
MIN_H = 60                     # px between top and bottom
REACH = 200                    # px a top or bottom may lie beyond the side lines' edge runs
REF_MIN, SAME = 30, 0.06       # reference brightness that can be compared; |frame/ref - 1| unchanged
BAND = 8                       # px strip just inside and just outside each side
MIN_CMP, INSIDE_DARK = 200, 0.85   # interior: comparable pixels, and the darkened share of them
STRIP_MIN, STRIP_FRAC = 40, 0.65   # a strip: comparable pixels to decide, and the share it needs
NEAR = 3                       # px; boxes this close are one tooltip, the largest kept
SNAP, SNAP_MIN = 4, 20         # px a side may move to the reference's edge; comparable px a line needs
GAP = (1, 6)                   # px between a tooltip and the grid item it sits directly above or below
CLEAR = 8                      # px a mirrored tooltip's sides keep from the frame's left and right edge
AT_EDGE = 4                    # px from the frame's left or right edge: a side pushed against it
PLACE = (-8, 6)                # px a tooltip's near side lies inside (-) or outside (+) its item's edge
PROBE = 21                     # px out from the item's edge read for a tooltip's span: its near side
                               # lies within PLACE, and its 15 rows inside that side hold no text
SPAN_MIN = 10                  # darkened px around the item's centre column that show a tooltip there
MARGIN = 64                    # px a search window reaches beyond the span read and the item's edge
RED_CELL = (110, 18, 20)       # a grid cell's background under an item the character cannot use
RED_GB = 0.4                   # a red cell pixel's green and blue are at most this share of its red


@cache
def _anchors():
    from deckard import panels
    return panels.load()


def _brightness(rgb: np.ndarray) -> np.ndarray:
    return rgb.astype(np.float32).mean(2)


def _shows(name: str) -> tuple[str | None, str | None]:
    """(left panel, stash tab) a reference screenshot shows, from its file stem: stash-<tab>,
    character..., mercenary..., cube or inventory (no left panel)."""
    if name.startswith("stash-"):
        return "stash", name[len("stash-"):]
    if name.startswith("character"):
        return "character", None
    if name.startswith("mercenary"):
        return "mercenary", None
    if name in ("cube", "inventory"):
        return (None if name == "inventory" else name), None
    raise ValueError(f"reference screenshot {name!r} names no panel this module knows")


def _reference(rgb: np.ndarray, references: dict[str, np.ndarray]) -> np.ndarray:
    """The reference panel the frame matches most, counted on every fourth pixel, among those
    showing the left panel and stash tab `deckard.panels` detects; a panel or tab it cannot name
    rules nothing out (docs/tooltip.md, "Frameless tooltips", step 2)."""
    from deckard import panels
    shape = next(iter(references.values())).shape
    if rgb.shape[:2] != shape:
        raise ValueError(f"frame is {rgb.shape[1]}x{rgb.shape[0]}; references are "
                         f"{shape[1]}x{shape[0]}")
    p = panels.detect(rgb, _anchors())
    fit = [R for name, R in references.items()
           if (p.left is None or _shows(name)[0] == p.left)
           and (p.tab is None or _shows(name)[1] == p.tab)]
    if not fit:
        raise ValueError(f"no reference screenshot shows {p}")
    Ls = _brightness(rgb[::4, ::4])

    def same(R):
        Rs = R[::4, ::4]
        return int(((Rs >= REF_MIN) & (np.abs(Ls / np.maximum(Rs, 1) - 1) < SAME)).sum())

    R = max(fit, key=same)
    # The references' grid cells are empty, too dark to compare; a cell under an item the
    # character cannot use is drawn RED_CELL, so its red pixels, darkened or not, compare to that.
    a = rgb.astype(np.int16)
    r, g, b = a[..., 0], a[..., 1], a[..., 2]
    red = ((R < REF_MIN) & (r >= REF_MIN) & (r <= RED_CELL[0] + RED_CELL[0] // 10)
           & (g <= RED_GB * r) & (b <= RED_GB * r))
    return np.where(red, np.float32(sum(RED_CELL) / 3), R)


def _placed(box, item, side, H) -> bool:
    """Whether a tooltip box sits at the hovered item `item` as `side` places it: it spans the
    item's centre column, and its top lies at the item's bottom ("below"), its bottom at the
    item's top ("above"), or its bottom at the screen's bottom edge with its top above the item's
    bottom ("pushed"). A window cuts a tooltip of another side, so only its own side counts."""
    l, t, r, b = box
    x0, y0, x1, y1 = item
    return l <= (x0 + x1) // 2 <= r and {
        "below": PLACE[0] <= t - y1 <= PLACE[1],
        "above": PLACE[0] <= y0 - b <= PLACE[1],
        "pushed": b >= H - 1 - AT_EDGE and t <= y1}[side]


def _windows(rgb: np.ndarray, R: np.ndarray, item):
    """(side, window) for each placement of a tooltip at `item` the frame shows darkening for:
    "below", "above" or "pushed" (up from the screen's bottom edge). The window spans the columns
    a few text-free rows just inside the tooltip's near side show darkened, and the rows on the
    tooltip's side of the item."""
    H, W = rgb.shape[:2]
    x0, y0, x1, y1 = item
    cx = (x0 + x1) // 2
    for side, probe, rows in (("below", (y1 + 1, y1 + PROBE), (y1 - MARGIN, H - 1)),
                              ("above", (y0 - PROBE, y0 - 1), (0, y0 + MARGIN)),
                              ("pushed", (H - AT_EDGE - PROBE, H - 1 - AT_EDGE), (0, H - 1))):
        ya, yb = max(probe[0], 0), min(probe[1], H - 1)
        if ya > yb:
            continue
        q = _brightness(rgb[ya:yb + 1]) / np.maximum(R[ya:yb + 1], 1)
        comparable = R[ya:yb + 1] >= REF_MIN
        d = comparable & (q >= DARK_LO) & (q <= DARK_HI)
        u = comparable & (np.abs(q - 1) < SAME)
        # Rows of the probe the tooltip covers read darkened around the item's centre column;
        # rows between the tooltip and the item read unchanged.
        a, z = max(cx - WIN, 0), min(cx + WIN, W)
        dr, ur = d[:, a:z].sum(1), u[:, a:z].sum(1)
        inside = (dr > 0) & (dr >= 3 * ur)
        d, u = d[inside].sum(0), u[inside].sum(0)
        if d[a:z].sum() < SPAN_MIN or d[a:z].sum() < 3 * u[a:z].sum():
            continue
        # Walk out a window at a time until unchanged art outweighs darkened three to one; art the
        # reference cannot compare (empty cells, item art) says nothing and is walked over, and
        # matches it by chance in a few pixels.
        out = lambda a, z: u[a:z].sum() >= WIN_MATCH and u[a:z].sum() > 3 * d[a:z].sum()
        while a > 0 and not out(max(a - WIN, 0), a):
            a -= WIN
        while z < W and not out(z, z + WIN):
            z += WIN
        yield side, (max(a - WIN - MARGIN, 0), max(rows[0], 0),
                     min(z + WIN + MARGIN, W) - 1, min(rows[1], H - 1))


def _integral(a: np.ndarray) -> np.ndarray:
    s = np.zeros((a.shape[0] + 1, a.shape[1] + 1), np.int32)
    s[1:, 1:] = np.cumsum(np.cumsum(a, 0, dtype=np.int32), 1, dtype=np.int32)
    return s


def _rect(s: np.ndarray, l, t, r, b):
    """Sum over rows t..b and columns l..r inclusive, clipped to the frame; scalars or arrays."""
    H, W = s.shape[0] - 1, s.shape[1] - 1
    l, r = np.clip(l, 0, W), np.clip(r, -1, W - 1)
    t, b = np.clip(t, 0, H), np.clip(b, -1, H - 1)
    v = s[b + 1, r + 1] - s[t, r + 1] - s[b + 1, l] + s[t, l]
    return np.where((r >= l) & (b >= t), v, 0)


@dataclass
class _Edges:
    """Edge evidence for one side orientation. The view is the frame turned so the tooltip's
    inside lies at higher column index than its outside; `cm` and `cc` count matches and contras
    cumulatively along each view column (index = frame coordinate along the side)."""

    lines: np.ndarray   # frame coordinate of each candidate line, ascending
    lo: np.ndarray      # first px of the line's first edge run, along the side
    hi: np.ndarray      # last px of its last edge run
    cm: np.ndarray
    cc: np.ndarray
    n: int              # view columns
    flip: bool          # view columns run opposite to frame coordinates

    def counts(self, line, a, b):
        """Edge matches and contras on `line` from `a` to `b` (frame coordinates)."""
        x = self.n - 1 - line if self.flip else line
        return self.cm[b + 1, x] - self.cm[a, x], self.cc[b + 1, x] - self.cc[a, x]

    def ok(self, line, a, b):
        """Whether the side on `line` from `a` to `b` (frame coordinates) is a darkening edge."""
        m, c = self.counts(line, a, b)
        return (m >= MIN_MATCH) & (m >= PURITY * (m + c))


def _edges(view: np.ndarray, flip: bool) -> _Edges:
    o, i = view[:, :-1], view[:, 1:]
    valid = o >= MIN_OUT
    q = i / np.maximum(o, 1)
    m = np.zeros(view.shape, bool)
    c = np.zeros(view.shape, bool)
    m[:, 1:] = valid & (q >= DARK_LO) & (q <= DARK_HI)
    c[:, 1:] = valid & (q >= NO_EDGE)
    H = view.shape[0]
    cm = np.vstack([np.zeros((1, view.shape[1]), np.int32), np.cumsum(m, 0, dtype=np.int32)])
    cc = np.vstack([np.zeros((1, view.shape[1]), np.int32), np.cumsum(c, 0, dtype=np.int32)])
    lo = np.clip(np.arange(H) - WIN // 2, 0, H)
    hi = np.clip(np.arange(H) + WIN // 2, 0, H)
    wm, wc = cm[hi] - cm[lo], cc[hi] - cc[lo]
    edge = (wm >= WIN_MATCH) & (wc * 3 <= wm)
    pad = np.zeros((1, view.shape[1]), bool)
    d = np.diff(np.vstack([pad, edge, pad]).astype(np.int8), axis=0)
    runs = defaultdict(list)
    for x in np.flatnonzero(edge.sum(0) >= MIN_RUN):
        for s, e in zip(np.flatnonzero(d[:, x] == 1), np.flatnonzero(d[:, x] == -1)):
            if e - s >= MIN_RUN:
                runs[view.shape[1] - 1 - x if flip else int(x)].append((int(s), int(e - 1)))
    lines = np.array(sorted(runs), np.int64)
    return _Edges(lines, np.array([runs[k][0][0] for k in lines], np.int64),
                  np.array([runs[k][-1][1] for k in lines], np.int64), cm, cc, view.shape[1], flip)


def _frameless(rgb: np.ndarray, R: np.ndarray, beside: tuple[int, int, int, int] | None = None,
               window: tuple[int, int, int, int] | None = None,
               text: bool = False) -> list[tuple[int, int, int, int]]:
    """Frameless tooltip boxes against the reference panel `R`, in frame coordinates, looked for
    inside `window` (x0, y0, x1, y1) or the whole frame; given `beside`, only boxes with one side
    mirrored (see `find`); with `text`, only boxes with one side at the screen's edge and the other
    placed by centring the text (`_centred`). Screen-edge tests use the whole frame's edges."""
    Wf = rgb.shape[1]
    ox, oy, x1, y1 = window or (0, 0, Wf - 1, rgb.shape[0] - 1)
    L = _brightness(rgb[oy:y1 + 1, ox:x1 + 1])
    R = R[oy:y1 + 1, ox:x1 + 1]
    lo_x, hi_x = AT_EDGE - ox, Wf - 1 - AT_EDGE - ox    # the screen's edge bands, in window columns
    q = L / np.maximum(R, 1)
    comparable = R >= REF_MIN
    D = comparable & (q >= DARK_LO) & (q <= DARK_HI)
    U = comparable & (np.abs(q - 1) < SAME)
    sD, sU, sC = _integral(D), _integral(U), _integral(comparable)

    left, right = _edges(L, False), _edges(L[:, ::-1], True)
    top, bottom = _edges(L.T, False), _edges(L.T[:, ::-1], True)

    def strips_ok(inside, outside, frac=STRIP_FRAC):
        """Darkened art just inside and unchanged art just outside; a strip with too little
        comparable art passes."""
        di, ui = _rect(sD, *inside), _rect(sU, *inside)
        do, uo = _rect(sD, *outside), _rect(sU, *outside)
        return (((di + ui < STRIP_MIN) | (di >= frac * (di + ui)))
                & ((do + uo < STRIP_MIN) | (uo >= frac * (do + uo))))

    def bottom_by_reference(ys, l, r):
        """Where the bottom lies on a slot border the panel art changes there too, and adjacent
        pixels say nothing; the reference decides when both strips have enough comparable art."""
        di, ui = _rect(sD, l, ys - BAND + 1, r, ys), _rect(sU, l, ys - BAND + 1, r, ys)
        do, uo = _rect(sD, l, ys + 1, r, ys + BAND), _rect(sU, l, ys + 1, r, ys + BAND)
        return ((di + ui >= STRIP_MIN) & (do + uo >= STRIP_MIN)
                & (di >= STRIP_FRAC * (di + ui)) & (uo >= STRIP_FRAC * (do + uo)))

    def top_by_reference(ys, l, r):
        """A top on a slot border, as `bottom_by_reference`."""
        di, ui = _rect(sD, l, ys, r, ys + BAND - 1), _rect(sU, l, ys, r, ys + BAND - 1)
        do, uo = _rect(sD, l, ys - BAND, r, ys - 1), _rect(sU, l, ys - BAND, r, ys - 1)
        return ((di + ui >= STRIP_MIN) & (do + uo >= STRIP_MIN)
                & (di >= STRIP_FRAC * (di + ui)) & (uo >= STRIP_FRAC * (do + uo)))

    # Rows where the darkened art rises threefold going in: a top or bottom the reference shows
    # where adjacent pixels show no edge (a slot border).
    dr = D.sum(1)
    top_lines = np.union1d(top.lines,
                           np.flatnonzero((dr[1:] >= MIN_RUN) & (3 * dr[:-1] <= dr[1:])) + 1)
    bottom_lines = np.union1d(bottom.lines,
                              np.flatnonzero((dr[:-1] >= MIN_RUN) & (3 * dr[1:] <= dr[:-1])))

    def darkening_ends(inside, outside):
        """A side over dark panel border or moving game world: adjacent pixels and the unchanged
        share say nothing, but the darkened share of comparable art drops across it."""
        di, ci = _rect(sD, *inside), _rect(sC, *inside)
        do, co = _rect(sD, *outside), _rect(sC, *outside)
        return ((ci >= STRIP_MIN) & (co >= STRIP_MIN)
                & (di >= STRIP_FRAC * ci) & (do <= (1 - STRIP_FRAC) * co))

    def left_ok(l, t, b, ends=True):
        inside, outside = (l, t, l + BAND - 1, b), (l - BAND, t, l - 1, b)
        return strips_ok(inside, outside) | (ends & darkening_ends(inside, outside))

    def right_ok(r, t, b, ends=True):
        inside, outside = (r - BAND + 1, t, r, b), (r + 1, t, r + BAND, b)
        return strips_ok(inside, outside) | (ends & darkening_ends(inside, outside))

    def boxes_ok(l, t, r, b, sides=True):
        """For scalar `l` and arrays `t`, `r`, `b`: the interior is darkened art, the top and
        bottom pass `strips_ok`, and (with `sides`) the left and right pass it, or, for the side
        across from one at the screen's edge, `darkening_ends`."""
        di, ui = _rect(sD, l, t, r, b), _rect(sU, l, t, r, b)
        return ((di + ui >= MIN_CMP) & (di >= INSIDE_DARK * (di + ui))
                & (not sides or (left_ok(l, t, b, r >= hi_x)
                                 & right_ok(r, t, b, l <= lo_x)))
                & strips_ok((l, t, r, t + BAND - 1), (l, t - BAND, r, t - 1))
                & strips_ok((l, b - BAND + 1, r, b), (l, b + 1, r, b + BAND)))

    shift = lambda boxes: [(l + ox, t + oy, r + ox, b + oy) for l, t, r, b in boxes]
    if text:
        return shift(_centred(rgb, ox, oy, lo_x, hi_x, L.shape[1], left, right, top, bottom,
                              bottom_by_reference, boxes_ok))
    if beside is not None:
        bx0, by0, bx1, by1 = beside
        return shift(_snap(D, U, box) for box in
                     _mirrored((max(CLEAR - ox, 0), min(Wf - 1 - CLEAR - ox, L.shape[1] - 1)),
                               (bx0 - ox, by0 - oy, bx1 - ox, by1 - oy),
                               left, right, top, bottom, bottom_by_reference, boxes_ok))

    found = []
    # Per left line, every right line at once: [right line, top or bottom line] masks.
    tl, bl = top_lines[None, :], bottom_lines[None, :]
    for xl, llo, lhi in zip(left.lines, left.lo, left.hi):
        k0 = np.searchsorted(right.lines, xl + MIN_SIDE)
        xrs = right.lines[k0:, None]
        lo = np.minimum(llo, right.lo[k0:, None]) - REACH
        hi = np.maximum(lhi, right.hi[k0:, None]) + REACH
        tok = (tl >= lo) & (tl <= hi) & (top.ok(tl, xl, xrs) | top_by_reference(tl, xl, xrs))
        bok = ((bl >= lo) & (bl <= hi)
               & (bottom.ok(bl, xl, xrs) | bottom_by_reference(bl, xl, xrs)))
        cand = []   # (right line, top, bottom, left side's edges pass, right side's) arrays
        for k in np.flatnonzero(tok.any(1) & bok.any(1)):
            xr = xrs[k, 0]
            T, B = np.meshgrid(top_lines[tok[k]], bottom_lines[bok[k]], indexing="ij")
            tall = B - T >= MIN_H
            T, B = T[tall], B[tall]
            el, er = left.ok(xl, T, B), right.ok(xr, T, B)
            one = el | er
            if one.any():
                cand.append((np.full(int(one.sum()), xr), T[one], B[one], el[one], er[one]))
        if not cand:
            continue
        R, T, B, el, er = (np.concatenate(a) for a in zip(*cand))
        # A tooltip pushed against the screen edge: its far side may pass on the reference alone.
        sides = el & er
        if (need := er & ~el & (R >= hi_x)).any():
            sides[need] = left_ok(xl, T[need], B[need])
        if xl <= lo_x and (need := el & ~er).any():
            sides[need] = right_ok(R[need], T[need], B[need])
        R, T, B = R[sides], T[sides], B[sides]
        if not len(R):
            continue
        good = boxes_ok(xl, T, R, B)
        found += [(int(xl), int(t), int(r), int(b)) for r, t, b in zip(R[good], T[good], B[good])]

    keep = []
    for box in sorted(found, key=lambda b: (b[2] - b[0]) * (b[3] - b[1]), reverse=True):
        if not any(max(abs(x - y) for x, y in zip(box, k)) <= NEAR for k in keep):
            keep.append(box)
    return shift(_snap(D, U, box) for box in keep)


@cache
def _glyphs():
    from deckard import parser          # parser imports this module
    return parser.load_glyphs()


def _centred(rgb, ox, oy, lo_x, hi_x, W, left, right, top, bottom, bottom_by_reference, boxes_ok):
    """Boxes with one side against the screen's edge whose far side, unseen, lies as far out from
    the body text's ink as the near side does (records/decisions.md, "A tooltip pushed against
    the screen edge has its far side placed by centring its text"). Window coordinates; the top
    and bottom are judged along the MIN_SIDE px beside the near side, and the box must pass
    `boxes_ok` without its sides."""
    from deckard import parser
    found = {}                          # box -> its top's and bottom's edge matches
    for v, near_right in [(int(v), True) for v in right.lines if v >= hi_x] + \
                         [(int(v), False) for v in left.lines if v <= lo_x]:
        a, z = (v - MIN_SIDE, v) if near_right else (v, v + MIN_SIDE)
        tops = [int(t) for t in top.lines if top.ok(t, a, z)]
        bottoms = [int(b) for b in bottom.lines if bottom.ok(b, a, z) or bottom_by_reference(b, a, z)]
        l0, r0 = (0, v) if near_right else (v, W - 1)
        for t in tops:
            for b in bottoms:
                if b - t < MIN_H:
                    continue
                try:
                    body, _ = parser._windows(rgb, Tooltip(l0 + ox, t + oy, r0 + ox, b + oy, b + oy))
                except ValueError:
                    continue                # no whole number of lines fits: not a tooltip's rows
                spans = [(g[0][1], g[-1][2]) for names, cls in body
                         if (g := parser._match(cls, names, _glyphs()))]
                if not spans:
                    continue
                x0, x1 = l0 + min(s for s, _ in spans), l0 + max(e for _, e in spans)  # x1 past ink
                l, r = (x0 - (v + 1 - x1), v) if near_right else (v, x1 - 1 + (x0 - v))
                if (r - l >= MIN_SIDE and l >= 0 and r < W
                        and boxes_ok(l, np.array([t]), np.array([r]), np.array([b]), sides=False)[0]):
                    found[(l, t, r, b)] = int(top.counts(t, l, r)[0] + bottom.counts(b, l, r)[0])
    # One tooltip shows at a time; the box whose top and bottom darken most is it.
    return [max(found, key=found.get)] if found else []


def _mirrored(clear, beside, left, right, top, bottom, bottom_by_reference, boxes_ok):
    """The box directly above or below the item `beside` whose one seen side, mirrored about the
    item's centre, gives the other: the top, bottom and seen side are darkening edges, and the
    interior, top and bottom pass `boxes_ok`. The side strips are not checked: the mirrored side
    has nothing to see, and the seen side often lies over the game world, where the reference
    panel's scene differs; the darkening across the seen side's edge proves it. Both sides lie
    within `clear`, the columns CLEAR px inside the frame's edges and inside the window."""
    x0, y0, x1, y1 = beside
    found = {}                  # box -> edge matches along its seen side
    for seen, mirror in ((left, lambda v: (v, x0 + x1 - v)), (right, lambda v: (x0 + x1 - v, v))):
        for v in seen.lines:
            l, r = mirror(int(v))
            if r - l < MIN_SIDE or l < clear[0] or r > clear[1]:
                continue
            tops = [int(t) for t in top.lines if top.ok(t, l, r)]
            bottoms = [int(b) for b in bottom.lines
                       if bottom.ok(b, l, r) or bottom_by_reference(b, l, r)]
            for t in tops:
                for b in bottoms:
                    adjacent = (GAP[0] <= y0 - b <= GAP[1]) or (GAP[0] <= t - y1 <= GAP[1])
                    if (b - t >= MIN_H and adjacent and seen.ok(int(v), t, b)
                            and boxes_ok(l, np.array([t]), np.array([r]), np.array([b]),
                                         sides=False)[0]):
                        found[(l, t, r, b)] = int(seen.counts(int(v), t, b)[0])
    # One tooltip shows at a time; the box whose seen side darkens most is it.
    return [max(found, key=found.get)] if found else []


def _snap(D: np.ndarray, U: np.ndarray, box: tuple[int, int, int, int]) -> tuple[int, int, int, int]:
    """Move each side within SNAP px to the one line where the reference shows darkened art and
    the next line out unchanged art; a side with no such line, or several, stays."""
    l, t, r, b = box
    H, W = D.shape

    def count(vertical, v, a, z):
        if not 0 <= v < (W if vertical else H):
            return 0, 0
        if vertical:
            return int(D[a:z + 1, v].sum()), int(U[a:z + 1, v].sum())
        return int(D[v, a:z + 1].sum()), int(U[v, a:z + 1].sum())

    out = []
    for v, out_step, vertical, a, z in ((l, -1, True, t, b), (t, -1, False, l, r),
                                        (r, 1, True, t, b), (b, 1, False, l, r)):
        cands = []
        for w in range(v - SNAP, v + SNAP + 1):
            di, ui = count(vertical, w, a, z)
            do, uo = count(vertical, w + out_step, a, z)
            if di + ui >= SNAP_MIN and do + uo >= SNAP_MIN and di > 2 * ui and uo > 2 * do:
                cands.append(w)
        out.append(cands[0] if len(cands) == 1 else v)
    return out[0], out[1], out[2], out[3]
