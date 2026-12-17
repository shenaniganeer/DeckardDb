"""The armed capture loop: while the capture key has armed it, each still frame with a panel open is
read once. The hovered item is placed by the game's green tint of its cells; a stash tab, the
inventory or the cube is written to the store once every occupied cell has been read, and the
Gems, Materials and Runes tabs once every slot's count has been seen (records/decisions.md;
method: docs/capture.md).

    uv run deckard-capture

The Capture page in the portal shows `deckard_status.json`, which this loop writes, and sets the
account in `deckard_account.txt` and the realm in `deckard_realm.txt`, which it reads.
"""

import json
import os
import sys
import time
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

# dxcam converts each grab's colours on OpenMP threads, which by default spin between grabs: at
# four grabs a second they never sleep and take ~4 cores. Passive threads sleep (grab ~2.5 ms
# either way). OpenMP reads this when its runtime loads, before dxcam is imported in run().
os.environ.setdefault("OMP_WAIT_POLICY", "PASSIVE")

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from deckard import counts, item, panels, parser, settings, sheet, skills, tooltip, window
from deckard.settings import ROOT
from deckard.store import Place, Store

GRIDS = Path(__file__).parent / "data" / "grids.toml"
STATUS = ROOT / "deckard_status.json"
REALM = ROOT / "deckard_realm.txt"
ACCOUNT = ROOT / "deckard_account.txt"
REFERENCES = ROOT / "samples" / "references"
TICK_S = 0.25
STILL = 1.0          # mean abs difference between two grabs, per channel, below which the image is still
STEP = 8             # every STEP-th pixel is compared for stillness
# Cell ring pixels (a 4 px ring inside the cell), per channel.
EMPTY_MAX = 35       # every channel at most this: an empty cell's pixel
DARK_SHARE = 0.6     # an empty cell's ring is at least this share empty pixels
GREEN_MIN = 30       # a hover-tinted pixel's green is at least this
GREEN_MAX = 100      # and at most this: the tint is a dull green, about (15, 94, 17); green item
                     # art and set-item text run brighter, mostly 170-255
TINT = 1.6           # and at least this many times its red and its blue
GREEN_SHARE = 0.09   # a hovered cell's ring is at least this share tinted pixels: a belt's art
                     # leaves 0.11; art and text outside a hover reach 0.07
UNDER = 0.5          # a cell or slot at least this share inside a tooltip's box is under it
BARE = 5.0           # mean brightness difference from the empty inventory reference's slot below
                     # which an equipment slot is empty: empty slots measure 0.2 at most, worn 10+
LIT_RATIO = 2.0     # a weapon set tab under a tooltip is lit when this many times the other's mean
CENTRED = 3        # px; a mirrored tooltip's centre and its item's lie at most this far apart


@dataclass(frozen=True)
class Grid:
    origin: tuple[float, float]
    pitch: float
    size: int
    columns: int
    rows: int

    def box(self, c: int, r: int) -> tuple[int, int, int, int]:
        x, y = round(self.origin[0] + c * self.pitch), round(self.origin[1] + r * self.pitch)
        return x, y, x + self.size - 1, y + self.size - 1


def load_layout(path: Path = GRIDS) -> tuple[dict[str, Grid], dict[str, tuple], dict[str, dict]]:
    """The item grids by container, the equipment slots by name, and each hand's weapon set tabs:
    hand -> {"I": box, "II": box}."""
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    grids = {k: Grid(tuple(v["origin"]), v["pitch"], v["size"], v["columns"], v["rows"])
             for k, v in data["grid"].items()}
    sets = {hand: {k: tuple(b) for k, b in v.items()} for hand, v in data["weapon_set"].items()}
    return grids, {k: tuple(v) for k, v in data["equipped"].items()}, sets


def load_mercenary(path: Path = GRIDS) -> dict[str, tuple]:
    """The mercenary screen's equipment slots by name."""
    return {k: tuple(v) for k, v in tomllib.loads(path.read_text(encoding="utf-8"))["mercenary"].items()}


def weapon_set(rgb: np.ndarray, sets: dict[str, dict], touched) -> str | None:
    """"I" or "II", whichever set's tab is drawn lit; a hand whose tabs a tooltip touches counts
    only when its lit tab is at least LIT_RATIO times the other's brightness (records/decisions.md,
    "A weapon set tab under a tooltip is read when it stands out"). None when no hand counts or
    the hands disagree."""
    lit = set()
    for tabs in sets.values():
        mean = {k: rgb[y0:y1 + 1, x0:x1 + 1].mean() for k, (x0, y0, x1, y1) in tabs.items()}
        top = max(mean, key=mean.get)
        if any(touched(b) for b in tabs.values()) and \
                mean[top] < LIT_RATIO * min(v for k, v in mean.items() if k != top):
            continue
        lit.add(top)
    return lit.pop() if len(lit) == 1 else None


def _ring(rgb: np.ndarray, box) -> np.ndarray:
    """The pixels of a 4 px ring just inside the box, as int16 rows of (r, g, b)."""
    x0, y0, x1, y1 = box
    cell = rgb[y0 + 3:y1 - 2, x0 + 3:x1 - 2].astype(np.int16)
    return np.concatenate([cell[:4].reshape(-1, 3), cell[-4:].reshape(-1, 3),
                           cell[:, :4].reshape(-1, 3), cell[:, -4:].reshape(-1, 3)])


def _green(ring: np.ndarray) -> float:
    """The share of the ring's pixels in the hover's green tint."""
    r, g, b = ring[:, 0], ring[:, 1], ring[:, 2]
    return float(np.mean((g >= GREEN_MIN) & (g <= GREEN_MAX) & (g >= TINT * np.maximum(r, b))))


def _tint(rgb: np.ndarray, box) -> str:
    """"e" empty, "h" hovered (green), "o" holding an item, from a ring just inside the box: the
    item's art may fill most of it, so a share of green pixels marks the hover. A tooltip over the
    cell darkens it by about half and keeps its hue, so a covered cell reads the same."""
    ring = _ring(rgb, box)
    if _green(ring) >= GREEN_SHARE:
        return "h"
    if np.mean(ring.max(axis=1) <= EMPTY_MAX) >= DARK_SHARE:
        return "e"
    return "o"


def _share(box, other) -> float:
    """The share of `box`'s area inside `other`."""
    w = min(box[2], other[2]) - max(box[0], other[0]) + 1
    h = min(box[3], other[3]) - max(box[1], other[1]) + 1
    return max(w, 0) * max(h, 0) / ((box[2] - box[0] + 1) * (box[3] - box[1] + 1))


def cells(rgb: np.ndarray, grid: Grid) -> dict[tuple[int, int], str]:
    """Each cell: (column, row) -> "e", "o" or "h"."""
    return {(c, r): _tint(rgb, grid.box(c, r))
            for c in range(grid.columns) for r in range(grid.rows)}


def hovered(seen: dict[tuple[int, int], str]) -> set[tuple[int, int]]:
    return {k for k, v in seen.items() if v == "h"}


def _groups(grid: Grid, cells_: set[tuple[int, int]]) -> list[tuple[int, int, int, int]]:
    """The pixel box of each group of touching (8-connected) cells. A set item's green text tints
    cells under its tooltip apart from the item, so each group is a separate hovered item."""
    left, out = set(cells_), []
    while left:
        stack = [left.pop()]
        group = set(stack)
        while stack:
            c, r = stack.pop()
            for k in [(c + i, r + j) for i in (-1, 0, 1) for j in (-1, 0, 1)]:
                if k in left:
                    left.remove(k)
                    group.add(k)
                    stack.append(k)
        out.append((grid.box(min(c for c, _ in group), 0)[0], grid.box(0, min(r for _, r in group))[1],
                    grid.box(max(c for c, _ in group), 0)[2], grid.box(0, max(r for _, r in group))[3]))
    return out


def _beside(rgb: np.ndarray, grids: list[Grid]) -> tuple[int, int, int, int] | None:
    """The pixel box spanning the hovered cells, when exactly one of `grids` shows any."""
    shown = [(grid, hovered(cells(rgb, grid))) for grid in grids]
    shown = [(grid, h) for grid, h in shown if h]
    if len(shown) != 1:
        return None
    grid, h = shown[0]
    return (grid.box(min(c for c, _ in h), 0)[0], grid.box(0, min(r for _, r in h))[1],
            grid.box(max(c for c, _ in h), 0)[2], grid.box(0, max(r for _, r in h))[3])


def footprint(size: tuple[int, int], green: np.ndarray) -> frozenset:
    """The cells an item of `size` (width, height) covers: the placement whose cells' rings hold
    the most green, from `green`, each cell's green share indexed [column, row]. The hover tints
    the item's every cell, but art or a tooltip breaks the green within a cell, and green item art
    or a set item's green text adds some outside, so the hovered cells alone give neither the shape
    nor always the corner."""
    w, h = size
    columns, rows = green.shape
    if w > columns or h > rows:
        raise ValueError(f"a {w}x{h} item does not fit a {columns}x{rows} grid")
    sums = sliding_window_view(green, (w, h)).sum(axis=(2, 3))
    best = sums.max()
    ties = np.argwhere(sums == best)
    if len(ties) > 1:
        raise ValueError(f"{len(ties)} {w}x{h} placements fit the hovered cells equally")
    c, r = ties[0]
    return frozenset((int(c) + i, int(r) + j) for i in range(w) for j in range(h))


@dataclass
class Tab:
    """What has been seen of one grid tab: each cell's latest state, and the items read by their
    top-left cell with the cells they cover."""
    cells: dict[tuple[int, int], str] = field(default_factory=dict)
    items: dict[str, tuple[dict, frozenset]] = field(default_factory=dict)
    stored: dict | None = None
    saved: tuple | None = None                  # the progress last saved, while unfinished

    def progress(self) -> tuple[dict[str, str], list[str]]:
        return ({f"{c},{r}": v for (c, r), v in self.cells.items()}, sorted(self.items))

    def observe(self, seen: dict[tuple[int, int], str]):
        for k, v in seen.items():
            self.cells[k] = "o" if v == "h" else v
        # An item read earlier whose every cell now shows empty was moved or taken out; dark art
        # can make one of its cells read empty (records/decisions.md).
        self.items = {k: v for k, v in self.items.items()
                      if not all(self.cells.get(c) == "e" for c in v[1])}

    def read(self, covers: set[tuple[int, int]], record: dict) -> str:
        """Files the item read over `covers` under its top-left cell, which it returns."""
        for k in [k for k, v in self.items.items() if v[1] & covers]:
            del self.items[k]
        c, r = min(x for x, _ in covers), min(y for _, y in covers)
        self.items[f"{c},{r}"] = (record, frozenset(covers))
        return f"{c},{r}"

    def unread(self, grid: Grid) -> list[tuple[int, int]]:
        """Cells not yet seen, or holding an item not yet read."""
        done = set().union(*(v[1] for v in self.items.values())) if self.items else set()
        return [(c, r) for r in range(grid.rows) for c in range(grid.columns)
                if self.cells.get((c, r)) != "e" and (c, r) not in done]


@dataclass
class Worn:
    """A character's equipment read so far, by slot, and the slots seen empty. A hand slot is named
    with its weapon set, as "right hand II"."""
    items: dict[str, dict] = field(default_factory=dict)
    empty: set[str] = field(default_factory=set)


@dataclass
class Fixed:
    """What has been seen of a Gems, Materials or Runes tab: each slot's latest count."""
    seen: dict[str, int] = field(default_factory=dict)
    stored: dict | None = None


def fixed_record(name: str) -> dict:
    return {"name": name, "base": name, "code": item._base_code(name), "rarity": "normal",
            "ethereal": False, "sockets": 0, "rolls": [], "review": []}


def label(record: dict) -> str:
    """The item's name, or for an unidentified one its base names no single entry of,
    "unidentified <base>"."""
    return record["name"] or f"unidentified {record['base']}"


class Loop:
    """Reads still frames into the store. `frame` is the whole of one read, so a test drives it
    with screenshots."""

    def __init__(self, store: Store, references: dict, realm: Path = REALM,
                 status: Path = STATUS, account: Path = ACCOUNT):
        self.store, self.references = store, references
        self.realm_path, self.status_path, self.account_path = realm, status, account
        self.anchors = panels.load()
        self.glyphs = parser.load_glyphs()
        self.digits = counts.load()
        self.skill_digits = skills.load()
        # Each skill tree tab's levels seen so far, and as last stored, by (account, realm,
        # character, skilldesc page).
        self.skill_seen: dict[tuple, dict] = {}
        self.skill_stored: dict[tuple, dict] = {}
        self.slots = counts.slots()
        self.unnamed = counts.unnamed()
        self.grids, self.equipped, self.sets = load_layout()
        self.merc = load_mercenary()
        self.character: str | None = None
        self.page: int | None = None
        self.shown: dict | None = None          # the stash tab and page last seen on screen
        # At character selection, the highlighted entry's rows (() for none), else None; and the
        # character highlighted there, played once the game leaves it.
        self.at_menu: tuple | None = None
        self.selected: str | None = None
        self.tabs: dict[tuple, Tab | Fixed] = {}
        self.seed()
        self.armed = False
        self.pid: int | None = os.getpid()      # None once the loop has stopped
        self.message = ""
        self.last = ""

    def seed(self):
        """Starts each stored tab as read: a tab is stored only once every cell or slot has been
        seen, so its items' cells are read and every other cell was empty, and a slot not stored
        held none. An unfinished grid tab starts where its saved progress left it."""
        tabs, progress = self.store.tabs(), self.store.progress()
        for key in tabs.keys() | progress.keys():
            stored = tabs.get(key, {})
            container, name = key[3], key[4]
            if container in ("equipped", "mercenary"):
                self.tabs[key] = Worn({k: v[0] for k, v in stored.items()})
            elif container == "stash" and name in self.slots:
                self.tabs[key] = Fixed({n: stored[n][1] if n in stored else 0
                                        for n in self.slots[name]}, stored)
            elif container in self.grids:
                grid = self.grids[container]
                tab = Tab({(c, r): "e" for c in range(grid.columns) for r in range(grid.rows)},
                          stored=stored)
                for cell, (record, _) in stored.items():
                    c, r = map(int, cell.split(","))
                    w, h = item.size(record["code"])
                    covers = frozenset((c + i, r + j) for i in range(w) for j in range(h))
                    tab.items[cell] = (record, covers)
                    tab.cells.update(dict.fromkeys(covers, "o"))
                if key in progress:
                    # Stored items outside this pass's reads may since have moved, so they
                    # count as unread.
                    cells, read = progress[key][0], set(progress[key][1])
                    tab.cells = {tuple(map(int, k.split(","))): v for k, v in cells.items()}
                    tab.items = {k: v for k, v in tab.items.items() if k in read}
                    tab.saved = tab.progress()
                self.tabs[key] = tab

    def realm(self) -> str | None:
        return _setting(self.realm_path)

    def account(self) -> str | None:
        return _setting(self.account_path)

    def menu(self, rgb: np.ndarray):
        """At character selection: no character is played, so the status shows only the shared
        tabs; the highlighted character is read, to be played once the game leaves the screen
        (records/decisions.md, "Character selection clears the character")."""
        rows = sheet.highlighted(rgb) or ()
        if rows == self.at_menu:
            return
        self.at_menu = rows
        self.character = self.page = self.shown = None
        try:
            self.selected = sheet.selected(rgb).name
            self.message = f"At character selection: {self.selected}."
        except sheet.SheetError as e:
            self.selected = None
            self.message = f"At character selection; the highlighted character is not read: {e}"
        self.write_status()

    def enter(self):
        """The game has left character selection with the character last highlighted there."""
        self.at_menu = None
        self.character = self.selected
        self.message = ""
        self.write_status()

    def frame(self, rgb: np.ndarray):
        """Reads one still frame and writes the status file."""
        try:
            self.message = self._frame(rgb) or ""
        except Exception as e:                  # one bad frame is reported, never fatal
            self.message = f"{type(e).__name__}: {e}"
        self.write_status()

    def _frame(self, rgb: np.ndarray) -> str | None:
        if rgb.shape[1::-1] != panels.SIZE:
            return f"the game is {rgb.shape[1]}x{rgb.shape[0]}; capture reads 2560x1440 only"
        p = panels.detect(rgb, self.anchors)
        if p.menu:
            self.menu(rgb)
            return self.message
        if self.at_menu is not None:
            self.enter()
        if p.left == "stash":
            self.shown = {"tab": p.tab, "page": p.page}
        read = sheet.read(rgb) if p.left == "character" else None
        if read:
            self.character = read.name
        if p.left != "stash" or p.tab != "shared":
            self.page = None
        elif p.page is not None:
            self.page = p.page
        account, realm = self.account(), self.realm()
        if account is None or realm is None:
            return "Set the account and realm on the Capture page."
        where = (account, realm)
        if read:
            self.store.put_sheet(*where, read.name, read.cls, read.level)
        tips = None                                 # from the whole frame, when searched there
        views = []                                  # (tab key, grid) shown in this frame
        if p.left == "stash" and p.tab in self.slots:
            if self.unnamed.get(p.tab):
                return (f"The {p.tab} tab is not read until its slots are named: "
                        + ", ".join(self.unnamed[p.tab]) + " (src/deckard/data/slots.toml).")
            # These tabs show no hover tint, so their tooltip is looked for over the whole frame.
            tips = tooltip.find(rgb, self.references)
            self._fixed(rgb, where, p.tab, [(t.left, t.top, t.right, t.bottom) for t in tips])
        elif p.left == "stash":
            if p.tab == "shared" and self.page is None:
                return "Turn a shared stash page so its label shows."
            owner = "" if p.tab == "shared" else self.character
            tab = f"shared {self.page}" if p.tab == "shared" else p.tab
            views.append(((*where, owner, "stash", tab), self.grids["stash"]))
        elif p.left == "cube":
            views.append(((*where, self.character, "cube", ""), self.grids["cube"]))
        if p.right == "inventory":
            views.append(((*where, self.character, "inventory", ""), self.grids["inventory"]))
        if any(k[2] is None for k, _ in views) or (p.left == "mercenary" and self.character is None):
            return "Open the character sheet so capture knows the character."
        merc_key = (*where, self.character, "mercenary", "")
        seen = {key: cells(rgb, grid) for key, grid in views}
        # The tooltip is looked for only around the hovered grid items and equipment slots
        # (records/decisions.md, "The tooltip is looked for only around the hovered item"); a
        # frame with a hovered item where none is found observes no grid cells, since cells under
        # a tooltip not found would read empty.
        observe = tips is not None
        beside = None
        if tips is None:
            items = [box for key, grid in views for box in _groups(grid, hovered(seen[key]))]
            if p.right == "inventory":
                items += [box for box in self.equipped.values() if _tint(rgb, box) == "h"]
            if p.left == "mercenary":
                items += [box for box in self.merc.values() if _tint(rgb, box) == "h"]
            tips = tooltip.near(rgb, self.references, items) if items else []
            # With nothing hovered, while a shown tab has cells never seen, the whole frame is
            # searched, and a frame with no tooltip there observes its cells (records/decisions.md,
            # "A tab's cells are seen before any item is hovered").
            # So too while a shown cell reads otherwise than last seen, as when an item is taken
            # out or put in (records/decisions.md, "A changed cell is seen with nothing hovered").
            search = any(len(self.tabs[k].cells) < grid.columns * grid.rows
                         if k in self.tabs else True for k, grid in views)
            if not items and not search:
                search = any(self.tabs[k].cells.get(c) != v
                             for k, _ in views for c, v in seen[k].items())
            # So too while an equipment slot reads empty but is not known empty, as after a
            # weapon swap shows the other set's hands.
            if not items and not search and p.right == "inventory":
                search = self._unseen_bare(rgb, (*where, self.character, "equipped", ""))
            if not items and not search and p.left == "mercenary":
                worn = self.tabs.get(merc_key)
                search = any(self._bare(rgb, box, "mercenary-empty")
                             and (worn is None or name not in worn.empty)
                             for name, box in self.merc.items())
            if not items and search:
                tips = tooltip.find(rgb, self.references)
                observe = not tips
            else:
                # A tooltip side over empty cells shows nothing; with no tooltip found, one beside
                # the hovered grid item is looked for with that side mirrored (records/decisions.md,
                # "A tooltip side that cannot be seen is mirrored about the hovered item").
                if not tips:
                    beside = _beside(rgb, [grid for _, grid in views])
                    if beside is not None:
                        tips = tooltip.near(rgb, self.references, [beside], mirrored=True)
                observe = bool(tips)
        covered = [(t.left, t.top, t.right, t.bottom) for t in tips]
        # A tooltip's text and darkening make the cells under it unreliable as empty or not; the
        # hover's green shows through, but so does a set item's green text, so a hover seen clear
        # of every tooltip wins over one seen under a tooltip.
        touched = lambda box: any(counts.overlaps(box, b) for b in covered)
        under = lambda box: max((_share(box, b) for b in covered), default=0) >= UNDER
        found = []                                  # (under a tooltip, tab key, tab, grid or slot)
        for key, grid in views:
            tab = self.tabs.setdefault(key, Tab())
            if observe:
                tab.observe({k: v for k, v in seen[key].items() if not touched(grid.box(*k))})
            for hid in (True, False):
                if any(under(grid.box(*k)) == hid for k in hovered(seen[key])):
                    found.append((hid, key, tab, grid))
        no_set = False                              # a hand slot hovered while the set is unknown
        if p.right == "inventory":
            key = (*where, self.character, "equipped", "")
            worn = self.tabs.setdefault(key, Worn())
            active = weapon_set(rgb, self.sets, touched)
            for name, box in self.equipped.items():
                if _tint(rgb, box) != "h":
                    if observe and not touched(box) and self._bare(rgb, box):
                        at = f"{name} {active}" if name in self.sets else name
                        if name not in self.sets or active is not None:
                            self._unequip(key, worn, at)
                    continue
                if name in self.sets:
                    if active is None:
                        no_set = True
                        continue
                    name = f"{name} {active}"
                found.append((under(box), key, worn, name))
        if p.left == "mercenary":
            worn = self.tabs.setdefault(merc_key, Worn())
            hover = False
            for name, box in self.merc.items():
                if _tint(rgb, box) == "h":
                    hover = True
                    found.append((under(box), merc_key, worn, name))
                elif observe and not touched(box) and self._bare(rgb, box, "mercenary-empty"):
                    self._unequip(merc_key, worn, name)
            # A tooltip over the name or level line, or one not found for a hovered slot, would
            # be read as the mercenary's text.
            if not hover and not any(touched(b) for b in (sheet.MERC_NAME, sheet.MERC_LEVEL)):
                m = sheet.mercenary(rgb)
                self.store.put_mercenary(*where, self.character, m.name, m.kind, m.level)
        if any(not f[0] for f in found):
            found = [f for f in found if not f[0]]
        if len(found) > 1:
            return "More than one item shows as hovered; not read."
        if no_set and not found:
            return "A tooltip covers the weapon set tabs; the hovered weapon is not read."
        # Green item art shows as hovered with no tooltip at all, so only several tooltips are told.
        if found and len(tips) > 1:
            return f"A hovered item shows {len(tips)} tooltips, not one; not read."
        if found and tips:
            _, key, tab, at = found[0]
            record = item.build(parser.read(rgb, tips[0], self.glyphs)["lines"])
            if isinstance(tab, Worn):
                self.store.put(Place(*key, at), record)
                tab.items[at] = record
                tab.empty.discard(at)
                self.last = f"{label(record)}, {'mercenary ' if key[3] == 'mercenary' else ''}{at}"
            else:
                green = np.array([[_green(_ring(rgb, at.box(c, r))) for r in range(at.rows)]
                                  for c in range(at.columns)])
                covers = footprint(item.size(record["code"]), green)
                if beside is not None:
                    x0 = at.box(*min(covers))[0]
                    x1 = at.box(*max(covers))[2]
                    if abs((tips[0].left + tips[0].right) / 2 - (x0 + x1) / 2) > CENTRED:
                        return (f"{label(record)}: its tooltip was placed by centring, but the "
                                "item is not centred under it; not read.")
                cell = tab.read(covers, record)
                self.store.put(Place(*key, cell), record)
                self.last = f"{label(record)}, {' '.join(filter(None, key[3:]))} {cell}"
        for key, grid in views:
            self._flush(key, grid)
        if p.right == "skills" and p.skill_tab is not None:
            return self._skills(rgb, where, p.skill_tab, covered)
        return None

    def _skills(self, rgb, where, index: int, covered) -> str | None:
        """Reads the shown skill tree tab's levels, and stores them once every box has been seen
        clear of tooltips."""
        if self.character is None:
            return "Open the character sheet so capture knows the character."
        sheet_read = self.store.sheets().get((*where, self.character))
        if sheet_read is None:
            return "Open the character sheet so capture knows the class."
        cls = sheet_read[0]
        at = skills.shown(cls, index)
        key = (*where, self.character, skills.TABS - index)
        seen = self.skill_seen.setdefault(key, {})
        seen.update(skills.read(rgb, self.skill_digits, covered))
        if len(seen) < len(skills.boxes()):
            return None
        stray = sorted(rc for rc, n in seen.items() if n and rc not in at)
        if stray:
            raise ValueError(f"skill tree boxes {stray} hold a level but no {cls} skill")
        levels = {name: seen[rc] for rc, name in at.items()}
        if self.skill_stored.get(key) != levels:
            tab = skills.tab_name(skills.codes()[cls], skills.TABS - index)
            self.store.replace_skill_tab(*where, self.character, tab, levels)
            self.skill_stored[key] = levels
        return None

    def _bare(self, rgb, box, reference: str = "inventory") -> bool:
        """Whether the equipment slot shows the empty `reference` screenshot's picture of it."""
        x0, y0, x1, y1 = box
        empty = self.references[reference][y0:y1, x0:x1]
        return float(np.abs(rgb[y0:y1, x0:x1].astype(np.float32).mean(2) - empty).mean()) < BARE

    def _unseen_bare(self, rgb, key) -> bool:
        """Whether an equipment slot, a hand under the active weapon set, reads empty but is not
        known empty. Called with nothing hovered, so no tooltip covers the set tabs."""
        worn = self.tabs.get(key)
        active = weapon_set(rgb, self.sets, lambda box: False)
        for name, box in self.equipped.items():
            if name in self.sets:
                if active is None:
                    continue
                name = f"{name} {active}"
            if self._bare(rgb, box) and (worn is None or name not in worn.empty):
                return True
        return False

    def _unequip(self, key, worn: Worn, slot: str):
        """Records the slot as seen empty, dropping a stored item that was there."""
        worn.empty.add(slot)
        if worn.items.pop(slot, None) is not None:
            self.store.remove(Place(*key, slot))

    def _flush(self, key, grid):
        """Replaces the tab's stored items once every occupied cell has been read; until then,
        saves how far it has been read."""
        tab = self.tabs[key]
        if tab.unread(grid):
            if (now := tab.progress()) != tab.saved:
                self.store.save_progress(key, *now)
                tab.saved = now
            return
        now = {cell: (rec, 1) for cell, (rec, _) in tab.items.items()}
        if now != tab.stored or tab.saved is not None:
            self.store.replace_tab(*key, now)
            tab.stored, tab.saved = now, None

    def _fixed(self, rgb, where, name, covered):
        key = (*where, "", "stash", name)
        tab = self.tabs.setdefault(key, Fixed())
        # The hover's green hides a slot's count, so a hovered slot is read once it is not.
        hover = [box for box in self.slots[name].values() if _tint(rgb, box) == "h"]
        tab.seen.update(counts.read(rgb, name, self.digits, [*covered, *hover], self.slots))
        if len(tab.seen) < len(self.slots[name]):
            return
        now = {n: (fixed_record(n), c) for n, c in tab.seen.items() if c}
        if now != tab.stored:
            self.store.replace_tab(*key, now)
            tab.stored = now

    def status(self) -> dict:
        tabs = []
        account_now, realm_now = self.account(), self.realm()
        for key, tab in sorted(self.tabs.items(), key=lambda kv: [str(x) for x in kv[0]]):
            account, realm, owner, container, name = key
            # Only the account's shared tabs and the active character's own, once the sheet names it.
            if (account, realm) != (account_now, realm_now) or owner not in ("", self.character):
                continue
            row = {"account": account, "realm": realm, "character": owner, "container": container,
                   "tab": name}
            if isinstance(tab, Worn):
                # Each slot's box on the game screen, and each weapon set's state and item there.
                row["slots"] = {}
                # The mercenary has no weapon sets.
                merc = container == "mercenary"
                for base, box in (self.merc if merc else self.equipped).items():
                    names = ([f"{base} {s}" for s in self.sets[base]]
                             if base in self.sets and not merc else [base])
                    row["slots"][base] = {"box": box, "sets": [
                        {"set": n[len(base) + 1:], "item": self._held(tab, base, n)}
                        for n in names]}
                tabs.append(row)
                continue
            row["stored"] = tab.stored is not None
            if isinstance(tab, Tab):
                grid = self.grids[container]
                unread = set(tab.unread(grid))
                done = set().union(*(v[1] for v in tab.items.values()))
                row["grid"] = ["".join("r" if (c, r) in done else
                                       "e" if tab.cells.get((c, r)) == "e" else
                                       "u" if (c, r) in unread else "r"
                                       for c in range(grid.columns)) for r in range(grid.rows)]
            else:
                row["unseen"] = [n for n in self.slots[name] if n not in tab.seen]
            tabs.append(row)
        return {"pid": self.pid, "armed": self.armed, "character": self.character,
                "account": self.account(), "realm": self.realm(), "message": self.message,
                "last": self.last, "shown": self.shown, "tabs": tabs,
                "updated": time.strftime("%Y-%m-%d %H:%M:%S")}

    def _held(self, worn: Worn, base: str, name: str) -> str | None:
        """What the status shows in a slot: its item, or for a hand whose other hand in the same
        weapon set holds a two-handed weapon, that weapon, whose greyed copy the game draws there."""
        if name in worn.items:
            return label(worn.items[name])
        if name in worn.empty:
            return "empty"
        if base in self.sets:
            other = next(b for b in self.sets if b != base) + name[len(base):]
            if other in worn.items and item.two_handed(worn.items[other]["code"]):
                return f"{label(worn.items[other])}, both hands"
        return None

    def write_status(self):
        tmp = self.status_path.with_suffix(".tmp")
        tmp.write_text(json.dumps(self.status(), indent=1), encoding="utf-8")
        replace(tmp, self.status_path)


REPLACE_S = 1.0     # how long a reader may hold the target open before the write fails


def replace(src: Path, target: Path):
    """Move src over target, waiting while a reader (the portal) holds target open.

    Windows refuses to replace a file another process has open; a read takes microseconds."""
    end = time.monotonic() + REPLACE_S
    while True:
        try:
            src.replace(target)
            return
        except PermissionError:
            if time.monotonic() >= end:
                raise
            time.sleep(0.01)


def _setting(path: Path) -> str | None:
    """One line the Capture page writes; None until it has."""
    try:
        return path.read_text(encoding="utf-8").strip() or None
    except FileNotFoundError:
        return None


def _small(rgb: np.ndarray, p: panels.Panels) -> np.ndarray:
    """Every STEP-th pixel of the open panels' areas."""
    boxes = ([panels.LEFT] if p.left else []) + ([panels.RIGHT] if p.right else [])
    return np.concatenate([rgb[y0:y1:STEP, x0:x1:STEP].reshape(-1, 3)
                           for x0, y0, x1, y1 in boxes]).astype(np.int16)


def _same(a, b) -> bool:
    """Whether two (panels, sample) views show the same panels and a still picture."""
    return (a is not None and a[0] == b[0]
            and np.abs(a[1] - b[1]).mean() < STILL)


def run(loop: Loop, title: str, key) -> None:
    """Grabs the game window every tick while armed; reads a frame once it is still and differs
    from the last frame read. Ctrl+C stops it.

    Frames come through DXGI desktop duplication (dxcam), which copies the composed screen on the
    graphics card: a GDI grab (mss) takes ~22 ms a frame and stalls the game's own drawing, a
    DXGI grab ~2.5 ms. It reads the primary monitor only, whose desktop origin is (0, 0)."""
    import dxcam
    from pynput import keyboard

    def on_press(pressed):
        if pressed == key:
            loop.armed = not loop.armed
            loop.write_status()
            print("armed" if loop.armed else "disarmed", flush=True)

    keyboard.Listener(on_press=on_press, daemon=True).start()
    loop.write_status()
    prev = done = None
    camera = dxcam.create(output_color="RGB", processor_backend="numpy")
    try:
        while True:
            time.sleep(TICK_S)
            if not loop.armed:
                prev = done = None
                continue
            try:
                rect = window.client_rect(title)
            except window.WindowError as e:
                loop.message = str(e); loop.write_status()
                continue
            box = (rect.left, rect.top, rect.left + rect.width, rect.top + rect.height)
            if min(box[:2]) < 0 or box[2] > camera.width or box[3] > camera.height:
                if loop.message != (msg := "Capture reads the primary monitor only; move the "
                                           "game there."):
                    loop.message = msg; loop.write_status()
                continue
            # The last frame again when the screen has not changed since the previous grab.
            rgb = camera.grab(region=box, new_frame_only=False)
            if rgb is None:
                continue
            if rgb.shape[1::-1] != panels.SIZE:
                prev = None
                if loop.message != (msg := f"the game is {rect.width}x{rect.height}; capture "
                                           "reads 2560x1440 only"):
                    loop.message = msg; loop.write_status()
                continue
            try:
                p = panels.detect(rgb, loop.anchors)
            except ValueError:
                p = panels.Panels()
            if p.menu:
                loop.menu(rgb)
                prev = done = None
                continue
            if loop.at_menu is not None:
                loop.enter()
            if p == panels.Panels():
                prev = None                             # nothing open: nothing to read
                continue
            # Stillness is judged over the open panels only: the game world beside them moves. A
            # weapon swap with like hands lights only the other set tab, too small a change to
            # count, so the lit set is part of what the frame shows.
            shows = (p, weapon_set(rgb, loop.sets, lambda box: False) if p.right == "inventory"
                     else None)
            small = (shows, _small(rgb, p))
            still = _same(prev, small)
            prev = small
            if not still or _same(done, small):
                continue
            done = small
            loop.frame(rgb)
            print(loop.message or loop.last, flush=True)
    finally:
        camera.release()


def main(argv=None) -> int:
    conf = settings.load()
    from pynput import keyboard
    key = getattr(keyboard.Key, conf.capture_key, None)
    if key is None:
        print(f"settings.toml: unknown capture key {conf.capture_key!r}", file=sys.stderr)
        return 2
    if not REFERENCES.is_dir():
        print(f"panel references missing: {REFERENCES}", file=sys.stderr)
        return 2
    window.make_dpi_aware()
    store = Store()
    loop = Loop(store, tooltip.load_references(REFERENCES))
    print(f"press {conf.capture_key} in the game to arm or disarm capture; Ctrl+C stops",
          flush=True)
    try:
        run(loop, conf.window_title, key)
    except KeyboardInterrupt:
        pass
    finally:
        loop.armed = False
        loop.pid = None
        loop.write_status()
        store.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
