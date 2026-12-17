"""Each class's skill tree, from the vendored skill tables: which skill sits on which tab, row and
column (docs/skills.md).

`uv run deckard-skills <class>` prints a class's tree.
"""

import argparse
import sys
from dataclasses import dataclass
from functools import cache

from deckard import tables

ROWS, COLUMNS, TABS = 6, 3, 3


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


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="deckard-skills", description=__doc__.splitlines()[0])
    ap.add_argument("cls", help="the class name, as the game prints it")
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    for s in tree(args.cls):
        print(f"{s.tab:<24} row {s.row} col {s.column}  {s.name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
