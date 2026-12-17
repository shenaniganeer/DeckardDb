import json

import numpy as np
import pytest
from PIL import Image

from deckard import skills


def test_every_sample_tab_reads_its_checked_levels(samples):
    """samples/expected/skills.json: each skill tree sample's levels by "row,column"; every other
    box is empty."""
    expected = json.loads((samples / "expected" / "skills.json").read_text(encoding="utf-8"))
    digits = skills.load()
    for name, levels in expected.items():
        rgb = np.asarray(Image.open(samples / "panels" / f"{name}.png").convert("RGB"))
        got = {f"{r},{c}": n for (r, c), n in skills.read(rgb, digits).items() if n}
        assert got == levels, name


def _rec(name, base, *rolls):
    return {"name": name, "base": base, "code": "", "rarity": "unique", "ethereal": False,
            "sockets": 0, "rolls": [{"line": line, "key": key, "value": v} for line, key, v in rolls],
            "review": []}


def test_hard_points_subtract_worn_gear_in_the_active_set_and_inventory_charms():
    who = ("Acct", "Online SC", "CATHAN")
    stored = {
        (*who, "equipped", ""): {
            "helm": (_rec("Hat", "Cap", ("+2 to Paladin Skill Levels", "ModStr3b", 2)), 1),
            "right hand I": (_rec("Mace", "Mace", ("+1 to All Skills", "ModStr3k", 1)), 1),
            "right hand II": (_rec("Wand", "Wand", ("+6 to Combat Skills (Paladin Only)",
                                                    "StrSklTabItem6", 6)), 1),
            "amulet": (_rec("Amu", "Amulet", ("+3 to Holy Shield (Paladin Only)",
                                              "ItemModifierClassSkill", 3)), 1)},
        (*who, "inventory", ""): {
            "0,0": (_rec("Torch", "Large Charm", ("+3 to Paladin Skill Levels", "ModStr3b", 3)), 1),
            "1,0": (_rec("Skiller", "Grand Charm", ("+1 to Combat Skills (Barbarian Only)",
                                                    "StrSklTabItem11", 1)), 1),
            "2,0": (_rec("Bonesnap", "Maul", ("+1 to All Skills", "ModStr3k", 1)), 1)},
        (*who, "stash", "personal"): {
            "0,0": (_rec("Shako", "Shako", ("+2 to All Skills", "ModStr3k", 2)), 1)}}
    levels = {"Holy Shield": 10, "Zeal": 16, "Vigor": 26}
    # Set I: helm 2, mace 1, torch 3; the amulet adds 3 to Holy Shield. Not the stash's Shako,
    # the Barbarian skiller or the maul carried in the inventory.
    got = skills.hard_points("Paladin", levels, skills.bonus_items(stored, who, "I"))
    assert got == {"Holy Shield": 1, "Zeal": 10, "Vigor": 20}
    # Set II: the wand's +6 Combat Skills instead of the mace leaves Holy Shield below 1, so
    # these levels were read under set I.
    with pytest.raises(ValueError, match="Holy Shield"):
        skills.hard_points("Paladin", levels, skills.bonus_items(stored, who, "II"))
    with pytest.raises(ValueError, match="no weapon set"):
        skills.bonus_items(stored, who, None)
    with pytest.raises(ValueError, match="inventory"):
        skills.bonus_items({}, who, "I")
    with pytest.raises(ValueError, match="unidentified Cap"):
        skills.hard_points("Paladin", levels, [_rec(None, "Cap")])


def test_every_skill_tab_line_names_one_tab_of_its_class():
    keys = sorted((k for k in skills.tables.strings() if k.startswith("StrSklTabItem")),
                  key=lambda k: int(k.removeprefix("StrSklTabItem")))
    assert len(keys) == 24
    # Each class's tab lines, by the game's class order in these keys, name its three tabs.
    order = ["Amazon", "Paladin", "Necromancer", "Barbarian", "Sorceress", "Druid", "Assassin",
             "Warlock"]
    for i, cls in enumerate(order):
        assert {skills._tab_of(k, cls) for k in keys[3 * i:3 * i + 3]} == set(skills.tabs(cls))


def test_the_leftmost_tab_is_the_classes_first_screen_tab():
    assert skills.shown("Sorceress", 0)[(1, 3)] == "Frozen Armor"
    assert skills.shown("Paladin", 2)[(6, 2)] == "Fist of the Heavens"
    # The Warlock's leftmost tab, labelled Chaos on screen, holds Sigil: Lethargy.
    assert skills.shown("Warlock", 0)[(2, 2)] == "Sigil: Lethargy"


@pytest.mark.parametrize("cls", sorted(skills.codes()))
def test_every_class_places_thirty_skills_in_distinct_cells(cls):
    tree = skills.tree(cls)
    assert len(tree) == 30
    assert len({(s.tab, s.row, s.column) for s in tree}) == 30
    assert {s.tab for s in tree} == set(skills.tabs(cls))
    assert all(1 <= s.row <= skills.ROWS and 1 <= s.column <= skills.COLUMNS for s in tree)


def test_a_skill_sits_on_its_tab_by_the_game_names():
    by_name = {s.name: s for s in skills.tree("Sorceress")}
    assert by_name["Frozen Armor"] == skills.Skill("Frozen Armor", "Cold Spells", 1, 3)
    assert by_name["Fire Bolt"].tab == "Fire Spells"
    assert {s.name for s in skills.tree("Warlock")} >= {"Hex: Bane", "Sigil: Death"}


def test_an_unknown_class_is_refused():
    with pytest.raises(KeyError, match="Bard"):
        skills.tree("Bard")
