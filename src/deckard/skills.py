"""Each class's skill tree, from the vendored skill tables: which skill sits on which tab, row and
column (docs/skills.md).

`uv run deckard-skills <class>` prints a class's tree; `--build` learns the tree's digits and
`--show` prints the levels read from screenshots.
"""

import argparse
import json
import re
import sys
import tomllib
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import numpy as np
from PIL import Image

from deckard import item, tables

ROWS, COLUMNS, TABS = 6, 3, 3
DATA = Path(__file__).parent / "data"
GRIDS = DATA / "grids.toml"
DIGITS = DATA / "skill_digits.npz"
BLUE = 40          # a digit pixel's blue exceeds its red by more than this
BLUE_MIN = 100     # and is at least this
WHITE = 150        # every channel at least this: white ink
WHITE_MAX = 15     # white pixels a box holds at most without a number: the frame's specks reach 9,
                   # a digit has 50 or more
MISS = 0.12        # a glyph matches a digit when at most this share of their boxes differs


@dataclass(frozen=True)
class Skill:
    name: str       # as the game prints it
    tab: str        # the tab's name, as the game's skill categories give it
    row: int        # 1 at the top of the tree
    column: int     # 1 at the left


@cache
def codes() -> dict[str, str]:
    """The game's class name to its three-letter code in the skill tables."""
    return {v: k.removeprefix("partychar") for k, v in tables.strings().items()
            if k.startswith("partychar")}


def tab_name(code: str, page: int) -> str:
    """A skill page's tab name. `skilldesc` numbers the pages the other way round from the
    categories: page 3 is category 1 (Frozen Armor is page 3, and the Sorceress's category 1 is
    Cold Spells)."""
    key = f"SkillCategory{code[0].upper()}{code[1]}{TABS + 1 - page}"
    name = tables.strings().get(key)
    if name is None:
        raise KeyError(f"no game string {key} for class {code!r} page {page}")
    return name


@cache
def tree(cls: str) -> tuple[Skill, ...]:
    """The class's tree skills, by tab, then row, then column. Raises KeyError for a class the
    tables do not know."""
    if cls not in codes():
        raise KeyError(f"class {cls!r} is not one of {sorted(codes())}")
    code = codes()[cls]
    desc = {d["skilldesc"]: d for d in tables.table("skilldesc").values() if "skilldesc" in d}
    strings = tables.strings()
    out = []
    for row in tables.table("skills").values():
        d = desc.get(row.get("skilldesc"))
        if row.get("charclass") != code or not d or not d.get("SkillPage"):
            continue
        out.append(Skill(strings[d["str name"]], tab_name(code, d["SkillPage"]),
                         d["SkillRow"], d["SkillColumn"]))
    return tuple(sorted(out, key=lambda s: (tabs(cls).index(s.tab), s.row, s.column)))


@cache
def tabs(cls: str) -> tuple[str, ...]:
    """The class's three tab names, by category number."""
    code = codes()[cls]
    return tuple(tab_name(code, TABS + 1 - n) for n in range(1, TABS + 1))


def shown(cls: str, index: int) -> dict[tuple[int, int], str]:
    """The skills of the tab at screen position `index` (0 at the left), by (row, column). The
    leftmost tab is `skilldesc` page 3 for every class sampled; the Warlock's tabs, unlike the
    others', are labelled in the other order (docs/skills.md)."""
    code = codes()[cls]
    page = TABS - index
    desc = {d["skilldesc"]: d for d in tables.table("skilldesc").values() if "skilldesc" in d}
    strings = tables.strings()
    out = {}
    for row in tables.table("skills").values():
        d = desc.get(row.get("skilldesc"))
        if row.get("charclass") == code and d and d.get("SkillPage") == page:
            out[(d["SkillRow"], d["SkillColumn"])] = strings[d["str name"]]
    return out


ALL_SKILLS = {"ModStr3k", "strModAllSkillLevels"}     # "+N to All Skills" keys
SINGLE = "ItemModifierClassSkill"                      # "+N to <skill> (<class> Only)"
SINGLE_LINE = re.compile(r"[+-]\d+ to (.+) \((\w+) Only\)")
HANDS = ("right hand", "left hand")


def _tab_of(key: str, cls: str) -> str:
    """The class's tab a "+N to <tab> Skills" line names: the tab sharing the most of its words.
    The line's words differ from the tab's ("Cold Skills" for Cold Spells, "Masteries" for
    Combat Masteries)."""
    words = set(tables.strings()[key].split()) - {"%+d", "+%d", "to", "Skills"}
    named = lambda tab: set(tab.split()) - {"Skills"}
    score = lambda tab: len(words & named(tab)) / len(words | named(tab))
    best = max(tabs(cls), key=score)
    if not score(best):
        raise ValueError(f"{key} names no {cls} tab")
    return best


def bonus(cls: str, skill: Skill, record: dict) -> int:
    """The levels the item's `+skills` lines add to one of the class's skills."""
    n = 0
    for roll in record["rolls"]:
        key, line = roll["key"], roll["line"]
        if key in ALL_SKILLS:
            n += roll["value"]
        elif key in item._CLASS_SKILL_KEYS and f"{cls} Skill" in line:
            n += roll["value"]
        elif key.startswith("StrSklTabItem") and line.endswith(f"({cls} Only)") \
                and _tab_of(key, cls) == skill.tab:
            n += roll["value"]
        elif key == SINGLE and (m := SINGLE_LINE.fullmatch(line)) \
                and (m[1], m[2]) == (skill.name, cls):
            n += roll["value"]
    return n


def bonus_items(stored: dict, who: tuple, active: str | None) -> list[dict]:
    """The items whose `+skills` the tree's levels include (records/decisions.md, "Hard points
    subtract worn gear in the active weapon set and inventory charms"): equipped items, of the
    hands only those of weapon set `active`, and the inventory's charms. `stored` is
    Store.tabs(), `who` (account, realm, character)."""
    if active is None:
        raise ValueError(f"{who[2]}: no weapon set has been seen active")
    if (*who, "inventory", "") not in stored:
        raise ValueError(f"{who[2]}: the inventory has not been read")
    worn = [rec for slot, (rec, _) in stored.get((*who, "equipped", ""), {}).items()
            if not slot.startswith(HANDS) or slot.endswith(f" {active}")]
    charms = [rec for rec, _ in stored[(*who, "inventory", "")].values()
              if rec["base"].endswith(" Charm")]
    return worn + charms


def hard_points(cls: str, levels: dict[str, int], items: list[dict]) -> dict[str, int]:
    """Each skill's level less the `items`' `+skills` for it. An unidentified item, whose lines
    are unknown, raises with its base; so does a skill left below 1, since the tree prints no
    number for a skill without hard points."""
    for record in items:
        if not record["name"]:
            raise ValueError(f"an unidentified {record['base']} hides its +skills")
    by_name = {s.name: s for s in tree(cls)}
    out = {}
    for name, n in levels.items():
        out[name] = n - sum(bonus(cls, by_name[name], r) for r in items)
        if out[name] < 1:
            raise ValueError(f"{name}: level {n} less item +skills leaves {out[name]}")
    return out


def boxes(path: Path = GRIDS) -> dict[tuple[int, int], tuple[int, int, int, int]]:
    """Each number box of the tree by (row, column), from 1: (x0, y0, x1, y1), ends exclusive."""
    g = tomllib.loads(path.read_text(encoding="utf-8"))["skill_tree"]
    w, h = g["size"]
    return {(r, c): (x, y, x + w, y + h) for r, y in enumerate(g["rows"], 1)
            for c, x in enumerate(g["columns"], 1)}


def _glyphs(rgb: np.ndarray, box) -> list[np.ndarray]:
    """The box's blue glyphs, left to right, each cut to its inked rows and columns. A box with
    no blue but white ink raises: the tree prints a number in white that this reader has no
    templates for."""
    x0, y0, x1, y1 = box
    w = rgb[y0:y1, x0:x1].astype(np.int16)
    blue = (w[..., 2] - w[..., 0] > BLUE) & (w[..., 2] >= BLUE_MIN)
    if not blue.any():
        if np.count_nonzero(w.min(axis=2) >= WHITE) > WHITE_MAX:
            raise ValueError(f"the skill box at {box} holds white ink, not a blue number")
        return []
    out, start = [], None
    for i, v in enumerate(list(blue.any(axis=0)) + [False]):
        if v and start is None:
            start = i
        if not v and start is not None:
            g = blue[:, start:i]
            rows = np.flatnonzero(g.any(axis=1))
            out.append(g[rows[0]:rows[-1] + 1])
            start = None
    return out


def _miss(a: np.ndarray, b: np.ndarray) -> float:
    """The share of the two glyphs' common box, top-left aligned, where they differ."""
    h, w = max(a.shape[0], b.shape[0]), max(a.shape[1], b.shape[1])
    pa, pb = np.zeros((h, w), bool), np.zeros((h, w), bool)
    pa[:a.shape[0], :a.shape[1]], pb[:b.shape[0], :b.shape[1]] = a, b
    return np.count_nonzero(pa != pb) / (h * w)


def level(rgb: np.ndarray, box, digits: dict[str, np.ndarray]) -> int:
    """The level printed in one box; 0 for an empty box. A glyph no digit matches raises."""
    text = ""
    for g in _glyphs(rgb, box):
        miss, d = min((_miss(g, t), d) for d, t in digits.items())
        if miss > MISS:
            raise ValueError(f"the skill box at {box} holds a glyph no digit matches")
        text += d
    return int(text) if text else 0


def read(rgb: np.ndarray, digits, covered=()) -> dict[tuple[int, int], int]:
    """The level in every box of the shown tab that no `covered` box (x0, y0, x1, y1) overlaps."""
    over = lambda a, b: a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]
    return {rc: level(rgb, box, digits) for rc, box in boxes().items()
            if not any(over(box, c) for c in covered)}


def learn(frames: dict[str, np.ndarray], expected: dict[str, dict[str, int]]) -> dict[str, np.ndarray]:
    """One template per digit, the commonest cut of it in the boxes whose levels were checked;
    every checked box must then read back."""
    cuts: dict[str, dict[bytes, tuple[np.ndarray, int]]] = {}
    at = boxes()
    for name, levels in expected.items():
        for rc, n in levels.items():
            glyphs = _glyphs(frames[name], at[tuple(map(int, rc.split(",")))])
            if len(glyphs) != len(str(n)):
                raise ValueError(f"{name} {rc}: {len(glyphs)} glyphs for level {n}")
            for d, g in zip(str(n), glyphs):
                key = g.tobytes() + bytes(g.shape)
                t, k = cuts.setdefault(d, {}).get(key, (g, 0))
                cuts[d][key] = (t, k + 1)
    out = {d: max(forms.values(), key=lambda f: f[1])[0] for d, forms in sorted(cuts.items())}
    missing = set("0123456789") - set(out)
    if missing:
        raise ValueError(f"no sample of digit(s) {''.join(sorted(missing))}")
    wrong = [f"{name} {rc}: read {got}, checked {levels.get(f'{rc[0]},{rc[1]}', 0)}"
             for name, levels in expected.items()
             for rc, got in read(frames[name], out).items()
             if got != levels.get(f"{rc[0]},{rc[1]}", 0)]
    if wrong:
        raise ValueError("learned digits misread:\n  " + "\n  ".join(wrong))
    return out


def load(path: Path = DIGITS) -> dict[str, np.ndarray]:
    with np.load(path) as z:
        return {d: z[d] for d in z.files}


def _rgb(path: Path) -> np.ndarray:
    return np.asarray(Image.open(path).convert("RGB"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="deckard-skills", description=__doc__.splitlines()[0])
    ap.add_argument("cls", nargs="?", help="the class name, as the game prints it")
    ap.add_argument("--build", nargs=2, type=Path, metavar=("EXPECTED", "FOLDER"),
                    help="learn the digits from skills.json and its folder of <name>.png")
    ap.add_argument("--show", nargs="+", type=Path, metavar="PNG",
                    help="print the levels read from skill tree screenshots")
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    if args.build:
        expected, folder = json.loads(args.build[0].read_text(encoding="utf-8")), args.build[1]
        frames = {k: _rgb(folder / f"{k}.png") for k in expected}
        np.savez_compressed(DIGITS, **learn(frames, expected))
        print(f"wrote {DIGITS}")
    for p in args.show or []:
        print(p.name, {f"{r},{c}": n for (r, c), n in read(_rgb(p), load()).items() if n})
    if args.cls:
        for s in tree(args.cls):
            print(f"{s.tab:<24} row {s.row} col {s.column}  {s.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
