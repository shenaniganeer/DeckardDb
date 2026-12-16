"""Finds item tooltips in a D2R frame.

A framed tooltip has a one-pixel neutral grey top and bottom border, a left and right border, and
one divider row above the click hints. A tooltip drawn with no frame is found by the darkening it
lays over the panel, checked against a screenshot of the same panel with no tooltip
(method: docs/tooltip.md).
"""

from collections import defaultdict
from dataclasses import dataclass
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
    out = list(framed)
    for l, t, r, b in _frameless(rgb, references):
        if not any(l <= f.right and f.left <= r and t <= f.bottom and f.top <= b for f in framed):
            out.append(Tooltip(l, t, r, b, b))
    if not out and beside is not None:
        out = [Tooltip(l, t, r, b, b) for l, t, r, b in _frameless(rgb, references, beside)]
    return out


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


def _brightness(rgb: np.ndarray) -> np.ndarray:
    return rgb.astype(np.float32).mean(2)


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


def _frameless(rgb: np.ndarray, references: dict[str, np.ndarray],
               beside: tuple[int, int, int, int] | None = None) -> list[tuple[int, int, int, int]]:
    """Frameless tooltip boxes; given `beside`, only boxes with one side mirrored (see `find`)."""
    L = _brightness(rgb)
    shape = next(iter(references.values())).shape
    if L.shape != shape:
        raise ValueError(f"frame is {L.shape[1]}x{L.shape[0]}; references are {shape[1]}x{shape[0]}")

    # The reference is the panel the frame matches most, counted on every fourth pixel.
    def same(R, step):
        Rs, Ls = R[::step, ::step], L[::step, ::step]
        return (Rs >= REF_MIN) & (np.abs(Ls / np.maximum(Rs, 1) - 1) < SAME)

    R = max(references.values(), key=lambda R: int(same(R, 4).sum()))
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
        W = sD.shape[1] - 1
        return ((di + ui >= MIN_CMP) & (di >= INSIDE_DARK * (di + ui))
                & (not sides or (left_ok(l, t, b, r >= W - 1 - AT_EDGE)
                                 & right_ok(r, t, b, l <= AT_EDGE)))
                & strips_ok((l, t, r, t + BAND - 1), (l, t - BAND, r, t - 1))
                & strips_ok((l, b - BAND + 1, r, b), (l, b + 1, r, b + BAND)))

    if beside is not None:
        return _mirrored(L.shape[1], beside, left, right, top, bottom, bottom_by_reference, boxes_ok)

    W = L.shape[1]
    found = []
    # Per left line, every right line at once: [right line, top or bottom line] masks.
    tl, bl = top.lines[None, :], bottom.lines[None, :]
    for xl, llo, lhi in zip(left.lines, left.lo, left.hi):
        k0 = np.searchsorted(right.lines, xl + MIN_SIDE)
        xrs = right.lines[k0:, None]
        lo = np.minimum(llo, right.lo[k0:, None]) - REACH
        hi = np.maximum(lhi, right.hi[k0:, None]) + REACH
        tok = (tl >= lo) & (tl <= hi) & top.ok(tl, xl, xrs)
        bok = ((bl >= lo) & (bl <= hi)
               & (bottom.ok(bl, xl, xrs) | bottom_by_reference(bl, xl, xrs)))
        cand = []   # (right line, top, bottom, left side's edges pass, right side's) arrays
        for k in np.flatnonzero(tok.any(1) & bok.any(1)):
            xr = xrs[k, 0]
            T, B = np.meshgrid(top.lines[tok[k]], bottom.lines[bok[k]], indexing="ij")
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
        if (need := er & ~el & (R >= W - 1 - AT_EDGE)).any():
            sides[need] = left_ok(xl, T[need], B[need])
        if xl <= AT_EDGE and (need := el & ~er).any():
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
    return [_snap(D, U, box) for box in keep]


def _mirrored(W, beside, left, right, top, bottom, bottom_by_reference, boxes_ok):
    """The box directly above or below the item `beside` whose one seen side, mirrored about the
    item's centre, gives the other: the top, bottom and seen side are darkening edges, and the
    interior, top and bottom pass `boxes_ok`. The side strips are not checked: the mirrored side
    has nothing to see, and the seen side often lies over the game world, where the reference
    panel's scene differs; the darkening across the seen side's edge proves it."""
    x0, y0, x1, y1 = beside
    found = {}                  # box -> edge matches along its seen side
    for seen, mirror in ((left, lambda v: (v, x0 + x1 - v)), (right, lambda v: (x0 + x1 - v, v))):
        for v in seen.lines:
            l, r = mirror(int(v))
            if r - l < MIN_SIDE or l < CLEAR or r > W - 1 - CLEAR:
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
