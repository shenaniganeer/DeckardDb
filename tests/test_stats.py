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


def test_a_tab_line_counts_for_its_skill_page_whatever_its_wording():
    # "+1 to Masteries" is the Combat Masteries tab; "+2 to Fire Skills" the Fire Spells tab.
    barb = _tabs(equipped=[("amulet", _magic("amu", "+1 to Masteries (Barbarian Only)"))])
    assert stats.hard_skills(barb, {"Natural Resistance": ("Combat Masteries", 3)}, *KEY,
                             "Barbarian")[1] == {"Natural Resistance": 2}
    sorc = _tabs(equipped=[("amulet", _magic("amu", "+2 to Fire Skills (Sorceress Only)"))])
    assert stats.hard_skills(sorc, {"Fire Bolt": ("Fire Spells", 3)}, *KEY,
                             "Sorceress")[1] == {"Fire Bolt": 1}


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


RESISTS = ("Fire resistance", "Cold resistance", "Lightning resistance", "Poison resistance")


def _set(figs):
    return {k: v for k, v in figs.items() if v}


def test_a_passive_skill_counts_at_its_level_for_the_weapon_set():
    one = {"Natural Resistance": ("Combat Masteries", 1)}
    assert _set(stats.totals({}, one, *KEY, "Barbarian").sets["I"]) == dict.fromkeys(RESISTS, 12)
    # 17 hard points and +3 from the amulet, in both weapon sets.
    tabs = _tabs(equipped=[("amulet", _magic("amu", "+3 to Natural Resistance (Barbarian Only)"))])
    twenty = {"Natural Resistance": ("Combat Masteries", 20)}
    figs = stats.totals(tabs, twenty, *KEY, "Barbarian")
    assert (figs.fit, figs.hard) == ("I and II", {"Natural Resistance": 17})
    assert _set(figs.sets["II"]) == dict.fromkeys(RESISTS, 67)


def test_a_class_aura_counts_only_when_named():
    pal = {"Salvation": ("Defensive Auras", 1)}
    assert not any(stats.totals({}, pal, *KEY, "Paladin").sets["I"].values())
    named = stats.totals({}, pal, *KEY, "Paladin", aura="Salvation").sets["I"]
    assert _set(named) == {"Fire resistance": 60, "Cold resistance": 60, "Lightning resistance": 60}
    with pytest.raises(stats.StatsError, match="Might is not an aura the character has"):
        stats.totals({}, pal, *KEY, "Paladin", aura="Might")


def test_a_resist_aura_raises_maximum_resistance_by_its_hard_points():
    pal = {"Resist Fire": ("Defensive Auras", 6)}
    assert _set(stats.totals({}, pal, *KEY, "Paladin").sets["I"]) == {"Maximum fire resistance": 3}


NECRO_ONE = {"Bone Spear": ("Poison and Bone", 1)}


def test_an_item_aura_counts_when_it_acts_on_the_player():
    fanatic = _tabs(equipped=[("right hand I", _magic("wnd", "Level 1 Fanaticism Aura When Equipped"))])
    by_set = stats.totals(fanatic, NECRO_ONE, *KEY, "Necromancer").sets
    assert _set(by_set["I"]) == {"Skill attack speed": 14}
    assert not any(by_set["II"].values())
    conviction = _tabs(equipped=[("amulet", _magic("amu", "Level 9 Conviction Aura When Equipped"))])
    assert not any(stats.totals(conviction, NECRO_ONE, *KEY, "Necromancer").sets["I"].values())


def test_one_aura_from_two_sources_counts_once_at_the_higher_level():
    tabs = _tabs(equipped=[("amulet", _magic("amu", "Level 1 Salvation Aura When Equipped")),
                           ("right ring", _magic("rin", "Level 20 Salvation Aura When Equipped"))])
    pal = {"Salvation": ("Defensive Auras", 1)}
    figs = stats.totals(tabs, pal, *KEY, "Paladin", aura="Salvation").sets["I"]
    # dm34 at level 20: 50 + 70 * ((110 * 20) // 26) // 100 = 108.
    assert figs["Fire resistance"] == 108


def test_a_calc_outside_the_grammar_is_refused_naming_the_skill():
    row = {"skill": "Odd", "Param1": 2}
    assert stats._calc('"-min(ln11, 1)"', row, 3, {}) == -1
    assert stats._calc("7 / -2", row, 1, {}) == -3
    with pytest.raises(stats.StatsError, match="Odd: calc 'toht'"):
        stats._calc("toht", row, 1, {})
    with pytest.raises(stats.StatsError, match="Odd: calc"):
        stats._calc("__import__('os')", row, 1, {})


def test_figures_need_a_stored_skill_tree():
    with pytest.raises(stats.StatsError, match="skill tree is not stored"):
        stats.totals({}, {}, *KEY, "Barbarian")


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
