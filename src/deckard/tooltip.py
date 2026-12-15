"""Finds item tooltips in a D2R frame by their one-pixel neutral grey frame.

A framed tooltip has a top and bottom border, a left and right border, and one divider row above
the click hints. Some tooltips are drawn with no frame; `find` does not return those.
"""

from dataclasses import dataclass

import numpy as np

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


def find(rgb: np.ndarray) -> list[Tooltip]:
    """Framed tooltips in an H x W x 3 uint8 frame."""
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
