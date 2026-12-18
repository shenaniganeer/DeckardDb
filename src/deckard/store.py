"""The item store: SQLite is the source of truth, and `deckard_state.md` is rewritten from it after
every change (records/decisions.md, "SQLite holds the item records and the state file is generated
from it" and "A stash tab's record is replaced when every occupied cell has been read").
"""

import json
import sqlite3
from dataclasses import astuple, dataclass
from pathlib import Path

from deckard.settings import ROOT

DB = ROOT / "deckard.db"
STATE = ROOT / "deckard_state.md"

_SCHEMA = """
CREATE TABLE IF NOT EXISTS item (
    account   TEXT NOT NULL,    -- the player's account name, as set on the Capture page
    realm     TEXT NOT NULL,
    character TEXT NOT NULL,    -- '' for the account's shared tabs
    container TEXT NOT NULL,    -- stash, inventory, cube, equipped
    tab       TEXT NOT NULL,    -- '' where the container has no tabs
    cell      TEXT NOT NULL,    -- 'column,row' of the item's top-left cell, or an equipment slot
    quantity  INTEGER NOT NULL, -- stack count in the Gems, Materials and Runes tabs, else 1
    record    TEXT NOT NULL,    -- the item record (deckard.item.build) as JSON
    PRIMARY KEY (account, realm, character, container, tab, cell)
);
CREATE TABLE IF NOT EXISTS progress (   -- a grid tab whose occupied cells are not all read yet
    account   TEXT NOT NULL,
    realm     TEXT NOT NULL,
    character TEXT NOT NULL,
    container TEXT NOT NULL,
    tab       TEXT NOT NULL,
    cells     TEXT NOT NULL,    -- JSON {'column,row': latest state, e empty or o occupied}
    read      TEXT NOT NULL,    -- JSON list of the item cells read in this pass
    PRIMARY KEY (account, realm, character, container, tab)
);
CREATE TABLE IF NOT EXISTS sheet (      -- a character as its sheet last read
    account   TEXT NOT NULL,
    realm     TEXT NOT NULL,
    character TEXT NOT NULL,
    class     TEXT NOT NULL,    -- the game's class name
    level     INTEGER NOT NULL,
    PRIMARY KEY (account, realm, character)
);
CREATE TABLE IF NOT EXISTS skill (      -- levels, from a fully read skill tree tab
    account   TEXT NOT NULL,
    realm     TEXT NOT NULL,
    character TEXT NOT NULL,
    tab       TEXT NOT NULL,
    skill     TEXT NOT NULL,    -- as the game prints it
    level     INTEGER NOT NULL, -- as the tree prints it, item +skills included

    PRIMARY KEY (account, realm, character, skill)
);
CREATE TABLE IF NOT EXISTS mercenary (  -- a character's mercenary; its items are container 'mercenary'
    account   TEXT NOT NULL,
    realm     TEXT NOT NULL,
    character TEXT NOT NULL,
    name      TEXT NOT NULL,
    kind      TEXT NOT NULL,    -- as the mercenary screen prints it
    level     INTEGER NOT NULL,
    PRIMARY KEY (account, realm, character)
)
"""
_COLUMNS = ("account", "realm", "character", "container", "tab", "cell", "name", "base", "rarity", "flags",
            "rolls", "quantity")
# The state file's sections after the items: heading, column line, query.
_SECTIONS = (
    ("Characters", "account|realm|character|class|level",
     "SELECT account, realm, character, class, level FROM sheet ORDER BY 1, 2, 3"),
    ("Skills", "account|realm|character|tab|skill|level",
     "SELECT account, realm, character, tab, skill, level FROM skill ORDER BY 1, 2, 3, 4, 5"),
    ("Mercenaries", "account|realm|character|name|kind|level",
     "SELECT account, realm, character, name, kind, level FROM mercenary ORDER BY 1, 2, 3"),
)


@dataclass(frozen=True)
class Place:
    account: str
    realm: str
    character: str
    container: str
    tab: str
    cell: str


class Store:
    def __init__(self, db: Path = DB, state: Path = STATE):
        self.state = state
        self.con = sqlite3.connect(db)
        # The first skill table held hard points and was never written to.
        if "hard" in [r[1] for r in self.con.execute("PRAGMA table_info(skill)")]:
            self.con.execute("DROP TABLE skill")
        self.con.executescript(_SCHEMA)
        columns = [r[1] for r in self.con.execute("PRAGMA table_info(item)")]
        if "account" not in columns:
            self.con.close()
            raise RuntimeError(f"{db} predates the account column: delete it and capture again")

    def close(self):
        self.con.close()

    def put(self, place: Place, record: dict, quantity: int = 1):
        """Records the item read at one place, replacing what was there."""
        with self.con:
            self._insert(place, record, quantity)
        self.write_state()

    def remove(self, place: Place):
        """Drops the item stored at one place."""
        with self.con:
            self.con.execute("DELETE FROM item WHERE account=? AND realm=? AND character=? AND "
                             "container=? AND tab=? AND cell=?", astuple(place))
        self.write_state()

    def replace_tab(self, account: str, realm: str, character: str, container: str, tab: str,
                    items: dict[str, tuple[dict, int]]):
        """Replaces a fully read tab's items with what was read, by cell: (record, quantity).
        Items no longer there drop out, and so does the tab's progress."""
        key = (account, realm, character, container, tab)
        with self.con:
            for table in ("item", "progress"):
                self.con.execute(f"DELETE FROM {table} WHERE account=? AND realm=? AND "
                                 "character=? AND container=? AND tab=?", key)
            for cell, (record, quantity) in items.items():
                self._insert(Place(account, realm, character, container, tab, cell), record,
                             quantity)
        self.write_state()

    def save_progress(self, key: tuple, cells: dict[str, str], read: list[str]):
        """Records how far an unfinished grid tab has been read: each cell's latest state and the
        cells of the items read so far, whose records `put` has stored."""
        with self.con:
            self.con.execute("INSERT OR REPLACE INTO progress VALUES (?, ?, ?, ?, ?, ?, ?)",
                             (*key, json.dumps(cells), json.dumps(read)))

    def progress(self) -> dict[tuple, tuple[dict[str, str], list[str]]]:
        """Every unfinished tab's progress, by (account, realm, character, container, tab)."""
        return {tuple(key): (json.loads(cells), json.loads(read)) for *key, cells, read in
                self.con.execute("SELECT * FROM progress")}

    def tabs(self) -> dict[tuple, dict[str, tuple[dict, int]]]:
        """Every stored item, by (account, realm, character, container, tab), then by cell:
        (record, quantity)."""
        out: dict[tuple, dict[str, tuple[dict, int]]] = {}
        for *key, cell, quantity, record in self.con.execute(
                "SELECT account, realm, character, container, tab, cell, quantity, record FROM item"):
            out.setdefault(tuple(key), {})[cell] = (json.loads(record), quantity)
        return out

    def put_sheet(self, account: str, realm: str, character: str, cls: str, level: int):
        """Records a character's class and level, rewriting the state file only on a change."""
        key = (account, realm, character)
        if self.sheets().get(key) == (cls, level):
            return
        with self.con:
            self.con.execute("INSERT OR REPLACE INTO sheet VALUES (?, ?, ?, ?, ?)",
                             (*key, cls, level))
        self.write_state()

    def sheets(self) -> dict[tuple, tuple[str, int]]:
        """Every character's (class, level), by (account, realm, character)."""
        return {tuple(key): (cls, level) for *key, cls, level in
                self.con.execute("SELECT account, realm, character, class, level FROM sheet")}

    def replace_skill_tab(self, account: str, realm: str, character: str, tab: str,
                          levels: dict[str, int]):
        """Replaces a fully read skill tree tab's levels, by skill name; a skill at 0 (an empty
        box in the tree) is left out."""
        key = (account, realm, character)
        with self.con:
            self.con.execute("DELETE FROM skill WHERE account=? AND realm=? AND character=? AND "
                             "tab=?", (*key, tab))
            self.con.executemany("INSERT OR REPLACE INTO skill VALUES (?, ?, ?, ?, ?, ?)",
                                 [(*key, tab, name, n) for name, n in levels.items() if n])
        self.write_state()

    def skills(self) -> dict[tuple, dict[str, tuple[str, int]]]:
        """Every character's skill levels by (account, realm, character), then by skill:
        (tab, level)."""
        out: dict[tuple, dict[str, tuple[str, int]]] = {}
        for *key, tab, name, level in self.con.execute(
                "SELECT account, realm, character, tab, skill, level FROM skill ORDER BY tab, skill"):
            out.setdefault(tuple(key), {})[name] = (tab, level)
        return out

    def put_mercenary(self, account: str, realm: str, character: str, name: str, kind: str,
                      level: int):
        """Records a character's mercenary, rewriting the state file only on a change."""
        key = (account, realm, character)
        if self.mercenaries().get(key) == (name, kind, level):
            return
        with self.con:
            self.con.execute("INSERT OR REPLACE INTO mercenary VALUES (?, ?, ?, ?, ?, ?)",
                             (*key, name, kind, level))
        self.write_state()

    def mercenaries(self) -> dict[tuple, tuple[str, str, int]]:
        """Every character's mercenary (name, kind, level), by (account, realm, character)."""
        return {tuple(key): (name, kind, level) for *key, name, kind, level in self.con.execute(
            "SELECT account, realm, character, name, kind, level FROM mercenary")}

    def _insert(self, p: Place, record: dict, quantity: int):
        self.con.execute("INSERT OR REPLACE INTO item VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                         (p.account, p.realm, p.character, p.container, p.tab, p.cell, quantity,
                          json.dumps(record, ensure_ascii=False)))

    def write_state(self):
        """Rewrites the state file: one pipe-delimited line per stored item, then the characters,
        their skill levels, their mercenaries, their advanced stats and their hard skill points,
        each under its own heading."""
        rows = self.con.execute("SELECT account, realm, character, container, tab, cell, quantity, "
                                "record FROM item "
                                "ORDER BY account, realm, character, container, tab, cell")
        out = ["# Deckard state", "", "Generated from deckard.db; never edit.", "",
               "|".join(_COLUMNS)]
        for account, realm, character, container, tab, cell, quantity, record in rows:
            out.append("|".join([account, realm, character, container, tab, cell]
                                + _line(json.loads(record))
                                + [str(quantity)]))
        for heading, columns, query in _SECTIONS:
            rows = self.con.execute(query).fetchall()
            if rows:
                out += ["", f"## {heading}", "", columns]
                out += ["|".join(map(str, row)) for row in rows]
        out += _figures(self.tabs(), self.sheets(), self.skills())
        tmp = self.state.with_suffix(".tmp")
        tmp.write_text("\n".join(out) + "\n", encoding="utf-8")
        tmp.replace(self.state)


def _figures(tabs: dict, sheets: dict, trees: dict) -> list[str]:
    """The state file's advanced stats and hard skill points sections (docs/stats.md): a
    character's non-zero figures by weapon set, or why they cannot be worked out."""
    from deckard import stats     # stats imports this module

    adv, hard = [], []
    for key, figs in stats.every_character(tabs, sheets, trees).items():
        if isinstance(figs, stats.StatsError):
            adv.append("|".join([*key, "", "cannot be worked out: "
                                 + "; ".join(str(figs).splitlines())]))
            continue
        for ws, values in figs.sets.items():
            adv.append("|".join([*key, ws, "; ".join(f"{k} {v}" for k, v in values.items() if v)]))
        hard.append("|".join([*key, figs.fit, "; ".join(f"{k} {v}" for k, v in figs.hard.items())]))
    out = []
    for heading, columns, rows in (
            ("Advanced stats", "account|realm|character|weapon set|figures", adv),
            ("Hard skill points", "account|realm|character|weapon set|points", hard)):
        if rows:
            out += ["", f"## {heading}", "", columns, *rows]
    return out


def _line(r: dict) -> list[str]:
    """An item's name, base, rarity, flags and rolls as state-file fields."""
    flags = (["eth"] if r["ethereal"] else []) + ([f"{r['sockets']}os"] if r["sockets"] else []) \
        + (["unid"] if r.get("unidentified") else [])
    rolls = dict.fromkeys(x["line"] for x in r["rolls"])     # a damage pair is two rolls of one line
    return [r["name"], r["base"], r["rarity"], " ".join(flags), "; ".join(rolls)]
