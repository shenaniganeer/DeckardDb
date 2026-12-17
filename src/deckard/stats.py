"""A character's advanced stats, added up from the stat lines of the items it wears and the charms
it carries, with the set bonuses its worn pieces earn (docs/stats.md; records/decisions.md, "An
item record holds every stat line its tooltip prints").

`uv run deckard-stats <character>` prints the figures for each weapon set.
"""

import argparse
import sys
import tomllib
from functools import cache
from pathlib import Path

from deckard import tables
from deckard.store import Store

FIGURES = Path(__file__).parent / "data" / "stats.toml"
WEAPON_SETS = ("I", "II")
HANDS = ("right hand", "left hand")    # equipment slots stored with their weapon set: "left hand II"
SET_PIECES = 5                          # setitems' aprop1-5, sets' PCode2-5
FULL_SET = 8                            # sets' FCode1-8


class StatsError(ValueError):
    """An item the totals cannot count; the message names every one."""


@cache
def figures() -> dict[str, tuple[str, ...]]:
    """Each figure's label and the itemstatcost stats that add into it."""
    raw = tomllib.loads(FIGURES.read_text(encoding="utf-8"))["figures"]
    isc = {st["Stat"] for st in tables.table("itemstatcost").values()}
    unknown = [s for stats in raw.values() for s in stats if s not in isc]
    if unknown:
        raise KeyError(f"{FIGURES.name} names stats itemstatcost lacks: {unknown}")
    return {label: tuple(stats) for label, stats in raw.items()}


@cache
def _stat_figure() -> dict[str, str]:
    out: dict[str, str] = {}
    for label, stats in figures().items():
        for s in stats:
            if s in out:
                raise KeyError(f"stat {s} adds into both {out[s]!r} and {label!r}")
            out[s] = label
    return out


@cache
def _keys() -> tuple[dict[str, set[str]], dict[str, set[str]], frozenset[str]]:
    """(figures a stat's own string writes, figures a group string writes, the negative strings
    that print the magnitude) by game string key."""
    single: dict[str, set[str]] = {}
    group: dict[str, set[str]] = {}
    neg = set()
    for st in tables.table("itemstatcost").values():
        label = _stat_figure().get(st.get("Stat"))
        if label is None:
            continue
        for f in ("descstrpos", "descstrneg"):
            if st.get(f):
                single.setdefault(st[f], set()).add(label)
        for f in ("dgrpstrpos", "dgrpstrneg"):
            if st.get(f):
                group.setdefault(st[f], set()).add(label)
        if st.get("descstrneg") and st["descstrneg"] != st.get("descstrpos"):
            neg.add(st["descstrneg"])
    return single, group, frozenset(neg)


def _line(s: dict, where: str) -> list[tuple[str, int]]:
    """(figure, value) for each figure a stored stat line adds into; [] for a line that adds
    into none."""
    if s["key"] is None:
        raise StatsError(f"{where}: no game string writes {s['line']!r}")
    single, group, neg = _keys()
    labels = single.get(s["key"]) or group.get(s["key"], set())
    if not labels:
        return []
    if len(single.get(s["key"], ())) > 1:
        raise StatsError(f"{where}: {s['line']!r} could add into {sorted(labels)}")
    if len(s["value"]) != 1:
        raise StatsError(f"{where}: {s['line']!r} holds {len(s['value'])} numbers, not one")
    v = -s["value"][0] if s["key"] in neg else s["value"][0]
    return [(label, v) for label in sorted(labels)]


def _prop(code: str, lo: int, hi: int, where: str) -> list[tuple[str, int]]:
    """(figure, value) for each figure a set bonus prop adds into."""
    p = tables.table("properties").get(code) or {}
    stats = [p[f"stat{i}"] for i in range(1, 8) if p.get(f"stat{i}")]
    labels = [_stat_figure()[s] for s in stats if s in _stat_figure()]
    if not labels:
        return []
    if any(s.endswith("_perlevel") for s in stats):
        raise StatsError(f"{where}: bonus {code} grows with the character's level")
    if lo != hi:
        raise StatsError(f"{where}: bonus {code} rolls {lo}-{hi}")
    return [(label, lo) for label in labels]


@cache
def _set_items() -> dict[str, dict]:
    out: dict[str, dict] = {}
    for row in tables.table("setitems").values():
        if row.get("index"):
            if row["index"] in out:
                raise KeyError(f"two setitems rows are named {row['index']!r}")
            out[row["index"]] = row
    return out


@cache
def _sets() -> dict[str, tuple[dict, int]]:
    """Each set's row and how many pieces it has."""
    sizes: dict[str, int] = {}
    for row in _set_items().values():
        sizes[row["set"]] = sizes.get(row["set"], 0) + 1
    return {row["index"]: (row, sizes.get(row["index"], 0))
            for row in tables.table("sets").values() if row.get("index")}


def _set_bonuses(pieces: list[str]) -> list[tuple[str, int]]:
    """(figure, value) the worn set pieces' partial bonuses and their sets' bonuses give."""
    out = []
    worn: dict[str, int] = {}
    for name in pieces:
        set_name = _set_items()[name]["set"]
        worn[set_name] = worn.get(set_name, 0) + 1
    for name in pieces:
        row = _set_items()[name]
        n = worn[row["set"]]
        props = [k for k in range(1, SET_PIECES + 1) for s in "ab" if row.get(f"aprop{k}{s}")]
        if row.get("add func") == 1 and props:
            raise StatsError(f"{name}: its bonuses depend on which other pieces are worn")
        for k in range(1, min(n - 1, SET_PIECES) + 1):
            for s in "ab":
                if row.get(f"aprop{k}{s}"):
                    out += _prop(row[f"aprop{k}{s}"], row.get(f"amin{k}{s}", 0),
                                 row.get(f"amax{k}{s}", 0), name)
    for set_name, n in worn.items():
        row, size = _sets()[set_name]
        for k in range(2, min(n, SET_PIECES) + 1):
            for s in "ab":
                if row.get(f"PCode{k}{s}"):
                    out += _prop(row[f"PCode{k}{s}"], row.get(f"PMin{k}{s}", 0),
                                 row.get(f"PMax{k}{s}", 0), set_name)
        if n == size:
            for k in range(1, FULL_SET + 1):
                if row.get(f"FCode{k}"):
                    out += _prop(row[f"FCode{k}"], row.get(f"FMin{k}", 0),
                                 row.get(f"FMax{k}", 0), set_name)
    return out


@cache
def _is_charm(code: str) -> bool:
    row = tables.table("misc").get(code)
    types = tables.table("itemtypes")
    todo = [row["type"]] if row and row.get("type") else []
    while todo:
        t = todo.pop()
        if t == "char":
            return True
        r = types.get(t) or {}
        todo += [r[e] for e in ("Equiv1", "Equiv2") if r.get(e)]
    return False


def counted(tabs: dict, account: str, realm: str, character: str,
            weapon_set: str) -> list[tuple[str, dict]]:
    """(where, record) for each item whose stats count: the equipped pieces, with only the
    hands of the weapon set, and the charms in the inventory. `tabs` is `Store.tabs()`."""
    if weapon_set not in WEAPON_SETS:
        raise ValueError(f"weapon set {weapon_set!r} is not one of {WEAPON_SETS}")
    out = []
    for cell, (rec, _) in sorted(tabs.get((account, realm, character, "equipped", ""), {}).items()):
        hand = next((h for h in HANDS if cell.startswith(h + " ")), None)
        if hand is None or cell == f"{hand} {weapon_set}":
            out.append((cell, rec))
    for cell, (rec, _) in sorted(tabs.get((account, realm, character, "inventory", ""), {}).items()):
        if _is_charm(rec["code"]):
            out.append((f"inventory {cell}", rec))
    return out


def items(tabs: dict, account: str, realm: str, character: str,
          weapon_set: str) -> dict[str, int]:
    """Each figure's total from the counted items and the set bonuses they earn. Raises
    StatsError naming every item it cannot count."""
    totals = dict.fromkeys(figures(), 0)
    problems, pieces = [], []
    for where, rec in counted(tabs, account, realm, character, weapon_set):
        label = f"{rec['name'] or rec['base']} ({where})"
        if rec.get("unidentified"):
            problems.append(f"{label}: unidentified")
            continue
        if "stats" not in rec:
            problems.append(f"{label}: read before stat lines were kept; hover it again")
            continue
        if rec["rarity"] == "set":
            pieces.append(rec["name"])
        for s in rec["stats"]:
            try:
                for fig, v in _line(s, label):
                    totals[fig] += v
            except StatsError as e:
                problems.append(str(e))
    try:
        for fig, v in _set_bonuses(pieces):
            totals[fig] += v
    except StatsError as e:
        problems.append(str(e))
    if problems:
        raise StatsError(f"{character}'s stats cannot be totalled:\n" + "\n".join(problems))
    return totals


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="deckard-stats", description=__doc__.splitlines()[0])
    ap.add_argument("character", help="the character's name, as stored")
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    store = Store()
    tabs = store.tabs()
    store.close()
    found = sorted({k[:2] for k in tabs if k[2] == args.character})
    if len(found) != 1:
        print(f"{args.character} is stored under {len(found)} accounts and realms: {found}",
              file=sys.stderr)
        return 1
    account, realm = found[0]
    try:
        by_set = {ws: items(tabs, account, realm, args.character, ws) for ws in WEAPON_SETS}
    except StatsError as e:
        print(e, file=sys.stderr)
        return 1
    print(f"{args.character} ({account}, {realm})  weapon set " + "  ".join(WEAPON_SETS))
    for label in figures():
        values = [by_set[ws][label] for ws in WEAPON_SETS]
        if any(values):
            print(f"{label:<30}" + "".join(f"{v:>6}" for v in values))
    return 0


if __name__ == "__main__":
    sys.exit(main())
