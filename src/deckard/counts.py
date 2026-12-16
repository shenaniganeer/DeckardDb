"""Reads the Gems, Materials and Runes tabs whole: each item type has a fixed slot
(`data/slots.toml`) and its count is printed in small white digits at the slot's bottom right; a
slot with none shows no count (records/decisions.md, "The Gems, Materials and Runes tabs are read
whole from their slots and printed counts"; method: docs/capture.md).

The digits are drawn pure white, pixel for pixel the same each time, over the item's icon. They are
learned from slots whose counts the user checked (`samples/expected/counts.json`) into
`data/digits.npz`, and read right to left from the slot's corner.
"""

import argparse
import json
import sys
import tomllib
from pathlib import Path

import numpy as np
from PIL import Image

DATA = Path(__file__).parent / "data"
SLOTS = DATA / "slots.toml"
DIGITS = DATA / "digits.npz"
WHITE = 230          # every channel at least this is digit ink
BAND = (23, 2)       # the digits sit between these many rows above the slot's bottom edge
REACH = 44           # the count is read within this many columns left of the slot's right edge
PAST = 3             # and this many right of it: the Materials tab's statue and shard counts touch
                     # or cross the slot's frame
EDGE = 10            # a count's last digit ends within this many columns of the slot's right edge
GAP = 9              # at most this many blank columns between two digits of one count
SLACK = 3            # columns of icon a digit's inked run may reach past the digit
MISS = 0.12          # a digit matches when at most this share of its box differs
SPECK = 6            # an inked column run with fewer white pixels is no digit


def slots(path: Path = SLOTS) -> dict[str, dict[str, tuple[int, int, int, int]]]:
    """Each fixed tab's named slots: {tab: {item: (x0, y0, x1, y1)}}."""
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    data.pop("unnamed", None)
    return {tab: {item: tuple(b) for item, b in s.items()} for tab, s in data.items()}


def unnamed(path: Path = SLOTS) -> dict[str, list[str]]:
    """Each fixed tab's slots whose item is not yet named: {tab: [what the slot shows]}."""
    data = tomllib.loads(path.read_text(encoding="utf-8")).get("unnamed", {})
    return {tab: list(s) for tab, s in data.items()}


def _band(rgb: np.ndarray, box) -> np.ndarray:
    """The white-ink mask of the strip the slot's count is printed in, right edge last."""
    x0, y0, x1, y1 = box
    strip = rgb[y1 - BAND[0]:y1 - BAND[1] + 1, max(x0, x1 - REACH):x1 + PAST + 1]
    return strip.min(axis=2) >= WHITE


def _runs(mask: np.ndarray) -> list[tuple[int, int]]:
    """Inked column runs, right to left, as (left, right) inclusive; a run of fewer than SPECK
    white pixels is a glint of the icon and is skipped."""
    ink = mask.any(axis=0)
    out, right = [], None
    for x in range(len(ink) - 1, -2, -1):
        if x >= 0 and ink[x] and right is None:
            right = x
        if (x < 0 or not ink[x]) and right is not None:
            if np.count_nonzero(mask[:, x + 1:right + 1]) >= SPECK:
                out.append((x + 1, right))
            right = None
    return out


def _trim(cut: np.ndarray) -> np.ndarray:
    """A digit's cut, down to its tallest block of inked rows: slots differ by a row in where the
    count sits, and a stray icon pixel above or below is no part of the digit."""
    ink = cut.any(axis=1)
    best, start = (0, 0), None
    for y, v in enumerate(list(ink) + [False]):
        if v and start is None:
            start = y
        if not v and start is not None:
            best = max(best, (y - start, start)); start = None
    h, y0 = best
    return cut[y0:y0 + h]


def learn(frames: dict[str, np.ndarray], expected: dict[str, dict[str, int]],
          tabs: dict | None = None) -> dict[str, np.ndarray]:
    """Cuts one template per digit from slots with a checked count. Every cut of a digit must be
    identical; a disagreement raises with the slots that differ."""
    tabs = tabs or slots()
    cuts: dict[str, dict[bytes, tuple[np.ndarray, list[str]]]] = {}
    for name, counts in expected.items():
        tab = name.removeprefix("stash-")
        for item, n in counts.items():
            if not n:
                continue
            mask = _band(frames[name], tabs[tab][item])
            runs = _runs(mask)
            text = str(n)
            if len(runs) < len(text):
                raise ValueError(f"{name} {item}: {len(runs)} inked runs for count {text}")
            for d, (l, r) in zip(reversed(text), runs):
                t = _trim(mask[:, l:r + 1])
                cuts.setdefault(d, {}).setdefault(t.tobytes() + bytes([t.shape[1]]), (t, []))[1] \
                    .append(f"{name} {item}")
    # A digit's cuts differ by a few pixels where the icon shows through or the count sits a pixel
    # over; the commonest cut is its template, and every checked count must then read back.
    out = {d: max(forms.values(), key=lambda f: len(f[1]))[0] for d, forms in sorted(cuts.items())}
    missing = set("0123456789") - set(out)
    if missing:
        raise ValueError(f"no sample of digit(s) {''.join(sorted(missing))}")
    wrong = []
    for name, counts in expected.items():
        for item, n in counts.items():
            try:
                got = count(frames[name], tabs[name.removeprefix("stash-")][item], out)
            except ValueError as e:
                got = str(e)
            if got != n:
                wrong.append(f"{name} {item}: read {got}, checked {n}")
    if wrong:
        raise ValueError("learned digits misread:\n  " + "\n  ".join(wrong))
    return out


def load(path: Path = DIGITS) -> dict[str, np.ndarray]:
    with np.load(path) as z:
        return {d: z[d] for d in z.files}


def _match(mask: np.ndarray, right: int, digits) -> tuple[str, int] | None:
    """The digit ending at column `right`, or up to SLACK columns left of it where the icon shows
    beside the digit, and its left edge. Of the digits that fit, the one covering the most ink
    wins, so a 1 is not read from the upright of a 4."""
    best = None
    for d, t in digits.items():
        h, w = t.shape
        for r in range(right, right - SLACK - 1, -1):
            left = r - w + 1
            if left < 0:
                break
            for y in range(mask.shape[0] - h + 1):
                win = mask[y:y + h, left:r + 1]
                miss = np.count_nonzero(win != t) / t.size
                key = (np.count_nonzero(win & t), -miss)
                if miss <= MISS and (best is None or key > best[0]):
                    best = (key, d, left)
    return best and (best[1], best[2])


def count(rgb: np.ndarray, box, digits) -> int:
    """The count printed on one slot; 0 where it shows none. Ink that is not a digit at the corner
    raises: the slot is covered or the frame is not the tab."""
    mask = _band(rgb, box)
    runs = _runs(mask)
    if not runs:
        return 0
    right, text = runs[0][1], ""
    if right < mask.shape[1] - 1 - EDGE:
        return 0                    # ink only well left of the corner is the icon's, not a count
    while True:
        m = _match(mask, right, digits)
        if m is None:
            break
        text = m[0] + text
        rest = _runs(mask[:, :m[1]])
        if not rest or rest[0][1] < m[1] - 1 - GAP:
            break
        right = rest[0][1]
    if not text:
        raise ValueError(f"unreadable count at {box}")
    return int(text)


def overlaps(a, b) -> bool:
    return a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]


def read(rgb: np.ndarray, tab: str, digits, covered=(), tabs: dict | None = None) -> dict[str, int]:
    """The count of every slot on a fixed tab that no `covered` box (x0, y0, x1, y1) overlaps:
    {item: count}. A tooltip darkens the slots under it, which would read as none."""
    tabs = tabs or slots()
    return {item: count(rgb, box, digits) for item, box in tabs[tab].items()
            if not any(overlaps(box, c) for c in covered)}


def _rgb(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB"))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="deckard-counts", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="learn the digits from checked counts")
    b.add_argument("expected", type=Path, help="counts.json: {reference name: {item: count}}")
    b.add_argument("references", type=Path, help="folder of <reference name>.png")
    s = sub.add_parser("show", help="print the counts read from screenshots of a fixed tab")
    s.add_argument("tab", choices=["gems", "materials", "runes"])
    s.add_argument("png", type=Path, nargs="+")
    a = ap.parse_args(argv)
    if a.cmd == "build":
        expected = {k: v for k, v in json.loads(a.expected.read_text(encoding="utf-8")).items()
                    if not k.startswith("_")}
        frames = {k: _rgb(a.references / f"{k}.png") for k in expected}
        np.savez_compressed(DIGITS, **learn(frames, expected))
        print(f"wrote {DIGITS}")
    else:
        digits = load()
        for p in a.png:
            print(p.name, json.dumps(read(_rgb(p), a.tab, digits)))


if __name__ == "__main__":
    sys.exit(main())
