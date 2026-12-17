"""A character's advanced stats, added up from the stat lines of the items it wears and the charms
it carries, with the set bonuses its worn pieces earn (docs/stats.md; records/decisions.md, "An
item record holds every stat line its tooltip prints").

`uv run deckard-stats <character>` prints the figures for each weapon set.
"""

import argparse
import re
import sys
import tomllib
from functools import cache
from pathlib import Path

from deckard import skills, tables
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


SKILL_KEYS = ("ItemModifierClassSkill", "ItemModifierNonClassSkill")   # "+3 to Bone Spear"
ALL_SKILLS = "ModStr3k"                                                 # "+2 to All Skills"


def _norm(s: str) -> str:
    return " ".join(s.split()).lower()


def _wording(key: str) -> str:
    """A game string's words without its number placeholder: several keys print one wording
    ("ModStre8o" and "StrSklTabItem7" are both "+%d to Poison and Bone Skills")."""
    return _norm(re.sub(r"%\+?d|\+", "", tables.strings().get(key, "")))


@cache
def _wordings() -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for key in tables.strings():
        out.setdefault(_wording(key), []).append(key)
    return out


@cache
def _class_keys(cls: str) -> tuple[frozenset[str], dict[str, str]]:
    """The string keys that write the class's all-skills lines, and those that write its tab
    lines with the tab each names."""
    row = tables.table("charstats")[cls]
    alls = frozenset(k for key in (row["StrAllSkills"], ALL_SKILLS)
                     for k in _wordings()[_wording(key)])
    tabs = {}
    for i in range(1, skills.TABS + 1):
        wording = _wording(row[f"StrSkillTab{i}"])
        named = [t for t in skills.tabs(cls) if _norm(t) in wording]
        if len(named) != 1:
            raise KeyError(f"{cls}'s tab string {row[f'StrSkillTab{i}']} names {len(named)} tabs")
        tabs |= dict.fromkeys(_wordings()[wording], named[0])
    return alls, tabs


def _line_skills(rec: dict, where: str, cls: str) -> list[tuple[str, str, int]]:
    """(kind, what, levels) for each +skills line of a record: kind "all", "tab" (what is the
    tab) or "skill" (what is the skill, lower case)."""
    all_keys, tab_keys = _class_keys(cls)
    out = []
    for s in rec["stats"]:
        kind = ("all" if s["key"] in all_keys else "tab" if s["key"] in tab_keys
                else "skill" if s["key"] in SKILL_KEYS else None)
        if kind is None:
            continue
        if len(s["value"]) != 1 or (kind == "skill" and not s.get("texts")):
            raise StatsError(f"{where}: cannot read the skill bonus {s['line']!r}")
        what = tab_keys[s["key"]] if kind == "tab" else (
            _norm(" ".join(s["texts"])) if kind == "skill" else "")
        out.append((kind, what, s["value"][0]))
    return out


def item_skills(tabs: dict, account: str, realm: str, character: str, cls: str,
                weapon_set: str) -> dict[str, int]:
    """Each of the class's tree skills' levels from the counted items' +skills lines; raises
    StatsError naming every item it cannot count."""
    bonus = {s.name: 0 for s in skills.tree(cls)}
    tab_of = {s.name: s.tab for s in skills.tree(cls)}
    by_norm = {_norm(n): n for n in bonus}
    problems = []
    for where, rec in counted(tabs, account, realm, character, weapon_set):
        label = f"{rec['name'] or rec['base']} ({where})"
        if rec.get("unidentified") or "stats" not in rec:
            problems.append(f"{label}: " + ("unidentified" if rec.get("unidentified") else
                                            "read before stat lines were kept; hover it again"))
            continue
        try:
            for kind, what, n in _line_skills(rec, label, cls):
                for name in bonus:
                    if (kind == "all" or (kind == "tab" and tab_of[name] == what)
                            or (kind == "skill" and by_norm.get(what) == name)):
                        bonus[name] += n
        except StatsError as e:
            problems.append(str(e))
    if problems:
        raise StatsError(f"{character}'s +skills cannot be totalled:\n" + "\n".join(problems))
    return bonus


def hard_skills(tabs: dict, levels: dict[str, tuple[str, int]], account: str, realm: str,
                character: str, cls: str) -> tuple[str, dict[str, int]]:
    """(weapon set, hard points by skill): each stored tree level less the +skills of the
    weapon set that leaves every stored skill at least one hard point (records/decisions.md,
    "Hard skill points are deduced against the weapon set that fits the tree"). `levels` is
    the character's entry in `Store.skills()`."""
    fits = {}
    for ws in WEAPON_SETS:
        bonus = item_skills(tabs, account, realm, character, cls, ws)
        hard = {name: level - bonus[name] for name, (_, level) in levels.items()}
        if all(h >= 1 for h in hard.values()):
            fits[ws] = hard
    if len(fits) == 2 and fits["I"] == fits["II"]:
        return "I and II", fits["I"]
    if len(fits) != 1:
        raise StatsError(f"{character}'s hard skill points: "
                         + ("both weapon sets fit the tree" if fits else
                            "neither weapon set leaves every skill on the tree a hard point"))
    return next(iter(fits.items()))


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
