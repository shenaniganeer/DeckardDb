"""Builds the item record from a tooltip's coloured lines (method: docs/tooltip.md, "Identifying
the item"; form: records/decisions.md, "A parsed item record holds identity, variable rolls and a
review list").
"""

import re
from dataclasses import dataclass
from functools import cache

from deckard import lines, tables

# Strings the game composes from a prop's arguments rather than from one of its stats' strings.
_EXTRA_KEYS = {
    "dmg%": {"strModEnhancedDamage"},
    "dmg-min": {"ModStr1g"},
    "dmg-max": {"ModStr1f"},
    "dmg-cold": {"strModColdDamageRange", "strModColdDamage"},
    "dmg-fire": {"strModFireDamageRange", "strModFireDamage"},
    "dmg-ltng": {"strModLightningDamageRange", "strModLightningDamage"},
    "dmg-mag": {"strModMagicDamageRange", "strModMagicDamage"},
    "dmg-pois": {"strModPoisonDamage", "strModPoisonDamageRange"},
    "indestruct": {"ModStre9s"},
    "rep-dur": {"ModStre9u"},
    "cold-min": {"strModColdDamageRange"}, "cold-max": {"strModColdDamageRange"},
    "fire-min": {"strModFireDamageRange"}, "fire-max": {"strModFireDamageRange"},
    "ltng-min": {"strModLightningDamageRange"}, "ltng-max": {"strModLightningDamageRange"},
    "mag-min": {"strModMagicDamageRange"}, "mag-max": {"strModMagicDamageRange"},
}
# A damage range line written from two props: its first number is the min prop's, its second the
# max prop's.
_PAIRS = {"strModColdDamageRange": ("cold-min", "cold-max"),
          "strModFireDamageRange": ("fire-min", "fire-max"),
          "strModLightningDamageRange": ("ltng-min", "ltng-max"),
          "strModMagicDamageRange": ("mag-min", "mag-max")}
# item_addclassskills names one string per class, by the class index in the prop's val1.
_CLASS_SKILL_KEYS = ["ModStr3a", "ModStr3d", "ModStr3c", "ModStr3b", "ModStr3e",
                     "ModStre8a", "ModStre8b", "ModStrge9"]
# Props whose min and max are not a value range (a chance and a skill level, charges and a level,
# a damage pair, a duration): the line's value is not checked against them.
_NOT_A_RANGE = {"hit-skill", "gethit-skill", "att-skill", "kill-skill", "death-skill",
                "levelup-skill", "charged", "dmg-cold", "dmg-fire", "dmg-ltng", "dmg-mag",
                "dmg-pois", "dmg-norm", "rep-dur", "rep-quant"}
_SOCKETS = {"Socketable", "strItemModEtherealSocketed"}
_ETHEREAL = {"strethereal", "strItemModEtherealSocketed"}
_DEFENSE = "ItemStats1h"     # "Defense: %d", the armour's defense as the tooltip prints it


@dataclass(frozen=True)
class Prop:
    code: str
    lo: int
    hi: int
    group: int      # alternatives of one property group share a group; one of them rolls
    par: str | int | None = None


def _text(line) -> str:
    return "".join(t for t, _ in line)


def _norm(s: str) -> str:
    return " ".join(s.split()).lower()


def _name(key: str) -> str:
    """A table key's display name: the string it names, or the key itself when it names none."""
    return tables.strings().get(key, key)


@cache
def _bases() -> dict[str, list[tuple[str, str]]]:
    """Base items by normalized display name: [(code, namestr)]."""
    out: dict[str, list[tuple[str, str]]] = {}
    for t in ("weapons", "armor", "misc"):
        for row in tables.table(t).values():
            if "code" in row:
                ns = row.get("namestr") or row["code"]
                out.setdefault(_norm(_name(ns)), []).append((row["code"], ns))
    return out


def _base_code(name: str) -> str:
    """The code of the base item a display name names; several items share some names, and the
    one that owns the name string (namestr equals its code) is the item."""
    found = _bases().get(_norm(name), [])
    if len(found) > 1:
        found = [f for f in found if f[0] == f[1]]
    if len(found) != 1:
        raise ValueError(f"base {name!r} names {len(found)} items")
    return found[0][0]


def _versions(code: str) -> frozenset[str]:
    """The base's normal, exceptional and elite codes; just its own for a base with none."""
    row = tables.table("weapons").get(code) or tables.table("armor").get(code) or {}
    return frozenset(row.get(k) for k in ("normcode", "ubercode", "ultracode") if row.get(k)) \
        or frozenset({code})


@cache
def _quests() -> dict[str, str]:
    """Quest items by normalized display name: code. A base row d2data flags `quest`, or flags
    `unique` with no uniqueitems entry of its name (Standard of Heroes; records/decisions.md)."""
    out: dict[str, str] = {}
    for t in ("weapons", "armor", "misc"):
        for row in tables.table(t).values():
            name = _norm(_name(row.get("namestr") or row["code"]))
            if row.get("quest") or (row.get("unique") and name not in _uniques()):
                if name in out:
                    raise ValueError(f"two quest items display as {name!r}")
                out[name] = row["code"]
    return out


def _base_name(code: str) -> str:
    for t in ("weapons", "armor", "misc"):
        row = tables.table(t).get(code)
        if row is not None and row.get("code") == code:
            return _name(row.get("namestr") or code)
    raise ValueError(f"no base item has code {code!r}")


def two_handed(code: str) -> bool:
    """Whether the base always takes both hands. A sword a Barbarian may hold in one hand
    (`1or2handed`) is not."""
    row = tables.table("weapons").get(code)
    return bool(row and row.get("2handed") and not row.get("1or2handed"))


def size(code: str) -> tuple[int, int]:
    """(width, height) in inventory cells of the base item with this code."""
    for t in ("weapons", "armor", "misc"):
        row = tables.table(t).get(code)
        if row is not None and row.get("code") == code:
            return row["invwidth"], row["invheight"]
    raise ValueError(f"no base item has code {code!r}")


def _by_display(table: str, field: str) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for row in tables.table(table).values():
        if row.get(field):
            out.setdefault(_norm(_name(row[field])), []).append(row)
    return out


_uniques = cache(lambda: _by_display("uniqueitems", "index"))
_sets = cache(lambda: _by_display("setitems", "index"))
_runewords = cache(lambda: _by_display("runes", "Name"))


@cache
def _prop_keys(code: str, val: int | None = None) -> frozenset[str]:
    """Game strings a prop's line can be written in."""
    keys = set(_EXTRA_KEYS.get(code, ()))
    p = tables.table("properties").get(code)
    if p is None:
        return frozenset(keys)
    isc = tables.table("itemstatcost")
    for i in range(1, 8):
        st = isc.get(p.get(f"stat{i}") or "")
        if st is None:
            continue
        if st["Stat"] == "item_addclassskills":
            keys.add(_CLASS_SKILL_KEYS[p.get(f"val{i}", 0)])
        elif st["Stat"] == "item_addskill_tab":
            keys.update(k for k in tables.strings() if k.startswith("StrSklTabItem"))
        else:
            keys.update(st[f] for f in ("descstrpos", "descstrneg", "dgrpstrpos", "dgrpstrneg")
                        if st.get(f))
    return frozenset(keys)


def _negative_key(code: str, key: str) -> bool:
    """The line is written with the stat's negative string, which prints the magnitude."""
    p = tables.table("properties").get(code) or {}
    isc = tables.table("itemstatcost")
    for i in range(1, 8):
        st = isc.get(p.get(f"stat{i}") or "")
        if st and st.get("descstrneg") == key and st.get("descstrpos") != key:
            return True
    return False


def _expand(props: list[tuple], first: int = 0) -> list[Prop]:
    """Props with each property group replaced by its alternatives; groups are numbered from
    `first`."""
    groups = tables.table("propertygroups")
    out = []
    for g, (code, par, lo, hi) in enumerate(props, first):
        if code in groups:
            row = groups[code]
            for j in range(1, 10):
                if row.get(f"Prop{j}"):
                    out.append(Prop(row[f"Prop{j}"], row.get(f"ModMin{j}", 0),
                                    row.get(f"ModMax{j}", 0), g))
        else:
            out.append(Prop(code, lo, hi, g, par))
    return out


def _cols(row: dict, code: str, par: str, lo: str, hi: str, n: int) -> list[tuple]:
    return [(row[code.format(i)], row.get(par.format(i)), row.get(lo.format(i), 0),
             row.get(hi.format(i), 0))
            for i in range(1, n + 1) if row.get(code.format(i))]


def _squash(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


@cache
def _skill(par: str | int) -> str:
    """A prop parameter as a skill name, squashed; skills are named by name or by id."""
    if isinstance(par, int):
        row = next((r for r in tables.table("skills").values() if r.get("*Id") == par), None)
        return _squash(row["skill"]) if row else str(par)
    return _squash(par)


def _quality_props(code: str, first: int) -> list[Prop]:
    """The mods a superior base of this item can carry, each code once."""
    kind = ("weapon" if code in tables.table("weapons")
            else "shield" if _is_shield(code) else "armor")
    seen = {}
    for row in tables.table("qualityitems").values():
        if row.get(kind):
            for c, par, lo, hi in _cols(row, "mod{}code", "mod{}param", "mod{}min", "mod{}max", 2):
                seen.setdefault(c, (c, None, lo, hi))
    return _expand(list(seen.values()), first)


def _is_shield(code: str) -> bool:
    types = tables.table("itemtypes")
    row = tables.table("armor").get(code)
    todo = [row["type"]] if row else []
    while todo:
        t = todo.pop()
        if t == "shld":
            return True
        r = types.get(t) or {}
        todo += [r[e] for e in ("Equiv1", "Equiv2") if r.get(e)]
    return False


@cache
def _gems() -> dict[str, dict]:
    return {r["code"]: r for r in tables.table("gems").values()}


def _rune_props(rw: dict, base: str) -> list[tuple[str, int, int]]:
    """The props the runeword's runes give in this base."""
    return _socket_props([rw.get(f"Rune{i}") or "" for i in range(1, 7)], base)


def _socket_props(runes: list[str], base: str) -> list[tuple[str, int, int]]:
    """The props these rune codes give in this base."""
    slot = ("weaponMod" if base in tables.table("weapons")
            else "shieldMod" if _is_shield(base) else "helmMod")
    out = []
    for code in runes:
        rune = _gems().get(code)
        if rune:
            out += _cols(rune, slot + "{}Code", slot + "{}Param", slot + "{}Min",
                         slot + "{}Max", 3)
    return out


def _runes_text(rw: dict) -> str:
    return "".join(_name(rw[f"Rune{i}"] + "L") for i in range(1, 7) if rw.get(f"Rune{i}"))


@cache
def _rune_names() -> dict[str, str]:
    """Rune codes by normalized display name, as the quoted runes line writes them."""
    return {_norm(_name(c + "L")): c for c in _gems() if c.startswith("r") and c[1:].isdigit()}


def _runes_in(text: str) -> list[str]:
    """The rune codes a quoted runes line names in order ("ShaelShael"), or ValueError."""
    rest, out = _norm(text), []
    while rest:
        hit = [n for n in _rune_names() if rest.startswith(n)]
        if len(hit) != 1:
            raise ValueError(f"runes line {text!r} does not name runes")
        out.append(_rune_names()[hit[0]])
        rest = rest[len(hit[0]):]
    return out


def _hits(m: lines.Match, props: list[Prop], used: set[int]) -> list[Prop]:
    """The unused props the line's string can write; a line naming a skill takes only the props
    of that skill."""
    hit = [p for p in props if p.group not in used and m.key in _prop_keys(p.code)]
    if m.texts and any(_names_skill(p.code) for p in hit):
        names = {_squash(t) for t in m.texts}
        hit = [p for p in hit if _names_skill(p.code) and _skill(p.par) in names]
    return hit


@cache
def _names_skill(code: str) -> bool:
    """The prop's parameter is a skill its line names: on-hit, charged, aura and single-skill
    stats (descfuncs 15, 16, 24, 27, 28)."""
    p = tables.table("properties").get(code) or {}
    st = tables.table("itemstatcost").get(p.get("stat1") or "") or {}
    return st.get("descfunc") in (15, 16, 24, 27, 28)


def _stat(text: str, m: lines.Match | None) -> dict:
    """A stat line as the record's `stats` holds it; `key` is None for a line no string writes."""
    out = {"line": text, "key": m.key if m else None, "value": list(m.numbers) if m else []}
    if m and m.texts:
        out["texts"] = list(m.texts)
    if m and m.per_level:
        out["per_level"] = True
    return out


def _check_rolls(stat_lines: list[str], tiers: list[list[Prop]], entry: str):
    """Rolls, review entries and stats for an item whose stats come from table entries. A line
    is explained by the first tier that can write it."""
    rolls, review, stats = [], [], []
    used: set[int] = set()
    for text in stat_lines:
        ms = lines.match(text)
        if not ms:
            review.append({"line": text, "reason": "matches no game string"})
            stats.append(_stat(text, None))
            continue
        m, hit = next(((m, h) for props in tiers for m in ms
                       if (h := _hits(m, props, used))), (None, []))
        stats.append(_stat(text, m or ms[0]))
        if not hit:
            review.append({"line": text, "reason": f"matches no property of {entry}"})
            continue
        used.update(p.group for p in hit)
        if m.per_level or any(p.code in _NOT_A_RANGE for p in hit) or not m.numbers:
            continue
        if m.key in _PAIRS and len(m.numbers) == 2:
            sides = [[p for p in hit if p.code == c] for c in _PAIRS[m.key]]
            values = list(m.numbers)
        else:
            sides = [hit]
            values = [-m.numbers[0] if _negative_key(hit[0].code, m.key) else m.numbers[0]]
        for side, value in zip(sides, values):
            lo, hi = sum(min(p.lo, p.hi) for p in side), sum(max(p.lo, p.hi) for p in side)
            if lo != hi:
                rolls.append({"line": text, "key": m.key, "value": value, "range": [lo, hi]})
            if not lo <= value <= hi:
                review.append({"line": text, "reason": f"{value} lies outside {lo}-{hi}"})
    return rolls, review, stats


def _all_rolls(stat_lines: list[str]):
    """Rolls, review entries and stats for an item whose stats are all variable."""
    rolls, review, stats = [], [], []
    for text in stat_lines:
        ms = lines.match(text)
        stats.append(_stat(text, ms[0] if ms else None))
        if ms:
            rolls.append({"line": text, "key": ms[0].key, "value": list(ms[0].numbers)})
        else:
            review.append({"line": text, "reason": "matches no game string"})
    return rolls, review, stats


def _one(rows: list[dict], what: str, name: str) -> dict:
    if len(rows) != 1:
        raise ValueError(f"{what} {name!r} matches {len(rows)} table entries")
    return rows[0]


def _entry_tiers(entries: list[dict], stat_lines: list[str], what: str,
                 name: str, socketed: list[tuple]) -> list[list[Prop]]:
    """The props of the unique or set entry the item is, with those its socketed runes give in
    the same tier, since the tooltip sums a stat both give into one line. Entries sharing a name
    and base are told apart by which one's props explain every stat line (docs/tooltip.md,
    "Identifying the item")."""
    tiers = [[_expand(_cols(e, "prop{}", "par{}", "min{}", "max{}", 12) + socketed)]
             for e in entries]
    if len(tiers) > 1:
        tiers = [t for t in tiers
                 if not any(r["reason"].startswith("matches no ")
                            for r in _check_rolls(stat_lines, t, name)[1])]
    if len(tiers) != 1:
        raise ValueError(f"{what} {name!r}: {len(tiers)} of {len(entries)} table entries "
                         "explain every stat line")
    return tiers[0]


@cache
def _affix_names(table: str, field: str) -> frozenset[str]:
    return frozenset(_norm(_name(r[field])) for r in tables.table(table).values() if r.get(field))


def _magic_parts(name: str) -> tuple[str, list[str]]:
    """The base a magic name holds, and any affix of it the affix tables lack."""
    words = name.split()
    pre, suf = _affix_names("magicprefix", "Name"), _affix_names("magicsuffix", "Name")
    for i in range(len(words)):
        for j in range(len(words), i, -1):
            base = " ".join(words[i:j])
            if _norm(base) in _bases():
                p, s = " ".join(words[:i]), " ".join(words[j:])
                bad = [a for a, known in ((p, pre), (s, suf)) if a and _norm(a) not in known]
                return base, bad
    raise ValueError(f"magic name {name!r} holds no base item name")


_UNID = {"gold": "unique", "green": "set", "yellow": "rare", "blue": "magic", "orange": "crafted"}


def build(tip_lines: list) -> dict:
    """The item record for a tooltip's lines, as the parser gives them."""
    first = tip_lines[0]
    name, colour = _text(first), first[0][1]
    second = tip_lines[1] if len(tip_lines) > 1 else []
    review: list[dict] = []
    head = 1
    tiers: list[list[Prop]] | None = None
    # A gold item with runes in its sockets shows them quoted on its third line, runeword or not.
    quoted = colour == "gold" and len(tip_lines) > 2 and _text(tip_lines[2]).startswith("'")
    unid = any(_text(ln) == _name("ItemStats1b") for ln in tip_lines[1:] if ln)
    candidates: list[str] = []
    if unid:
        # Named by its base alone: the rarity is the name's colour, and a set or unique item is
        # the entry on that base when only one is (records/decisions.md, "An unidentified item
        # is known by its base and rarity").
        rarity = _UNID[colour]
        base, code = name, _base_code(name)
        if rarity in ("unique", "set"):
            name = ""
            table, field = (("uniqueitems", "code") if rarity == "unique"
                            else ("setitems", "item"))
            candidates = sorted({_name(r["index"]) for r in tables.table(table).values()
                                 if r.get(field) == code})
            if len(candidates) == 1:
                name = candidates[0]
    elif quoted and _norm(name) in _runewords():
        rarity, base, head = "runeword", _text(second), 3
        code = _base_code(base)
        runes = _text(tip_lines[2]).strip("'")
        rw = _one([r for r in _runewords().get(_norm(name), []) if _runes_text(r) == runes],
                  "runeword", name)
        props = _expand(_cols(rw, "T1Code{}", "T1Param{}", "T1Min{}", "T1Max{}", 7)
                        + _rune_props(rw, code))
        tiers = [props, _quality_props(code, len(props))]
    elif colour == "gold" and _norm(name) in _quests():
        rarity, base, code = "quest", name, _quests()[_norm(name)]
    elif colour in ("gold", "green"):
        rarity, base, head = ("unique" if colour == "gold" else "set"), _text(second), 2
        runes = _runes_in(_text(tip_lines[2]).strip("'")) if quoted else []
        head += bool(runes)
        table = _uniques() if colour == "gold" else _sets()
        field = "code" if colour == "gold" else "item"
        named = table.get(_norm(name), [])
        entries = [r for r in named if _norm(_base_name(r[field])) == _norm(base)]
        if entries:
            code = entries[0][field]
        elif named:
            # Upgraded by a cube recipe to its base's exceptional or elite version.
            code = _base_code(base)
            entries = [r for r in named if code in _versions(r[field])]
        if not entries:
            raise ValueError(f"{rarity} {name!r} matches 0 table entries")
    elif (colour in ("yellow", "orange") and second and second[0][1] == colour
          and _norm(name) not in _bases()):
        # An orange base's name (a Worldstone Shard) is followed by an orange use line.
        rarity, base, head = ("rare" if colour == "yellow" else "crafted"), _text(second), 2
        code = _base_code(base)
        words = name.split()
        pre, suf = _affix_names("rareprefix", "name"), _affix_names("raresuffix", "name")
        if len(words) != 2 or _norm(words[0]) not in pre or _norm(words[1]) not in suf:
            review.append({"line": name, "reason": "is not a rare name pair"})
    elif colour == "blue":
        rarity = "magic"
        base, bad = _magic_parts(name)
        code = _base_code(base)
        review += [{"line": name, "reason": f"{a!r} is no magic affix"} for a in bad]
    else:
        superior = _name("Hiquality") + " "
        rarity = "superior" if name.startswith(superior) else "normal"
        base = name[len(superior):] if rarity == "superior" else name
        code = _base_code(base)
        if rarity == "superior":
            tiers = [_quality_props(code, 0)]

    ethereal, sockets, defense = False, 0, None
    stat_lines = []
    for line in tip_lines[head:]:
        if not line:
            continue
        if any(c != "blue" for _, c in line):
            if defense is None:
                defense = next((m.numbers[0] for m in lines.match(_text(line))
                                if m.key == _DEFENSE and m.numbers), None)
            continue
        text = _text(line)
        keys = {m.key: m for m in lines.match(text)}
        if keys.keys() & (_SOCKETS | _ETHEREAL):
            ethereal |= bool(keys.keys() & _ETHEREAL)
            sock = next((keys[k] for k in _SOCKETS if k in keys), None)
            sockets = sock.numbers[0] if sock else sockets
        else:
            stat_lines.append(text)

    if rarity in ("unique", "set") and not unid:
        tiers = _entry_tiers(entries, stat_lines, rarity, name, _socket_props(runes, code))
    if tiers is not None:
        rolls, more, stats = _check_rolls(stat_lines, tiers, name)
    else:
        rolls, more, stats = _all_rolls(stat_lines)
    out = {"name": name, "base": base, "code": code, "rarity": rarity, "ethereal": ethereal,
           "sockets": sockets, "rolls": rolls, "review": review + more, "stats": stats}
    if defense is not None:
        out["defense"] = defense
    if unid:
        out |= {"unidentified": True, "candidates": candidates}
    return out
