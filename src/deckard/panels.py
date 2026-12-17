"""Names the panels open in a D2R frame: the stash and its tab and page, the character sheet, the
cube, the mercenary screen, the inventory, the skill tree and its tab.

D2R draws its panels pixel for pixel the same each time, so a panel is known by small patches of
it that match exactly. Its anchors are the 16 px patches inside the panel's area that are the same
in every reference frame showing it and differ from every frame that does not; one visible anchor
is enough, which keeps a panel named while a tooltip covers most of it (method: docs/panels.md).
The shared stash's page is read from its "Page n / 5" label, matched whole against a sample of
each page.
"""

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image

ANCHORS = Path(__file__).parent / "data" / "panels.npz"
SIZE = (2560, 1440)    # the frame size the anchors were cut at
P = 16                 # anchor side, px
FLAT = 8               # a patch whose pixel spread is below this matches too easily to anchor
DISTINCT = 10          # mean abs difference from every frame without the panel, per channel
MATCH = 1.0            # mean abs difference that counts as a match; exact renders measure 0
MAX_ANCHORS = 128      # per panel variant, spread evenly over those found
LEFT, RIGHT = (160, 140, 930, 1140), (1630, 140, 2400, 1140)
MENU = (96, 528, 440, 912)   # the character selection screen's Options .. Exit buttons
# The gold amounts differ by character and are no part of a panel's look.
GOLD = [(420, 1020, 670, 1090), (1890, 1010, 2145, 1085)]
PAGE_LABEL = (488, 964, 600, 990)
STASH_TABS = ("personal", "shared", "gems", "materials", "runes")
# The skill tree's three tab buttons, left to right, inside their frames. The lit one's mean
# measures about 80 against about 45 for the others; it counts when at least LIT_TAB times the
# next brightest.
SKILL_TABS = [(1730, 248, 1905, 300), (1930, 248, 2105, 300), (2130, 248, 2305, 300)]
LIT_TAB = 1.4
SKILL_REFS = ["skills-summoning", "skills-poison-and-bone", "skills-curses"]
# Reference screenshot names (samples/references/<name>.png, or a --ref) per panel variant, and
# its area. "mercenary" shows the skill tree on the right, "mercenary-empty" the inventory.
VARIANTS = {
    **{f"stash-{t}": ([f"stash-{t}"], LEFT) for t in STASH_TABS},
    "character": (["character", "character-advanced"], LEFT),
    "cube": (["cube"], LEFT),
    "mercenary": (["mercenary", "mercenary-empty"], LEFT),
    "inventory": ([f"stash-{t}" for t in STASH_TABS] + ["inventory", "cube", "mercenary-empty"],
                  RIGHT),
    "skills": (SKILL_REFS + ["mercenary"], RIGHT),
    "menu": (["menu"], MENU),
}


@dataclass(frozen=True)
class Panels:
    """What is open: `left` is "stash", "character", "cube" or "mercenary", `right` is "inventory"
    or "skills"; `tab` names the stash tab; `page` is the shared stash's page, None where its label
    is covered or unknown; `skill_tab` is the skill tree's lit tab, 0 to 2 from the left, None
    where none stands out; `menu` is the character selection screen, out of the game."""

    left: str | None = None
    right: str | None = None
    tab: str | None = None
    page: int | None = None
    menu: bool = False
    skill_tab: int | None = None


@dataclass(frozen=True)
class Anchors:
    variants: dict[str, tuple[np.ndarray, np.ndarray, np.ndarray]]   # ys, xs, patches
    pages: dict[int, np.ndarray]


def load(path: Path = ANCHORS) -> Anchors:
    with np.load(path) as z:
        variants = {str(v): (z[f"{v}/y"], z[f"{v}/x"], z[f"{v}/patch"]) for v in z["variants"]}
        pages = {int(n): z[f"page/{n}"] for n in z["pages"]}
    return Anchors(variants, pages)


def save(anchors: Anchors, path: Path = ANCHORS) -> None:
    arrays = {"variants": np.array(list(anchors.variants)), "pages": np.array(list(anchors.pages))}
    for v, (ys, xs, patches) in anchors.variants.items():
        arrays |= {f"{v}/y": ys, f"{v}/x": xs, f"{v}/patch": patches}
    arrays |= {f"page/{n}": crop for n, crop in anchors.pages.items()}
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path, **arrays)


def _crop(rgb: np.ndarray, box) -> np.ndarray:
    l, t, r, b = box
    return rgb[t:b, l:r]


def _in_gold(y: int, x: int) -> bool:
    return any(x < r and x + P > l and y < b and y + P > t for l, t, r, b in GOLD)


def build(refs: dict[str, np.ndarray], pages: dict[int, np.ndarray]) -> Anchors:
    """Anchors from reference frames by name (VARIANTS' names, plus any number of frames with no
    panel open, named "none*"), and the page label samples: page number to its frame."""
    for name, (yes, _) in VARIANTS.items():
        missing = [n for n in yes if n not in refs]
        if missing:
            raise ValueError(f"{name}: reference frames missing: {missing}")
    if not any(n.startswith("none") for n in refs):
        raise ValueError("no frame without a panel among the references")
    frames = {n: im.astype(np.int16) for n, im in refs.items()}
    out = {}
    for name, (yes, (l, t, r, b)) in VARIANTS.items():
        no = [n for n in frames if n not in yes]
        found = []
        for y in range(t, b - P + 1, P):
            for x in range(l, r - P + 1, P):
                if _in_gold(y, x):
                    continue
                a = frames[yes[0]][y:y + P, x:x + P]
                if a.std() < FLAT:
                    continue
                if any(not np.array_equal(frames[n][y:y + P, x:x + P], a) for n in yes[1:]):
                    continue
                if min(np.abs(frames[n][y:y + P, x:x + P] - a).mean() for n in no) < DISTINCT:
                    continue
                found.append((y, x))
        if not found:
            raise ValueError(f"{name}: no patch is unique to it")
        pick = [found[i] for i in np.linspace(0, len(found) - 1, min(MAX_ANCHORS, len(found))
                                              ).round().astype(int)]
        out[name] = (np.array([y for y, _ in pick], np.int16), np.array([x for _, x in pick], np.int16),
                     np.stack([refs[yes[0]][y:y + P, x:x + P] for y, x in pick]).astype(np.uint8))
    return Anchors(out, {n: _crop(im, PAGE_LABEL).astype(np.uint8) for n, im in pages.items()})


def _hits(rgb: np.ndarray, ys, xs, patches) -> int:
    cut = np.stack([rgb[y:y + P, x:x + P] for y, x in zip(ys, xs)]).astype(np.int16)
    return int((np.abs(cut - patches).mean((1, 2, 3)) < MATCH).sum())


def detect(rgb: np.ndarray, anchors: Anchors) -> Panels:
    """The panels open in an H x W x 3 uint8 frame. Raises where two panels claim one side."""
    if (rgb.shape[1], rgb.shape[0]) != SIZE:
        raise ValueError(f"frame is {rgb.shape[1]}x{rgb.shape[0]}; anchors are {SIZE[0]}x{SIZE[1]}")
    seen = [v for v, a in anchors.variants.items() if _hits(rgb, *a)]
    left = [v for v in seen if VARIANTS[v][1] == LEFT]
    if len(left) > 1:
        raise ValueError(f"left panel matches more than one look: {left}")
    tab = page = None
    if left and left[0].startswith("stash-"):
        tab = left[0].removeprefix("stash-")
        label = _crop(rgb, PAGE_LABEL)
        if tab == "shared":
            # DXGI capture rounds some pixels one level off a GDI grab of the same picture.
            page = next((n for n, c in anchors.pages.items()
                         if np.abs(label.astype(np.int16) - c).mean() < MATCH), None)
    right = [v for v in seen if VARIANTS[v][1] == RIGHT]
    if len(right) > 1:
        raise ValueError(f"right panel matches more than one look: {right}")
    return Panels(left="stash" if tab else (left[0] if left else None),
                  right=right[0] if right else None, tab=tab, page=page, menu="menu" in seen,
                  skill_tab=lit_tab(rgb) if right == ["skills"] else None)


def lit_tab(rgb: np.ndarray) -> int | None:
    """The skill tree's lit tab, 0 to 2 from the left, or None when none is LIT_TAB times as
    bright as the next (a tooltip over the tabs)."""
    means = [float(_crop(rgb, box).mean()) for box in SKILL_TABS]
    order = sorted(range(len(means)), key=means.__getitem__, reverse=True)
    return order[0] if means[order[0]] >= LIT_TAB * means[order[1]] else None


def _rgb(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="deckard-panels", description=__doc__.splitlines()[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build", help="cut the anchors from reference screenshots")
    b.add_argument("references", type=Path, help="folder of <variant>.png reference screenshots")
    b.add_argument("--ref", type=Path, action="append", default=[],
                   help="a further <variant>.png reference outside that folder; repeatable")
    b.add_argument("--none", type=Path, action="append", required=True,
                   help="a screenshot with no panel open; repeatable")
    b.add_argument("--page", action="append", default=[], metavar="N=PNG",
                   help="a shared stash screenshot on page N with its label uncovered; repeatable")
    s = sub.add_parser("show", help="name the panels in screenshots")
    s.add_argument("images", type=Path, nargs="+")
    a = ap.parse_args(argv)
    if a.cmd == "build":
        refs = {p.stem: _rgb(p) for p in sorted(a.references.glob("*.png")) + a.ref}
        refs |= {f"none-{i}": _rgb(p) for i, p in enumerate(a.none)}
        pages = {int(n): _rgb(Path(f)) for n, f in (s.split("=", 1) for s in a.page)}
        anchors = build(refs, pages)
        save(anchors)
        print(" ".join(f"{v}:{len(ys)}" for v, (ys, _, _) in anchors.variants.items()),
              "pages:", sorted(anchors.pages))
        return 0
    anchors = load()
    for p in a.images:
        print(p.name, detect(_rgb(p), anchors))
    return 0


if __name__ == "__main__":
    sys.exit(main())
