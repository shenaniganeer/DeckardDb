import json

import pytest

from deckard import item, lines, skills, stats, tables

KEY = ("Acct", "Online SC", "Kiss")


def _tabs(equipped=(), inventory=(), stash=()):
    """A `Store.tabs()` for one character: (cell, record) pairs per container."""
    out = {}
    for container, tab, pairs in (("equipped", "", equipped), ("inventory", "", inventory),
                                  ("stash", "personal", stash)):
        if pairs:
            out[KEY + (container, tab)] = {cell: (rec, 1) for cell, rec in pairs}
    return out


def _piece(name, **more):
    return {"name": name, "base": "", "code": "", "rarity": "set", "ethereal": False,
            "sockets": 0, "rolls": [], "review": [], "stats": []} | more


@pytest.fixture(scope="module")
def records(samples):
    tr = json.loads((samples / "expected" / "transcripts.json").read_text(encoding="utf-8"))
    return {shot: item.build(tips[0]["lines"]) for shot, tips in tr.items() if tips}


def test_items_add_the_worn_pieces_and_inventory_charms(records):
    tabs = _tabs(equipped=[("right ring", records["shot-17"]),      # Shadow Circle
                           ("right hand I", records["shot-24"])],   # Oath
                 inventory=[("0,0", records["shot-13"]),             # Gheed's Fortune
                            ("1,0", records["shot-07"])],            # Dwarf Star, not a charm
                 stash=[("0,0", records["shot-01"])])
    one = stats.items(tabs, *KEY, "I")
    assert {k: v for k, v in one.items() if v} == {
        "Life leech": 6, "Mana leech": 6, "Cold resistance": 26, "Lightning resistance": 27,
        "Gold find": 142, "Magic find": 33, "Increased attack speed": 50, "Magic absorb": 11}
    two = stats.items(tabs, *KEY, "II")
    assert two["Increased attack speed"] == 0 and two["Magic absorb"] == 0
    assert two["Magic find"] == 33


def test_set_pieces_earn_their_partial_and_full_set_bonuses():
    slots = {"helm": "Trang-Oul's Guise", "body armor": "Trang-Oul's Scales",
             "belt": "Trang-Oul's Girth", "gloves": "Trang-Oul's Claws",
             "left hand I": "Trang-Oul's Wing"}
    full = stats.items(_tabs(equipped=[(c, _piece(n)) for c, n in slots.items()]), *KEY, "I")
    assert {k: v for k, v in full.items() if v} == {
        "Cold resistance": 90, "Lightning resistance": 100, "Fire resistance": 50,
        "Poison resistance": 50, "Damage reduced %": 25, "Life leech": 20}
    # The Wing is in the other weapon set: four pieces, no full set and no five-piece bonus.
    four = stats.items(_tabs(equipped=[(c, _piece(n)) for c, n in slots.items()]), *KEY, "II")
    assert {k: v for k, v in four.items() if v} == {"Cold resistance": 40,
                                                     "Lightning resistance": 50}
    two = [("belt", _piece("Trang-Oul's Girth")), ("body armor", _piece("Trang-Oul's Scales"))]
    assert not any(stats.items(_tabs(equipped=two), *KEY, "I").values())


def _magic(code, *texts):
    """A magic item's record whose stats are these lines, keyed as the record builder keys them."""
    return {"name": "", "base": code, "code": code, "rarity": "magic", "ethereal": False,
            "sockets": 0, "rolls": [], "review": [],
            "stats": [item._stat(t, lines.match(t)[0]) for t in texts]}


NECRO = {"Bone Spear": ("Poison and Bone", 12), "Raise Skeleton": ("Summoning", 4),
         "Amplify Damage": ("Curses", 3)}


def test_hard_skills_take_off_every_kind_of_plus_skills():
    tabs = _tabs(equipped=[("amulet", _magic("amu", "+2 to Necromancer Skill Levels")),
                           ("right hand I", _magic("wnd", "+3 to Poison and Bone Skills "
                                                   "(Necromancer Only)")),
                           ("right hand II", _magic("wnd", "+1 to All Skills"))],
                 inventory=[("0,0", _magic("cm3", "+1 to Summoning Skills (Necromancer Only)")),
                            ("1,0", _magic("cm1", "+2 to Bone Spear (Necromancer Only)"))])
    # Set I: Bone Spear 2+3+2, Raise Skeleton 2+1, Amplify Damage 2. Set II would leave Amplify
    # Damage no hard point (2+1 of 3).
    assert stats.hard_skills(tabs, NECRO, *KEY, "Necromancer") == (
        "I", {"Bone Spear": 5, "Raise Skeleton": 1, "Amplify Damage": 1})


def test_hard_skills_fail_when_the_weapon_set_cannot_be_told():
    both = _tabs(equipped=[("right hand I", _magic("wnd", "+1 to All Skills")),
                           ("right hand II", _magic("wnd", "+2 to Curses (Necromancer Only)"))])
    with pytest.raises(stats.StatsError, match="both weapon sets fit"):
        stats.hard_skills(both, NECRO, *KEY, "Necromancer")
    neither = _tabs(equipped=[("amulet", _magic("amu", "+3 to Necromancer Skill Levels"))])
    with pytest.raises(stats.StatsError, match="neither weapon set"):
        stats.hard_skills(neither, NECRO, *KEY, "Necromancer")
    # A swap with no +skills gives the same points either way.
    same = _tabs(equipped=[("amulet", _magic("amu", "+1 to Necromancer Skill Levels"))])
    assert stats.hard_skills(same, NECRO, *KEY, "Necromancer")[0] == "I and II"


def test_an_item_that_cannot_be_counted_is_named(records):
    old = dict(records["shot-17"])
    del old["stats"]
    unid = _piece("", base="Ring", rarity="unique", unidentified=True)
    odd = dict(records["shot-07"], stats=[{"line": "+3 to Nothing", "key": None, "value": [3]}])
    tabs = _tabs(equipped=[("right ring", old), ("left ring", unid), ("amulet", odd)])
    with pytest.raises(stats.StatsError) as e:
        stats.items(tabs, *KEY, "I")
    msg = str(e.value)
    assert "Shadow Circle (right ring): read before stat lines were kept" in msg
    assert "Ring (left ring): unidentified" in msg
    assert "Dwarf Star (amulet): no game string writes '+3 to Nothing'" in msg


def test_the_class_table_is_vendored_at_the_pinned_commit():
    source = json.loads((tables.DATA / "source.json").read_text(encoding="utf-8"))
    assert source["commit"] == "51e7826e67515f4a84583ebaa882339aeeb99758"
    rows = tables.table("charstats")
    assert set(skills.codes()) <= rows.keys()
    for cls in skills.codes():
        row = rows[cls]
        assert all(isinstance(row[k], int) for k in (
            "str", "dex", "int", "vit", "stamina", "hpadd", "ToHitFactor", "LifePerLevel",
            "ManaPerLevel", "StaminaPerLevel", "LifePerVitality", "StaminaPerVitality",
            "ManaPerMagic", "StatPerLevel")), cls
    assert rows["Necromancer"]["vit"] == 15 and rows["Necromancer"]["hpadd"] == 30
