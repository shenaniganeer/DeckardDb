"""The grail: which uniques, set items and runewords on the grail list the account holds now
(records/decisions.md, "The grail counts an item while the account holds it"). The list is
`data/grail.toml`, in the format docs/grail.md gives.

`uv run deckard-grail` prints the grail of the account and realm set on the Capture page;
`--candidates` prints every name the item tables offer, for whoever writes the list.
"""

import argparse
import json
import sys
import tomllib
from functools import cache
from pathlib import Path

from deckard import store, tables
from deckard.item import _name, _norm
from deckard.settings import ROOT

LIST = Path(__file__).parent / "data" / "grail.toml"
ACCOUNT = ROOT / "deckard_account.txt"
REALM = ROOT / "deckard_realm.txt"
KINDS = {"uniques": "unique", "sets": "set", "runewords": "runeword"}   # list key: record rarity


def _base_row(code: str) -> dict | None:
    for t in ("weapons", "armor", "misc"):
        row = tables.table(t).get(code)
        if row is not None and row.get("code") == code:
            return row
    return None


@cache
def candidates() -> dict[str, dict[str, dict]]:
    """Every name each kind's table offers, by list key, then by display name: its `base`, the
    `group` the grail shows it under (a unique's base type, a set item's set), whether the table
    flags any of its rows a normal drop (`spawnable`, or `complete` for a runeword) and the
    rows' `version`s. A base the vendored tables lack is ''."""
    out: dict[str, dict[str, dict]] = {k: {} for k in KINDS}

    def add(kind, name, base, group, flagged, version):
        c = out[kind].setdefault(name, {"base": base, "group": group, "flagged": False,
                                        "versions": []})
        c["flagged"] |= flagged
        if version not in c["versions"]:
            c["versions"].append(version)

    types = tables.table("itemtypes")
    for row in tables.table("uniqueitems").values():
        base = _base_row(row.get("code", ""))
        group = _name(types[base["type"]]["ItemType"]) if base else ""
        add("uniques", _name(row["index"]), _name(base.get("namestr") or base["code"]) if base
            else "", group, row.get("spawnable") == 1, row.get("version"))
    for row in tables.table("setitems").values():
        base = _base_row(row.get("item", ""))
        add("sets", _name(row["index"]), _name(base.get("namestr") or base["code"]) if base
            else "", _name(row["set"]), row.get("spawnable") == 1, row.get("version"))
    for row in tables.table("runes").values():
        add("runewords", _name(row["Name"]), "", "", row.get("complete") == 1, row.get("version"))
    return out


def load(path: Path = LIST) -> dict[str, list[str]]:
    """The grail list by list key, each name checked against the item tables. A missing file, an
    unknown key, a name the tables lack or a name listed twice raises."""
    if not path.exists():
        raise SystemExit(f"{path} is missing: write the grail list in the format docs/grail.md "
                         "gives")
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    if unknown := set(data) - set(KINDS):
        raise ValueError(f"{path.name}: unknown keys {sorted(unknown)}; expected {list(KINDS)}")
    out: dict[str, list[str]] = {}
    for kind in KINDS:
        names = data.get(kind)
        if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
            raise ValueError(f"{path.name}: {kind} must be a list of names")
        offered = {_norm(n): n for n in candidates()[kind]}
        if missing := [n for n in names if _norm(n) not in offered]:
            raise ValueError(f"{path.name}: {kind} the item tables lack: {missing}")
        seen: set[str] = set()
        if twice := [n for n in names if _norm(n) in seen or seen.add(_norm(n))]:
            raise ValueError(f"{path.name}: {kind} listed twice: {twice}")
        if kind == "uniques":
            if baseless := [offered[_norm(n)] for n in names
                            if not candidates()[kind][offered[_norm(n)]]["base"]]:
                raise ValueError(f"{path.name}: the vendored tables have no base item for "
                                 f"{baseless}; move the d2data pin or leave them off the list")
        out[kind] = [offered[_norm(n)] for n in names]
    return out


def grail(tabs: dict, account: str, realm: str, lists: dict[str, list[str]]) -> dict:
    """Each kind's entries with where the account holds them, from Store.tabs():
    {kind: {"entries": [{"name", "group", "held": [[character, container, tab, cell]]}],
    "found", "total", "unnamed", "off_list"}}. `unnamed` counts unidentified items whose base
    has several entries, so no name; `off_list` names the held items the list leaves out."""
    held: dict[str, dict[str, list]] = {k: {} for k in KINDS}     # by normalized name
    shown: dict[str, str] = {}                                      # normalized name: as read
    unnamed = dict.fromkeys(KINDS, 0)
    rarity_kind = {v: k for k, v in KINDS.items()}
    for (acc, rlm, character, container, tab), cells in tabs.items():
        if (acc, rlm) != (account, realm):
            continue
        for cell, (record, _quantity) in cells.items():
            kind = rarity_kind.get(record["rarity"])
            if kind is None:
                continue
            if not record["name"]:
                unnamed[kind] += 1
                continue
            shown[_norm(record["name"])] = record["name"]
            held[kind].setdefault(_norm(record["name"]), []).append(
                [character, container, tab, cell])
    out = {}
    for kind, names in lists.items():
        on_list = {_norm(n) for n in names}
        entries = [{"name": n, "group": candidates()[kind][n]["group"],
                    "held": held[kind].get(_norm(n), [])} for n in names]
        out[kind] = {"entries": entries, "found": sum(bool(e["held"]) for e in entries),
                     "total": len(entries), "unnamed": unnamed[kind],
                     "off_list": sorted(shown[n] for n in held[kind] if n not in on_list)}
    return out


def _read(path: Path) -> str:
    text = path.read_text(encoding="utf-8").strip() if path.exists() else ""
    if not text:
        raise SystemExit(f"{path.name} is empty: set the account and realm on the Capture page")
    return text


def _text(g: dict) -> str:
    out = []
    for kind, k in g.items():
        out.append(f"{kind}: {k['found']} of {k['total']} found")
        if k["unnamed"]:
            out.append(f"  {k['unnamed']} unidentified with no name")
        if k["off_list"]:
            out.append(f"  held but not on the list: {', '.join(k['off_list'])}")
        missing = [e["name"] for e in k["entries"] if not e["held"]]
        if missing:
            out.append("  missing: " + "; ".join(missing))
    return "\n".join(out) + "\n"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Print the grail of the account and realm set on "
                                             "the Capture page.")
    ap.add_argument("--json", action="store_true", help="print the grail as JSON for the portal")
    ap.add_argument("--candidates", action="store_true",
                    help="print every name the item tables offer, tab-separated, for writing "
                         "the list")
    args = ap.parse_args(argv)
    sys.stdout.reconfigure(encoding="utf-8")
    if args.candidates:
        print("kind\tname\tbase\tgroup\tdrop_flag\tversions")
        for kind, names in candidates().items():
            for name, c in sorted(names.items()):
                print("\t".join([kind, name, c["base"], c["group"], "1" if c["flagged"] else "",
                                 ",".join(str(v) for v in c["versions"] if v is not None)]))
        return 0
    lists = load()
    account, realm = _read(ACCOUNT), _read(REALM)
    s = store.Store()
    try:
        g = grail(s.tabs(), account, realm, lists)
    finally:
        s.close()
    if args.json:
        print(json.dumps({"account": account, "realm": realm, "kinds": g}, ensure_ascii=False))
    else:
        sys.stdout.write(_text(g))
    return 0


if __name__ == "__main__":
    sys.exit(main())
