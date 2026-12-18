"""A character's advanced stats, added up from the stat lines of the items it wears and the charms
it carries, with the set bonuses its worn pieces earn and its skills' effects (docs/stats.md;
records/decisions.md, "An item record holds every stat line its tooltip prints").

`uv run deckard-stats <character> [--aura <name>]` prints the figures for each weapon set.
"""

import argparse
import ast
import re
import sys
import tomllib
from dataclasses import dataclass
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
    lines with the tab each names: `StrSkillTab{i}` writes skill page i (docs/stats.md)."""
    row = tables.table("charstats")[cls]
    alls = frozenset(k for key in (row["StrAllSkills"], ALL_SKILLS)
                     for k in _wordings()[_wording(key)])
    tabs = {}
    for i in range(1, skills.TABS + 1):
        tabs |= dict.fromkeys(_wordings()[_wording(row[f"StrSkillTab{i}"])],
                              skills.tab_name(skills.codes()[cls], i))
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


AURA_KEY = "ModitemAura"        # "Level 12 Fanaticism Aura When Equipped": texts the aura, number its level
ON_PLAYER = 0x10000             # skills' aurafilter bit of every aura that acts on the player
PASSIVE_STATS, AURA_STATS = 14, 6   # passivestat1-14, aurastat1-6
CALC = re.compile(r"(ln|dm)(\d)(\d)|par(\d+)|lvl|min|max|skill")


@cache
def _class_rows() -> tuple[dict[str, dict], dict[str, str]]:
    """(each player class skill's row by its printed name, lower case; the printed name, lower
    case, by the row's `skill` name, which skill() calcs use)."""
    desc = {d["skilldesc"]: d for d in tables.table("skilldesc").values() if "skilldesc" in d}
    classes = set(skills.codes().values())
    rows, printed = {}, {}
    for row in tables.table("skills").values():
        d = desc.get(row.get("skilldesc"))
        if row.get("charclass") not in classes or not d:
            continue
        name = _norm(tables.strings()[d["str name"]])
        if name in rows:
            raise KeyError(f"two class skills print as {name!r}")
        rows[name] = row
        printed[row["skill"]] = name
    return rows, printed


def _calc(expr, row: dict, lvl: int, hard: dict[str, int]) -> int:
    """A skills-table calc at skill level `lvl`; `hard` is the hard points by printed name,
    lower case, which skill('Name'.blvl) reads. Raises StatsError naming the skill for any
    term docs/stats.md does not list."""
    if isinstance(expr, int):
        return expr
    where = f"{row['skill']}: calc {expr!r}"

    def par(n: int) -> int:
        return row.get(f"Param{n}") or 0

    def ev(node) -> int:
        if isinstance(node, ast.Constant) and isinstance(node.value, int):
            return node.value
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
            v = ev(node.operand)
            return -v if isinstance(node.op, ast.USub) else v
        if isinstance(node, ast.BinOp) and isinstance(node.op, (ast.Add, ast.Sub, ast.Mult, ast.Div)):
            a, b = ev(node.left), ev(node.right)
            if isinstance(node.op, ast.Div):
                if b == 0:
                    raise StatsError(f"{where} divides by zero")
                return abs(a) // abs(b) * (1 if (a < 0) == (b < 0) else -1)
            return a + b if isinstance(node.op, ast.Add) else a - b if isinstance(node.op, ast.Sub) else a * b
        if isinstance(node, ast.Name) and (m := CALC.fullmatch(node.id)):
            if m[1] == "ln":
                return par(int(m[2])) + (lvl - 1) * par(int(m[3]))
            if m[1] == "dm":
                lo, hi = par(int(m[2])), par(int(m[3]))
                return lo + (hi - lo) * ((110 * lvl) // (lvl + 6)) // 100
            if m[4]:
                return par(int(m[4]))
            if node.id == "lvl":
                return lvl
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name)
                and node.func.id in ("min", "max") and len(node.args) == 2 and not node.keywords):
            return (min if node.func.id == "min" else max)(ev(node.args[0]), ev(node.args[1]))
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "skill"
                and len(node.args) == 1 and not node.keywords
                and isinstance(a := node.args[0], ast.Attribute) and a.attr == "blvl"
                and isinstance(a.value, ast.Constant) and a.value.value in _class_rows()[1]):
            return hard.get(_class_rows()[1][a.value.value], 0)
        raise StatsError(f"{where}: cannot work out {ast.unparse(node)!r}")

    try:
        tree = ast.parse(expr.strip().strip('"'), mode="eval")
    except SyntaxError:
        raise StatsError(f"{where}: cannot parse it") from None
    return ev(tree.body)


def _effects(row: dict, prefix: str, calc: str, n: int, lvl: int,
             hard: dict[str, int]) -> list[tuple[str, int]]:
    """(figure, value) for each of a skill's `prefix` stats that adds into a figure; a stat no
    figure names is not worked out."""
    out = []
    for i in range(1, n + 1):
        label = _stat_figure().get(row.get(f"{prefix}{i}"))
        if label is not None:
            out.append((label, _calc(row.get(f"{calc}{i}"), row, lvl, hard)))
    return out


def item_auras(tabs: dict, account: str, realm: str, character: str,
               weapon_set: str) -> dict[str, int]:
    """Each aura the counted items grant, by printed name in lower case, at its highest level.
    Call after `items`, which names the items that cannot be counted."""
    out: dict[str, int] = {}
    for where, rec in counted(tabs, account, realm, character, weapon_set):
        for s in rec["stats"]:
            if s["key"] == AURA_KEY:
                if len(s["value"]) != 1 or len(s.get("texts") or ()) != 1:
                    raise StatsError(f"{rec['name'] or rec['base']} ({where}): cannot read the "
                                     f"aura {s['line']!r}")
                name = _norm(s["texts"][0])
                out[name] = max(out.get(name, 0), s["value"][0])
    return out


def skill_effects(hard: dict[str, int], bonus: dict[str, int], auras: dict[str, int],
                  named: str | None) -> dict[str, int]:
    """Each figure's total from the character's passive and aura skills' passive stats and the
    auras that act on the player. `hard` and `bonus` are hard points and the weapon set's item
    +skills by tree skill; `auras` the items' auras by printed name, lower case; `named` the
    class aura the player names, if any. Raises StatsError for a skill or aura it cannot count."""
    rows = _class_rows()[0]
    hard_n = {_norm(k): v for k, v in hard.items()}
    totals = dict.fromkeys(figures(), 0)
    for name, h in hard.items():
        row = rows.get(_norm(name))
        if row is None:
            raise StatsError(f"{name} is not a class skill in the skills table")
        if row.get("passive") or row.get("aura"):
            for fig, v in _effects(row, "passivestat", "passivecalc", PASSIVE_STATS,
                                   h + bonus.get(name, 0), hard_n):
                totals[fig] += v
    running = dict(auras)
    if named is not None:
        name = next((k for k in hard if _norm(k) == _norm(named)), None)
        if name is None or not rows[_norm(name)].get("aura"):
            raise StatsError(f"{named} is not an aura the character has hard points in")
        lvl = hard[name] + bonus.get(name, 0)
        running[_norm(name)] = max(running.get(_norm(name), 0), lvl)
    for name, lvl in sorted(running.items()):
        row = rows.get(name)
        if row is None or not row.get("aura"):
            raise StatsError(f"aura {name!r} is not a class aura in the skills table")
        if (row.get("aurafilter") or 0) & ON_PLAYER:
            for fig, v in _effects(row, "aurastat", "aurastatcalc", AURA_STATS, lvl, hard_n):
                totals[fig] += v
    return totals


@dataclass(frozen=True)
class Figures:
    fit: str                        # the weapon set the hard points fit: "I", "II" or "I and II"
    hard: dict[str, int]            # hard points by tree skill
    sets: dict[str, dict[str, int]]  # each weapon set's figures, by label


def totals(tabs: dict, levels: dict[str, tuple[str, int]], account: str, realm: str,
           character: str, cls: str, aura: str | None = None) -> Figures:
    """The hard points and each weapon set's figures: the items' totals plus the skills' effects
    at hard points and that set's +skills. `levels` is the character's entry in `Store.skills()`,
    which must hold its tree."""
    if not levels:
        raise StatsError(f"{character}'s skill tree is not stored; read it in the game first")
    fit, hard = hard_skills(tabs, levels, account, realm, character, cls)
    out = {}
    for ws in WEAPON_SETS:
        figs = items(tabs, account, realm, character, ws)
        skill = skill_effects(hard, item_skills(tabs, account, realm, character, cls, ws),
                              item_auras(tabs, account, realm, character, ws), aura)
        out[ws] = {k: figs[k] + skill[k] for k in figs}
    return Figures(fit, hard, out)


def of(tabs: dict, sheets: dict, trees: dict, key: tuple) -> Figures | StatsError:
    """A stored character's figures with no class aura, or why they cannot be worked out. `key`
    is (account, realm, character); `tabs`, `sheets` and `trees` are `Store.tabs()`, `.sheets()`
    and `.skills()`."""
    try:
        if key not in sheets:
            raise StatsError(f"{key[2]}'s character sheet is not stored; open it in the game")
        return totals(tabs, trees.get(key, {}), *key, sheets[key][0])
    except StatsError as e:
        return e


def every_character(tabs: dict, sheets: dict, trees: dict) -> dict[tuple, Figures | StatsError]:
    """`of` for each stored character, by (account, realm, character)."""
    keys = {k[:3] for k in tabs if k[2]} | set(sheets) | set(trees)
    return {key: of(tabs, sheets, trees, key) for key in sorted(keys)}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="deckard-stats", description=__doc__.splitlines()[0])
    ap.add_argument("character", help="the character's name, as stored")
    ap.add_argument("--aura", help="the class aura the character runs, as the game prints it")
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    store = Store()
    tabs, sheets, trees = store.tabs(), store.sheets(), store.skills()
    store.close()
    found = sorted({k[:2] for k in tabs if k[2] == args.character})
    if len(found) != 1:
        print(f"{args.character} is stored under {len(found)} accounts and realms: {found}",
              file=sys.stderr)
        return 1
    account, realm = found[0]
    key = (account, realm, args.character)
    if key not in sheets:
        print(f"{args.character}'s character sheet is not stored; open it in the game first",
              file=sys.stderr)
        return 1
    try:
        figs = totals(tabs, trees.get(key, {}), *key, sheets[key][0], args.aura)
    except StatsError as e:
        print(e, file=sys.stderr)
        return 1
    by_set = figs.sets
    print(f"{args.character} ({account}, {realm})  weapon set " + "  ".join(WEAPON_SETS))
    for label in figures():
        values = [by_set[ws][label] for ws in WEAPON_SETS]
        if any(values):
            print(f"{label:<30}" + "".join(f"{v:>6}" for v in values))
    print(f"Hard skill points (weapon set {figs.fit}): "
          + ", ".join(f"{name} {n}" for name, n in figs.hard.items()))
    return 0


if __name__ == "__main__":
    sys.exit(main())
