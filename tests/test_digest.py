import pytest

from deckard import digest

A, R = "Acct", "Online SC"


def _rec(name, base, rarity, rolls=(), review=(), sockets=0, ethereal=False):
    return {"name": name, "base": base, "code": "x", "rarity": rarity, "ethereal": ethereal,
            "sockets": sockets, "rolls": list(rolls), "review": list(review)}


def _roll(line, key, value, rng=None):
    r = {"line": line, "key": key, "value": value}
    if rng:
        r["range"] = rng
    return r


VERDUNGO = _rec("Verdungo's Hearty Cord", "Mithril Coil", "unique",
                [_roll("+132% Enhanced Defense", "Modstr2v", 132, [90, 140]),
                 _roll("+31 to Vitality", "ModStr1c", 31, [30, 40])])
CHARM = _rec("Lapis Grand Charm of Life", "Grand Charm", "magic",
             [_roll("+17 to Life", "ModStr1u", [17]), _roll("Cold Resist +19%", "ModStr1k", [19])])


def test_unique_writes_its_name_and_rolls_against_the_top_of_their_range():
    assert digest.item_text(VERDUNGO, []) == "Verdungo's Hearty Cord edef132/140 vit31/40"


def test_magic_item_writes_its_rarity_and_base_instead_of_its_name():
    assert digest.item_text(CHARM, []) == "m Grand Charm life17 cr19"


def test_runeword_writes_its_base_flags_and_skill():
    insight = _rec("Insight", "Grim Scythe", "runeword",
                   [_roll("Level 15 Meditation Aura When Equipped", "ModitemAura", 15, [12, 17]),
                    _roll("+4 to Critical Strike", "ItemModifierNonClassSkill", 4, [1, 6])],
                   sockets=4, ethereal=True)
    assert digest.item_text(insight, []) == \
        "Insight Grim Scythe eth Meditation aura15/17 +4/6 Critical Strike"


def test_a_damage_pair_is_one_line_with_no_range():
    rolls = [_roll("Adds 1-5 cold damage", "strModColdDamageRange", 1, [1, 2]),
             _roll("Adds 1-5 cold damage", "strModColdDamageRange", 5, [3, 5])]
    assert digest.item_text(_rec("The Eye of Etlich", "Amulet", "unique", rolls), []) == \
        "The Eye of Etlich cold1-5"


def test_a_line_with_no_entry_or_no_match_is_quoted_and_counted():
    plain = []
    rec = _rec("Foo", "Ring", "unique", [_roll("Some New Stat 4", "NoSuchKey", [4]),
                                          _roll("Life +5", "ModStr1u", [5])], review=[{}])
    assert digest.item_text(rec, plain) == 'Foo "Some New Stat 4" "Life +5" ?'
    assert plain == ["Some New Stat 4", "Life +5"]


def test_a_negative_resistance_keeps_its_sign():
    rec = _rec("Latent Black Cleft", "Amulet", "unique",
               [_roll("Magic Resist -52%", "ModStr1m", [-52])])
    assert digest.item_text(rec, []) == "Latent Black Cleft mr-52"


def test_digest_groups_by_character_and_container_and_merges_like_items():
    tabs = {
        (A, R, "KEL", "equipped", ""): {"belt": (VERDUNGO, 1)},
        (A, R, "KEL", "inventory", ""): {"1,0": (CHARM, 1), "0,0": (CHARM, 1),
                                         "0,1": (VERDUNGO, 1)},
        (A, R, "", "stash", "runes"): {"Ber Rune": (_rec("Ber Rune", "Ber Rune", "normal"), 2),
                                       "El Rune": (_rec("El Rune", "El Rune", "normal"), 33)},
        (A, "Offline", "OTHER", "inventory", ""): {"0,0": (CHARM, 1)},
    }
    d = digest.digest(tabs, A, R)
    lines = d.text.splitlines()
    body = lines[lines.index("@KEL"):]
    assert body == ["@KEL",
                    "Adv! KEL's character sheet is not stored; open it in the game",
                    "E belt:Verdungo's Hearty Cord edef132/140 vit31/40",
                    "I m Grand Charm life17 cr19 x2 | Verdungo's Hearty Cord edef132/140 vit31/40",
                    "@SHARED",
                    "R El Rune x33 | Ber Rune x2"]
    assert d.plain == []
    assert digest.characters(tabs, A, R) == ["KEL"]
    assert "@SHARED" not in digest.digest(tabs, A, R, ["KEL"], shared=False).text


def test_digest_writes_class_level_skill_levels_and_mercenary():
    tabs = {(A, R, "KEL", "mercenary", ""): {"helm": (VERDUNGO, 1)}}
    who = (A, R, "KEL")
    d = digest.digest(tabs, A, R, shared=False, sheets={who: ("Sorceress", 92)},
                      skills={who: {"Frozen Orb": ("Cold Spells", 20), "Ice Bolt": ("Cold Spells", 1)}},
                      mercs={who: ("Aiden", "Desert Mercenary", 88), (A, R, "ZED"): ("Bo", "Rogue Scout", 9)})
    lines = d.text.splitlines()
    assert lines[lines.index("@KEL Sorceress 92"):] == [
        "@KEL Sorceress 92",
        "Sk Frozen Orb 20, Ice Bolt 1",
        "Hard Frozen Orb 20, Ice Bolt 1 (1/2)",
        "Adv1",
        "Adv2",
        "Merc Aiden Desert Mercenary 88: helm:Verdungo's Hearty Cord edef132/140 vit31/40",
        "@ZED",
        "Adv! ZED's character sheet is not stored; open it in the game",
        "Merc Bo Rogue Scout 9"]


def test_digest_writes_hard_points_and_advanced_stats_by_weapon_set():
    who = (A, R, "BAR")
    amulet = _rec("", "Amulet", "magic") | {"code": "amu", "stats": [
        {"line": "+1 to Masteries (Barbarian Only)", "key": "StrSklTabItem12", "value": [1]},
        {"line": "+20% Faster Cast Rate", "key": "ModStr4v", "value": [20]}]}
    wand = _rec("", "Wand", "magic") | {"code": "wnd", "stats": [
        {"line": "+10% Faster Cast Rate", "key": "ModStr4v", "value": [10]}]}
    tabs = {who + ("equipped", ""): {"amulet": (amulet, 1), "right hand II": (wand, 1)}}
    d = digest.digest(tabs, A, R, shared=False, sheets={who: ("Barbarian", 80)},
                      skills={who: {"Natural Resistance": ("Combat Masteries", 3)}})
    lines = d.text.splitlines()
    assert lines[lines.index("@BAR Barbarian 80") + 2:][:3] == [
        "Hard Natural Resistance 2 (1/2)",
        "Adv1 fcr20 fr28 cr28 lr28 pr28",
        "Adv2 fcr30 fr28 cr28 lr28 pr28"]


def test_every_figure_has_a_digest_code():
    from deckard import stats
    assert set(stats.figures()) <= set(digest.wording()["figures"])


def test_an_unknown_tab_fails_loudly():
    with pytest.raises(ValueError, match="stash tab 'shared 9'"):
        digest.digest({(A, R, "", "stash", "shared 9"): {"0,0": (CHARM, 1)}}, A, R)


def test_every_stat_entry_compiles_and_formats():
    w = digest.wording()
    for key, entry in w["stats"].items():
        groups = w["patterns"][key].groups
        entry["out"].format("line", *["1"] * groups, hi="")
