import sys
import threading

import numpy as np
import pytest
from PIL import Image

from deckard import capture, item, tooltip
from deckard.store import Place, Store

# Where the loop files each sample's hovered item, checked against the screenshots. Shot 38 (the
# character sheet) is read first, so every item belongs to its character.
PLACED = {
    "shot-01": "Arreat's Face, helm",
    "shot-02": "Skullder's Ire, body armor",
    "shot-03": "Gore Rider, boots",
    "shot-06": "Bonehew, stash shared 3 2,6",
    "shot-07": "Dwarf Star, stash shared 1 8,2",
    "shot-08": "Nagelring, stash shared 1 8,0",
    "shot-09": "Raven Frost, stash shared 1 7,0",
    "shot-10": "The Eye of Etlich, stash shared 1 9,6",
    "shot-11": "Highlord's Wrath, amulet",
    "shot-12": "Renewed Bone Break, inventory 9,0",
    "shot-13": "Gheed's Fortune, inventory 8,0",
    "shot-14": "Aldur's Advance, stash shared 1 0,7",
    "shot-15": "Trang-Oul's Girth, belt",
    "shot-16": "Laying of Hands, gloves",
    "shot-17": "Shadow Circle, right ring",
    "shot-18": "Eagle Blazer, stash shared 3 8,4",
    "shot-19": "Rune Nails, stash shared 3 6,4",
    "shot-20": "Small Charm of Vita, inventory 5,0",
    "shot-21": "Sharp Grand Charm, inventory 7,0",
    "shot-22": "Great Wyrm's Ring of Sorcery, stash shared 1 8,5",
    "shot-23": "Grief, right hand I",
    "shot-24": "Oath, left hand I",
    "shot-25": "Insight, stash shared 1 0,6",       # the skull helms at 4,0 and 6,0 have green art
    "shot-32": "Superior Dusk Shroud, stash shared 1 2,6",
    "shot-33": "Dusk Shroud, stash personal 2,3",
    "shot-34": "Doom Torc, stash personal 9,6",     # the tower shield at 2,6 has green art
    "shot-35": "Dimensional Blade, inventory 3,0",
    "shot-36": "Rhyme, stash personal 8,0",
    "shot-43": "Small Charm of Vita, inventory 5,0",
    "shot-44": "Sharp Grand Charm, inventory 7,0",
    "shot-45": "Immortal King's Detail, stash personal 6,7",
    "shot-46": "Jewel of Fervor, stash shared 1 7,7",
    "shot-47": "Horadric Cube, inventory 0,2",      # tooltip's right side mirrored
    # Shot 48 is on shared page 5, but its tooltip covers the page label, so it goes under the
    # last page read, shot 46's page 1.
    "shot-48": "Djinn Slayer, stash shared 1 2,3",
    "shot-49": "Herald of Zakarum, left hand I",
    # Pushed against the screen's right edge, its left side over equipped items' art.
    "shot-50": "Harpoonist's Grand Charm of Shock, inventory 7,0",
    # Tooltips over red cells of items the character cannot use, below and above the item.
    "shot-52": "Superior Mage Plate, stash personal 4,0",
    "shot-53": "Superior Dusk Shroud, stash personal 4,3",
    "shot-55": "Doom Fist, stash personal 8,3",
    # A J whose tail falls below the line window; a tooltip with its left side mirrored, whose
    # top lies on a slot border.
    "shot-56": "Aldur's Rhythm, stash personal 7,0",
    "shot-57": "Cerebus' Bite, stash personal 2,3",
}
# Before any shared page label has shown, a shared stash item has no page to go under.
NO_PAGE = {"shot-04", "shot-05"}
# Samples of other characters, with no sheet open to name them: shot-33 wears nothing; SOCKETS
# (shots 52-54) is a level-1 character with a stash of socketed bases.
OTHER = {"shot-33": "TEST", "shot-52": "SOCKETS", "shot-53": "SOCKETS", "shot-54": "SOCKETS",
         "shot-55": "KELTHANA", "shot-56": "UMPLE_NU", "shot-57": "UMPLE_NU"}


def test_the_loop_places_every_hovered_sample_item(samples, tmp_path):
    (tmp_path / "realm.txt").write_text("Online SC", encoding="utf-8")
    (tmp_path / "account.txt").write_text("Acct", encoding="utf-8")
    store = Store(tmp_path / "deckard.db", tmp_path / "state.md")
    loop = capture.Loop(store, tooltip.load_references(samples / "references"),
                        tmp_path / "realm.txt", tmp_path / "status.json", tmp_path / "account.txt")
    placed, unpaged = {}, set()
    for name in ["shot-38"] + sorted(p.stem for p in (samples / "screens").glob("shot-*.png")):
        loop.last = ""
        played, loop.character = loop.character, OTHER.get(name, loop.character)
        loop.frame(np.asarray(Image.open(samples / "screens" / f"{name}.png").convert("RGB")))
        loop.character = played if name in OTHER else loop.character
        if loop.last:
            placed[name] = loop.last
        if loop.message.startswith("Turn a shared stash page"):
            unpaged.add(name)
        else:
            assert not loop.message, f"{name}: {loop.message}"
    store.close()
    assert loop.character == "HROTHGAR"
    assert placed == PLACED
    assert unpaged == NO_PAGE
    state = (tmp_path / "state.md").read_text(encoding="utf-8")
    # Equipped items are filed as read; the gems tab is stored once every slot has been seen.
    assert "Acct|Online SC|HROTHGAR|equipped||helm|Arreat's Face|Slayer Guard|unique|1os|" in state
    assert "Acct|Online SC||stash|gems|Flawless Emerald|Flawless Emerald|Flawless Emerald|normal|||82" \
        in state
    assert "|stash|gems|Chipped Emerald|" not in state           # none held: no count printed
    worn, = (t for t in loop.status()["tabs"] if t["container"] == "equipped")
    assert worn["slots"]["right hand"]["sets"] == [{"set": "I", "item": "Grief"},
                                                   {"set": "II", "item": None}]
    assert worn["slots"]["helm"]["sets"] == [{"set": "", "item": "Arreat's Face"}]


def test_a_tab_is_seen_before_any_item_is_hovered(samples, tmp_path):
    """With nothing hovered and no tooltip on screen, a new tab's every cell is observed."""
    (tmp_path / "realm.txt").write_text("Online SC", encoding="utf-8")
    (tmp_path / "account.txt").write_text("Acct", encoding="utf-8")
    store = Store(tmp_path / "deckard.db", tmp_path / "state.md")
    loop = capture.Loop(store, tooltip.load_references(samples / "references"),
                        tmp_path / "realm.txt", tmp_path / "status.json", tmp_path / "account.txt")
    shared = np.asarray(Image.open(samples / "panels" / "shared-4.png").convert("RGB"))
    loop.frame(np.asarray(Image.open(samples / "screens" / "shot-38.png").convert("RGB")))
    loop.frame(shared)
    grid = capture.load_layout()[0]["stash"]
    tab = loop.tabs[("Acct", "Online SC", "", "stash", "shared 4")]
    assert len(tab.cells) == grid.columns * grid.rows
    assert loop.status()["shown"] == {"tab": "shared", "page": 4}
    # An item read where the frame shows empty cells was taken out: seen with nothing hovered.
    empty = next(k for k, v in sorted(tab.cells.items()) if v == "e")
    tab.cells[empty] = "o"
    tab.read({empty}, {"name": "Raven Frost", "base": "Ring", "code": "rin", "rarity": "unique",
                       "ethereal": False, "sockets": 0, "rolls": [], "review": []})
    loop.frame(shared)
    assert not tab.items and tab.cells[empty] == "e"
    # Back at character selection, only the shared tabs show; the character highlighted there is
    # played once the game leaves the screen.
    loop.frame(np.asarray(Image.open(samples / "panels" / "menu.png").convert("RGB")))
    status = loop.status()
    assert status["character"] is None and status["shown"] is None
    assert all(t["character"] == "" for t in status["tabs"])
    loop.frame(shared)
    store.close()
    assert loop.character == "KELTHANA"


def test_an_empty_equipment_slot_is_seen_empty(samples, tmp_path):
    """shot-33's inventory shows every slot but the right hand empty: a slot's stored item drops
    out."""
    (tmp_path / "realm.txt").write_text("Online SC", encoding="utf-8")
    (tmp_path / "account.txt").write_text("Acct", encoding="utf-8")
    store = Store(tmp_path / "deckard.db", tmp_path / "state.md")
    loop = capture.Loop(store, tooltip.load_references(samples / "references"),
                        tmp_path / "realm.txt", tmp_path / "status.json", tmp_path / "account.txt")
    loop.character = "TEST"
    key = ("Acct", "Online SC", "TEST", "equipped", "")
    cap = {"name": "Biggin's Bonnet", "base": "Cap", "code": "cap", "rarity": "unique",
           "ethereal": False, "sockets": 0, "rolls": [], "review": []}
    store.put(Place(*key, "helm"), cap)
    loop.tabs[key] = capture.Worn({"helm": cap})
    loop.frame(np.asarray(Image.open(samples / "screens" / "shot-33.png").convert("RGB")))
    worn = loop.tabs[(*key[:2], loop.character, "equipped", "")]
    assert worn.empty == {*capture.load_layout()[1]} - {"right hand", "left hand"} | {"left hand I"}
    assert not worn.items
    assert key not in store.tabs()
    # A weapon swap changes no grid cell; with nothing hovered, a shown hand that reads empty but
    # is not known empty still has the frame searched and observed.
    rgb = np.asarray(Image.open(samples / "screens" / "shot-33.png").convert("RGB"))
    assert not loop._unseen_bare(rgb, key)
    worn.empty.discard("left hand I")
    assert loop._unseen_bare(rgb, key)
    store.close()


def test_a_swapped_in_weapon_set_is_seen_empty(samples, tmp_path):
    """SOCKETS holds nothing in either weapon set. Shots 52 and 53 show set II; shot 54, after the
    swap, shows set I with nothing hovered and no stash cell changed."""
    (tmp_path / "realm.txt").write_text("Online SC", encoding="utf-8")
    (tmp_path / "account.txt").write_text("Acct", encoding="utf-8")
    store = Store(tmp_path / "deckard.db", tmp_path / "state.md")
    loop = capture.Loop(store, tooltip.load_references(samples / "references"),
                        tmp_path / "realm.txt", tmp_path / "status.json", tmp_path / "account.txt")
    loop.character = "SOCKETS"
    hands = {"right hand I", "left hand I", "right hand II", "left hand II"}
    worn = None
    for shot in ("shot-52", "shot-53", "shot-54"):
        loop.frame(np.asarray(Image.open(samples / "screens" / f"{shot}.png").convert("RGB")))
        worn = loop.tabs[("Acct", "Online SC", "SOCKETS", "equipped", "")]
        if shot != "shot-54":
            assert hands & worn.empty == {"right hand II", "left hand II"}
    store.close()
    assert hands <= worn.empty


def test_a_fully_read_tab_replaces_its_stored_items(tmp_path):
    store = Store(tmp_path / "deckard.db", tmp_path / "state.md")
    loop = capture.Loop(store, {}, tmp_path / "realm.txt", tmp_path / "status.json")
    grid = capture.Grid((0, 0), 10, 8, 3, 1)
    key = ("Acct", "Online SC", "", "stash", "shared 2")
    tab = loop.tabs[key] = capture.Tab()
    ring = {"name": "Raven Frost", "base": "Ring", "code": "rin", "rarity": "unique",
            "ethereal": False, "sockets": 0, "rolls": [], "review": []}
    tab.observe({(0, 0): "o", (1, 0): "o"})
    tab.read({(0, 0)}, ring)
    loop._flush(key, grid)
    assert not (tmp_path / "state.md").exists()                   # (1, 0) and (2, 0) unread
    tab.observe({(2, 0): "e"})
    tab.read({(1, 0)}, {**ring, "name": "Dwarf Star"})
    loop._flush(key, grid)
    state = (tmp_path / "state.md").read_text(encoding="utf-8")
    assert "|0,0|Raven Frost|" in state and "|1,0|Dwarf Star|" in state
    tab.observe({(0, 0): "e"})                                    # Raven Frost taken out
    loop._flush(key, grid)
    state = (tmp_path / "state.md").read_text(encoding="utf-8")
    assert "Raven Frost" not in state and "|1,0|Dwarf Star|" in state
    # A loop started later begins with the stored tabs read, and shows the account's shared tabs
    # and, once the sheet names the character, that character's own.
    for where in [("Online SC", "HROTHGAR", "personal"), ("Online SC", "OTHER", "personal"),
                  ("Offline", "", "shared 1")]:
        store.replace_tab("Acct", where[0], where[1], "stash", where[2], {"0,0": (ring, 1)})
    (tmp_path / "realm.txt").write_text("Online SC", encoding="utf-8")
    (tmp_path / "account.txt").write_text("Acct", encoding="utf-8")
    again = capture.Loop(store, {}, tmp_path / "realm.txt", tmp_path / "status.json",
                         tmp_path / "account.txt")
    row, = again.status()["tabs"]
    assert row["stored"] and row["tab"] == "shared 2"
    assert row["grid"][0] == "er" + "e" * 8 and "u" not in "".join(row["grid"])
    again.character = "HROTHGAR"
    assert [(t["character"], t["tab"]) for t in again.status()["tabs"]] == \
        [("", "shared 2"), ("HROTHGAR", "personal")]
    store.close()


def test_a_read_item_is_dropped_only_when_every_cell_reads_empty(tmp_path):
    (tmp_path / "realm.txt").write_text("Online SC", encoding="utf-8")
    (tmp_path / "account.txt").write_text("Acct", encoding="utf-8")
    loop = capture.Loop(Store(tmp_path / "deckard.db", tmp_path / "state.md"), {},
                        tmp_path / "realm.txt", tmp_path / "status.json", tmp_path / "account.txt")
    key = ("Acct", "Online SC", "", "stash", "shared 1")
    tab = loop.tabs[key] = capture.Tab()
    heart = {"name": "Griswold's Heart", "base": "Ornate Plate", "code": "xar",
             "rarity": "set", "ethereal": False, "sockets": 0, "rolls": [], "review": []}
    covers = {(c, r) for c in (0, 1) for r in (3, 4, 5)}
    tab.observe({k: "o" for k in covers})
    tab.read(covers, heart)
    tab.observe({(1, 4): "e"})                                    # dark art in one cell
    assert set(tab.items) == {"0,3"}
    assert all(g[0:2] == "rr" for g in loop.status()["tabs"][0]["grid"][3:6])
    tab.observe({k: "e" for k in covers})                         # moved
    assert not tab.items


def test_a_two_handed_weapon_fills_the_other_hand_of_its_set(tmp_path):
    (tmp_path / "realm.txt").write_text("Online SC", encoding="utf-8")
    (tmp_path / "account.txt").write_text("Acct", encoding="utf-8")
    loop = capture.Loop(Store(tmp_path / "deckard.db", tmp_path / "state.md"), {},
                        tmp_path / "realm.txt", tmp_path / "status.json", tmp_path / "account.txt")
    loop.character = "CATHAN"
    weapon = {"name": "", "base": "Shillelagh", "code": "6lw", "rarity": "normal",
              "ethereal": False, "sockets": 0, "rolls": [], "review": []}
    loop.tabs[("Acct", "Online SC", "CATHAN", "equipped", "")] = capture.Worn(
        {"right hand II": weapon})
    worn, = loop.status()["tabs"]
    left = {x["set"]: x["item"] for x in worn["slots"]["left hand"]["sets"]}
    assert left["I"] is None and left["II"].endswith(", both hands")


def test_a_part_read_tab_survives_a_restart(tmp_path):
    def start():
        return capture.Loop(store, {}, tmp_path / "realm.txt", tmp_path / "status.json")

    store = Store(tmp_path / "deckard.db", tmp_path / "state.md")
    key = ("Acct", "Online SC", "", "stash", "shared 2")
    ring = {"name": "Raven Frost", "base": "Ring", "code": "rin", "rarity": "unique",
            "ethereal": False, "sockets": 0, "rolls": [], "review": []}
    store.replace_tab(*key, {"5,5": ({**ring, "name": "Nagelring"}, 1)})   # an earlier full read
    loop = start()
    grid = loop.grids["stash"]
    tab = loop.tabs[key]
    tab.observe({(0, 0): "o", (1, 0): "o", (5, 5): "e"})                  # Nagelring taken out
    store.put(capture.Place(*key, tab.read({(0, 0)}, ring)), ring)
    loop._flush(key, grid)
    again = start()
    tab = again.tabs[key]
    assert set(tab.items) == {"0,0"} and tab.cells[(1, 0)] == "o"
    assert tab.unread(grid) == [(1, 0)] + [(c, r) for r in range(grid.rows)
                                           for c in range(grid.columns)
                                           if (c, r) not in tab.cells]
    tab.observe({(c, r): "e" for r in range(grid.rows) for c in range(grid.columns)
                 if (c, r) not in tab.cells})
    tab.read({(1, 0)}, {**ring, "name": "Dwarf Star"})
    again._flush(key, grid)
    assert set(store.tabs()[key]) == {"0,0", "1,0"} and not store.progress()
    store.close()


def test_the_active_weapon_set_is_the_lit_tab(samples):
    _, _, sets = capture.load_layout()
    clear = lambda box: False
    shot = lambda n: np.asarray(Image.open(samples / "screens" / f"{n}.png").convert("RGB"))
    assert capture.weapon_set(shot("shot-01"), sets, clear) == "I"
    assert capture.weapon_set(shot("shot-35"), sets, clear) == "II"
    # Shot 17's ring tooltip dims the right hand's tabs; the left hand's still show set I.
    right = sets["right hand"]["I"]
    assert capture.weapon_set(shot("shot-17"), sets, lambda box: box == right) == "I"
    # Under a tooltip a hand counts only when its lit tab stands out: the ring tooltip dims the
    # right hand's lit tab to near its unlit one.
    assert capture.weapon_set(shot("shot-17"), {"right hand": sets["right hand"]},
                              lambda box: True) is None
    assert capture.weapon_set(shot("shot-35"), sets, lambda box: True) == "II"


def test_an_items_cells_come_from_its_base_size():
    # A 1x3 charm whose middle cell's green is hidden by art, beside a cell of green art.
    green = np.zeros((4, 5))
    green[2, 1], green[2, 2], green[2, 3] = 0.9, 0.05, 0.8
    green[3, 0] = 0.3
    assert capture.footprint((1, 3), green) == {(2, 1), (2, 2), (2, 3)}
    assert capture.footprint((1, 1), green) == {(2, 1)}
    assert item.size(item._base_code("Grand Charm")) == (1, 3)
    assert item.size(item._base_code("Edge Bow")) == (2, 3)


@pytest.mark.skipif(sys.platform != "win32", reason="only Windows refuses to replace an open file")
def test_the_status_write_waits_for_a_reader_to_close_the_file(tmp_path, monkeypatch):
    target, src = tmp_path / "status.json", tmp_path / "status.tmp"
    target.write_text("old")
    src.write_text("new")
    reader = open(target)
    threading.Timer(0.1, reader.close).start()
    capture.replace(src, target)
    assert target.read_text() == "new"

    # A reader that never lets go still fails the write.
    src.write_text("newer")
    monkeypatch.setattr(capture, "REPLACE_S", 0.05)
    with open(target), pytest.raises(PermissionError):
        capture.replace(src, target)


def test_the_skill_tree_is_read_by_tab(samples, tmp_path):
    """CATHAN, a Paladin, with the character sheet open beside each of the three tabs; then the
    Combat Skills tab after a weapon swap lowers its levels. A Sorceress's tab shown while CATHAN
    is the character holds levels in boxes with no Paladin skill."""
    (tmp_path / "realm.txt").write_text("Online SC", encoding="utf-8")
    (tmp_path / "account.txt").write_text("Acct", encoding="utf-8")
    store = Store(tmp_path / "deckard.db", tmp_path / "state.md")
    loop = capture.Loop(store, tooltip.load_references(samples / "references"),
                        tmp_path / "realm.txt", tmp_path / "status.json", tmp_path / "account.txt")
    shot = lambda n: np.asarray(Image.open(samples / "panels" / f"{n}.png").convert("RGB"))
    for name in ("skills-combat-skills", "skills-offensive-auras", "skills-defensive-auras"):
        loop.frame(shot(name))
        assert not loop.message, name
    got = store.skills()[("Acct", "Online SC", "CATHAN")]
    assert len(got) == 20
    assert got["Fist of the Heavens"] == ("Combat Skills", 29)
    assert got["Concentration"] == ("Offensive Auras", 13)
    assert got["Vigor"] == ("Defensive Auras", 26)
    loop.frame(shot("skills-combat-skills-swapped"))
    assert store.skills()[("Acct", "Online SC", "CATHAN")]["Fist of the Heavens"] == \
        ("Combat Skills", 35)
    loop.frame(shot("skills-cold-spells"))
    assert "hold a level but no Paladin skill" in loop.message
    store.close()


def test_the_mercenary_screen_is_read(samples, tmp_path):
    """FAZEL wears Andariel's Visage (hovered in mercenary-hover, its tooltip over the name);
    mercenary-empty shows every slot empty, and KASIM a bare helm and body armor."""
    (tmp_path / "realm.txt").write_text("Online SC", encoding="utf-8")
    (tmp_path / "account.txt").write_text("Acct", encoding="utf-8")
    store = Store(tmp_path / "deckard.db", tmp_path / "state.md")
    loop = capture.Loop(store, tooltip.load_references(samples / "references"),
                        tmp_path / "realm.txt", tmp_path / "status.json", tmp_path / "account.txt")
    shot = lambda n: np.asarray(Image.open(samples / "panels" / f"{n}.png").convert("RGB"))
    loop.frame(shot("mercenary"))
    assert loop.message == "Open the character sheet so capture knows the character."
    loop.character = "HROTHGAR"
    store.put_sheet("Acct", "Online SC", "HROTHGAR", "Necromancer", 88)   # its Curses tab shows
    key = ("Acct", "Online SC", "HROTHGAR", "mercenary", "")
    loop.frame(shot("mercenary"))
    assert not loop.message
    assert store.mercenaries() == {key[:3]: ("FAZEL", "Desert Mercenary", 88)}
    loop.frame(shot("mercenary-hover"))
    assert (loop.message, loop.last) == ("", "Andariel's Visage, mercenary helm")
    assert store.tabs()[key]["helm"][0]["name"] == "Andariel's Visage"
    merc, = (t for t in loop.status()["tabs"] if t["container"] == "mercenary")
    assert merc["slots"]["helm"]["sets"] == [{"set": "", "item": "Andariel's Visage"}]
    loop.frame(shot("mercenary-empty"))
    assert loop.tabs[key].empty == set(capture.load_mercenary())
    assert key not in store.tabs()
    loop.character = "KEL"
    loop.frame(shot("mercenary-kasim"))
    assert store.mercenaries()[("Acct", "Online SC", "KEL")] == ("KASIM", "Desert Mercenary", 83)
    assert loop.tabs[("Acct", "Online SC", "KEL", "mercenary", "")].empty == {"helm", "body armor"}
    store.close()
