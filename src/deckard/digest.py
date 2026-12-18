"""Writes the stored items as a compact text for an agent's prompt (records/decisions.md, "The agent
digest writes items in trade shorthand"). The wording is in data/digest.toml.

`uv run deckard-digest [--character NAME]... [--no-shared]` prints the digest of the account and
realm set on the Capture page.
"""

import argparse
import json
import re
import sys
import tomllib
from dataclasses import dataclass
from functools import cache
from pathlib import Path

from deckard import counts, stats, store
from deckard.settings import ROOT

WORDING = Path(__file__).parent / "data" / "digest.toml"
ACCOUNT = ROOT / "deckard_account.txt"
REALM = ROOT / "deckard_realm.txt"
SHARED = "SHARED"
_ORDER = ("equipped", "inventory", "cube", "stash")


@cache
def wording() -> dict:
    data = tomllib.loads(WORDING.read_text(encoding="utf-8"))
    data["patterns"] = {k: re.compile(v["re"]) for k, v in data["stats"].items()}
    return data


@dataclass
class Digest:
    text: str
    plain: list[str]    # roll lines written in the game's words: no entry, or the entry's regex missed


def _roll_text(line: str, rolls: list[dict], plain: list[str]) -> str:
    w = wording()
    key = rolls[0]["key"]
    m = w["patterns"][key].fullmatch(line) if key in w["patterns"] else None
    if m is None:
        plain.append(line)
        return f'"{line}"'
    hi = f"/{rolls[0]['range'][1]}" if len(rolls) == 1 and "range" in rolls[0] else ""
    return w["stats"][key]["out"].format(line, *m.groups(), hi=hi)


def item_text(r: dict, plain: list[str]) -> str:
    """One item: its name, or for magic, rare, crafted and superior items a prefix and the base;
    then eth, sockets and unid; then its rolls; then ? when some lines were not read."""
    prefix = wording()["rarities"].get(r["rarity"])
    parts = [f"{prefix} {r['base']}" if prefix else r["name"]]
    if r["rarity"] == "runeword":
        parts.append(r["base"])
    if r["ethereal"]:
        parts.append("eth")
    if r["sockets"] and r["rarity"] != "runeword":
        parts.append(f"{r['sockets']}os")
    if r.get("unidentified"):
        parts.append("unid")
    lines: dict[str, list[dict]] = {}
    for roll in r["rolls"]:                 # a damage pair is two rolls of one line
        lines.setdefault(roll["line"], []).append(roll)
    parts += [_roll_text(line, rolls, plain) for line, rolls in lines.items()]
    if r["review"]:
        parts.append("?")
    return " ".join(parts)


def _order(tab: str, cells) -> list[str]:
    """A grid tab's cells ('column,row') by row, then column; a fixed tab's by the order of its
    slots in data/slots.toml."""
    fixed = counts.slots().get(tab)
    if fixed is None:
        return sorted(cells, key=lambda c: tuple(map(int, reversed(c.split(",")))))
    rank = {name: i for i, name in enumerate(fixed)}
    missing = set(cells) - set(rank)
    if missing:
        raise ValueError(f"{tab} items {sorted(missing)} have no slot in data/slots.toml")
    return sorted(cells, key=rank.__getitem__)


def _group(container: str, tab: str, cells: dict[str, tuple[dict, int]],
           plain: list[str]) -> str:
    """One container or tab: its code, then its items separated by |."""
    w = wording()
    if container == "stash":
        if tab not in w["tabs"]:
            raise ValueError(f"no digest code for stash tab {tab!r} in {WORDING.name}")
        code = w["tabs"][tab]
    elif container in w["containers"]:
        code = w["containers"][container]
    else:
        raise ValueError(f"no digest code for container {container!r} in {WORDING.name}")
    if container in ("equipped", "mercenary"):
        slots = list(w["slots"])
        missing = set(cells) - set(slots)
        if missing:
            raise ValueError(f"no digest code for slots {sorted(missing)} in {WORDING.name}")
        items = [f"{w['slots'][s]}:{item_text(cells[s][0], plain)}"
                 for s in slots if s in cells]
    else:
        counts: dict[str, int] = {}
        for cell in _order(tab, cells):
            record, quantity = cells[cell]
            text = item_text(record, plain)
            counts[text] = counts.get(text, 0) + quantity
        items = [t if n == 1 else f"{t} x{n}" for t, n in counts.items()]
    return f"{code} " + " | ".join(items)


def figure_lines(figs: stats.Figures | stats.StatsError) -> list[str]:
    """A character's hard skill points and each weapon set's non-zero advanced stats, or why they
    cannot be worked out."""
    w = wording()
    if isinstance(figs, stats.StatsError):
        return [f"{w['lines']['failed']} " + "; ".join(str(figs).splitlines())]
    missing = set(stats.figures()) - set(w["figures"])
    if missing:
        raise ValueError(f"no digest code for figures {sorted(missing)} in {WORDING.name}")
    out = [f"{w['lines']['hard']} " + ", ".join(f"{k} {v}" for k, v in figs.hard.items())
           + f" ({w['sets'][figs.fit]})"] if figs.hard else []
    for ws, values in figs.sets.items():
        out.append(" ".join([f"{w['lines']['figures']}{w['sets'][ws]}",
                             *(f"{w['figures'][k]}{v}" for k, v in values.items() if v)]))
    return out


def characters(tabs: dict, account: str, realm: str) -> list[str]:
    """The characters with stored items in one account and realm."""
    return sorted({k[2] for k in tabs if k[:2] == (account, realm) and k[2]})


def digest(tabs: dict, account: str, realm: str, chosen: list[str] | None = None,
           shared: bool = True, sheets: dict | None = None, skills: dict | None = None,
           mercs: dict | None = None) -> Digest:
    """The digest of `chosen` characters (all when None) and, with `shared`, the account's
    shared tabs. `tabs`, `sheets`, `skills` and `mercs` are Store.tabs(), .sheets(), .skills()
    and .mercenaries()."""
    sheets, skills, mercs = sheets or {}, skills or {}, mercs or {}
    w = wording()
    plain: list[str] = []
    out = [f"D2R account {account} | {realm}", *w["legend"].strip().splitlines()]
    tab_order = list(w["tabs"])
    by_name: dict[str, list[tuple]] = {}
    for k in tabs:
        if k[:2] == (account, realm):
            by_name.setdefault(k[2], []).append(k)
    read = {k[2] for k in (*sheets, *skills, *mercs) if k[:2] == (account, realm)}
    names = sorted(set(characters(tabs, account, realm)) | read) if chosen is None else chosen
    for name in names + ([""] if shared else []):
        keys = by_name.get(name, [])
        who = (account, realm, name)
        if not keys and who not in sheets and who not in skills and who not in mercs:
            continue
        keys.sort(key=lambda k: (_ORDER.index(k[3]) if k[3] in _ORDER else len(_ORDER),
                                 tab_order.index(k[4]) if k[4] in tab_order else len(tab_order),
                                 k[4]))
        out.append(" ".join([f"@{name or SHARED}", *map(str, sheets.get(who, ()))]))
        if who in skills:
            out.append(f"{w['lines']['skills']} " + ", ".join(
                f"{skill} {level}" for skill, (_, level) in skills[who].items()))
        if name:
            out += figure_lines(stats.of(tabs, sheets, skills, who))
        merc = " ".join(map(str, mercs.get(who, ())))
        for k in keys:
            line = _group(k[3], k[4], tabs[k], plain)
            if k[3] == "mercenary" and merc:
                code = w["containers"]["mercenary"]
                line, merc = f"{code} {merc}:" + line.removeprefix(code), ""
            out.append(line)
        if merc:
            out.append(f"{w['containers']['mercenary']} {merc}")
    return Digest("\n".join(out) + "\n", plain)


def _read(path: Path) -> str:
    text = path.read_text(encoding="utf-8").strip() if path.exists() else ""
    if not text:
        raise SystemExit(f"{path.name} is empty: set the account and realm on the Capture page")
    return text


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Print the stored items as an agent digest.")
    ap.add_argument("--character", action="append", help="a character to include (repeatable); "
                    "all when none is given")
    ap.add_argument("--no-shared", action="store_true", help="leave out the shared tabs")
    ap.add_argument("--shared-only", action="store_true", help="leave out every character")
    ap.add_argument("--json", action="store_true", help='print {"text", "plain"} for the portal')
    args = ap.parse_args(argv)
    chosen = [] if args.shared_only else args.character
    account, realm = _read(ACCOUNT), _read(REALM)
    s = store.Store()
    try:
        d = digest(s.tabs(), account, realm, chosen, not args.no_shared, s.sheets(), s.skills(),
                   s.mercenaries())
    finally:
        s.close()
    sys.stdout.reconfigure(encoding="utf-8")
    if args.json:
        print(json.dumps({"text": d.text, "plain": d.plain}, ensure_ascii=False))
        return 0
    sys.stdout.write(d.text)
    if d.plain:
        print(f"{len(d.plain)} lines in the game's words: " + "; ".join(sorted(set(d.plain))),
              file=sys.stderr)
    return 0


if __name__ == "__main__":
    sys.exit(main())
