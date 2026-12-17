import json

import pytest

from deckard import item

# shot: (name, base code, rarity, ethereal, sockets), read off the screenshots.
IDENTITY = {
    "shot-01": ("Arreat's Face", "baa", "unique", False, 1),
    "shot-02": ("Skullder's Ire", "xpl", "unique", False, 0),
    "shot-03": ("Gore Rider", "xhb", "unique", False, 0),
    "shot-04": ("Tomb Reaver", "7pa", "unique", False, 3),
    "shot-05": ("The Reaper's Toll", "7s8", "unique", False, 0),
    "shot-06": ("Bonehew", "7o7", "unique", False, 2),
    "shot-07": ("Dwarf Star", "rin", "unique", False, 0),
    "shot-08": ("Nagelring", "rin", "unique", False, 0),
    "shot-09": ("Raven Frost", "rin", "unique", False, 0),
    "shot-10": ("The Eye of Etlich", "amu", "unique", False, 0),
    "shot-11": ("Highlord's Wrath", "amu", "unique", False, 0),
    "shot-12": ("Renewed Bone Break", "cs2", "unique", False, 0),
    "shot-13": ("Gheed's Fortune", "cm3", "unique", False, 0),
    "shot-14": ("Aldur's Advance", "xtb", "set", False, 0),
    "shot-15": ("Trang-Oul's Girth", "utc", "set", False, 0),
    "shot-16": ("Laying of Hands", "ulg", "set", False, 0),
    "shot-17": ("Shadow Circle", "rin", "rare", False, 0),
    "shot-18": ("Eagle Blazer", "mbt", "rare", False, 0),
    "shot-19": ("Rune Nails", "mbt", "rare", False, 0),
    "shot-20": ("Small Charm of Vita", "cm1", "magic", False, 0),
    "shot-21": ("Sharp Grand Charm", "cm3", "magic", False, 0),
    "shot-22": ("Great Wyrm's Ring of Sorcery", "rin", "magic", False, 0),
    "shot-23": ("Grief", "7cr", "runeword", False, 5),
    "shot-24": ("Oath", "7gs", "runeword", True, 4),
    "shot-25": ("Insight", "9wc", "runeword", True, 4),
    "shot-26": ("Perfect Topaz", "gpy", "normal", False, 0),
    "shot-27": ("Perfect Ruby", "gpr", "normal", False, 0),
    "shot-28": ("Emerald", "gsg", "normal", False, 0),
    "shot-29": ("Ber Rune", "r30", "normal", False, 0),
    "shot-30": ("Sur Rune", "r29", "normal", False, 0),
    "shot-31": ("Cham Rune", "r32", "normal", False, 0),
    "shot-32": ("Superior Dusk Shroud", "uui", "superior", False, 3),
    "shot-33": ("Dusk Shroud", "uui", "normal", True, 4),
    "shot-34": ("Doom Torc", "amu", "crafted", False, 0),
    "shot-35": ("Dimensional Blade", "9cr", "magic", False, 0),
    "shot-36": ("Rhyme", "bsh", "runeword", False, 2),
    "shot-43": ("Small Charm of Vita", "cm1", "magic", False, 0),
    "shot-44": ("Sharp Grand Charm", "cm3", "magic", False, 0),
    "shot-45": ("Immortal King's Detail", "zhb", "set", False, 0),
    "shot-46": ("Jewel of Fervor", "jew", "magic", False, 0),
    "shot-48": ("Djinn Slayer", "7sm", "unique", False, 1),
    "shot-49": ("Herald of Zakarum", "pa9", "unique", False, 1),
    "shot-50": ("Harpoonist's Grand Charm of Shock", "cm3", "magic", False, 0),
    "shot-52": ("Superior Mage Plate", "xtp", "superior", False, 3),
    "shot-53": ("Superior Dusk Shroud", "uui", "superior", False, 4),
    "shot-55": ("Doom Fist", "9ar", "rare", False, 0),
    "shot-56": ("Aldur's Rhythm", "9mt", "set", False, 3),
    "shot-57": ("Cerebus' Bite", "drb", "unique", False, 0),
}
# The magic find of the gem in Arreat's Face's socket is no property of the unique.
REVIEW = {"shot-01": ["24% Better Chance of Getting Magic Items"],
          # Damage from what fills Aldur's Rhythm's sockets, and a blunt weapon's bonus against
          # undead, which the item tables do not hold.
          "shot-56": ["Adds 40-62 damage", "+50% Damage to Undead"]}


def _records(samples):
    tr = json.loads((samples / "expected" / "transcripts.json").read_text(encoding="utf-8"))
    return {shot: item.build(tip["lines"]) for shot, tips in tr.items() for tip in tips}


def test_identifies_every_sample_tooltip(samples):
    recs = _records(samples)
    assert recs.keys() == IDENTITY.keys()
    wrong = [f"{shot}: {got}, expected {IDENTITY[shot]}" for shot, r in recs.items()
             if (got := (r["name"], r["code"], r["rarity"], r["ethereal"], r["sockets"]))
             != IDENTITY[shot]]
    assert not wrong, "\n".join(wrong)


def test_reviews_only_lines_no_table_explains(samples):
    got = {shot: [e["line"] for e in r["review"]] for shot, r in _records(samples).items()
           if r["review"]}
    assert got == REVIEW


def test_a_gold_quest_item_is_no_unique():
    rec = item.build([[["Horadric Cube", "gold"]]])
    assert (rec["name"], rec["code"], rec["rarity"]) == ("Horadric Cube", "box", "quest")
    # Flagged unique, not quest, with no unique entry: the Standard of Heroes (live frame).
    rec = item.build([[["Standard of Heroes", "gold"]], [["Required Level: 90", "white"]]])
    assert (rec["code"], rec["rarity"]) == ("std", "quest")


def test_an_orange_base_name_is_no_crafted_item():
    # A live frame's Worldstone Shard: an orange name, then an orange use line.
    rec = item.build([[["Western Worldstone Shard", "orange"]],
                      [["Right Click to terrorize Act 1", "orange"]]])
    assert (rec["name"], rec["code"], rec["rarity"], rec["review"]) == (
        "Western Worldstone Shard", "xa1", "normal", [])


def test_an_unidentified_item_is_known_by_its_base_and_rarity():
    # Live frame: the set entry is the only one on Mesh Boots.
    rec = item.build([[["Mesh Boots", "green"]], [["Defense: 37", "white"]],
                      [["Required Strength: 65", "white"]], [["Unidentified", "red"]]])
    assert (rec["name"], rec["code"], rec["rarity"], rec["unidentified"]) == \
        ("Natalya's Soul", "xmb", "set", True)
    # Many uniques are rings: the name stays open, with every candidate kept.
    rec = item.build([[["Ring", "gold"]], [["Unidentified", "red"]]])
    assert rec["name"] == "" and rec["rarity"] == "unique" and len(rec["candidates"]) > 1


def test_runes_in_a_unique_add_to_its_stats():
    # Heaven's Light with a Shael (live frame): its 20% attack speed and the rune's 20% show as
    # one 40% line, and the quoted runes line does not make it a runeword.
    rec = item.build([[["Heaven's Light", "gold"]], [["Mighty Scepter", "gold"]],
                      [["'Shael'", "gold"]], [["+40% Increased Attack Speed", "blue"]],
                      [["Socketed (1)", "blue"]]])
    assert (rec["rarity"], rec["sockets"]) == ("unique", 1)
    assert not [r for r in rec["review"] if "Attack Speed" in r["line"]]


def test_an_upgraded_set_item_keeps_its_upgraded_base():
    # Death's Guard is a Sash in the set table; a cube recipe makes it a Demonhide Sash.
    rec = item.build([[["Death's Guard", "green"]], [["Demonhide Sash", "green"]]])
    assert (rec["code"], rec["base"], rec["rarity"]) == ("zlb", "Demonhide Sash", "set")


def _facet(*stats):
    return item.build([[["Rainbow Facet", "gold"]], [["Jewel", "gold"]]]
                      + [[[s, "blue"]] for s in stats])


# Eight Rainbow Facet entries share the name and the Jewel base; they differ by element and by
# casting on death or on level-up. Lines read off a live frame.
FACET = ["100% Chance to cast level 47 Chain Lightning when you Die",
         "Adds 1-74 lightning damage", "+3% to Lightning Skill Damage",
         "-3% to Enemy Lightning Resistance"]


def test_warlock_skill_levels_are_a_class_skill_line():
    # A live frame's Horazon's Countenance, the stat lines above its set bonuses.
    lines = [[["Horazon's Countenance", "green"]], [["Demonhead", "green"]],
             [["Defense: 131", "white"]], [["Required Level: 62", "white"]],
             [["+1 to Warlock Skills", "blue"]],
             [["83% Bonus to Attack Rating (Based on Character Level)", "blue"]],
             [["+19 to Strength", "blue"]], [["Magic Damage Reduced by 8", "blue"]]]
    rec = item.build(lines)
    assert (rec["name"], rec["rarity"], rec["review"]) == ("Horazon's Countenance", "set", [])


def test_class_only_single_skill_lines_match_their_skills():
    # A live frame's Measured Wrath, its stat lines up to the class-only skills.
    lines = [[["Measured Wrath", "gold"]], [["Burnt Text", "gold"]],
             [["+1 to Warlock Skills", "blue"]],
             [["+1 to Flame Wave (Warlock Only)", "blue"]],
             [["+3 to Ring of Fire (Warlock Only)", "blue"]],
             [["+1 to Summon Tainted (Warlock Only)", "blue"]]]
    rec = item.build(lines)
    assert (rec["name"], rec["rarity"], rec["review"]) == ("Measured Wrath", "unique", [])


def test_entries_sharing_name_and_base_are_told_apart_by_their_stat_lines():
    rec = _facet(*FACET)
    assert (rec["code"], rec["rarity"], rec["review"]) == ("jew", "unique", [])
    assert {x["line"] for x in rec["rolls"]} == set(FACET[2:])


def test_no_entry_explaining_every_line_fails_loudly():
    with pytest.raises(ValueError, match="0 of 8 table entries"):
        _facet("100% Chance to cast level 47 Chain Lightning when you Level-Up", *FACET[1:])


def test_rolls_hold_variable_stats_with_their_range(samples):
    recs = _records(samples)
    arreat = {x["line"]: (x["value"], x["range"]) for x in recs["shot-01"]["rolls"]}
    assert arreat == {"6% Life stolen per hit": (6, [3, 6]),
                      "+174% Enhanced Defense": (174, [150, 200])}
    etlich = [(x["value"], x["range"]) for x in recs["shot-10"]["rolls"]
              if x["line"] == "Adds 1-4 cold damage"]
    assert etlich == [(1, [1, 2]), (4, [3, 5])]
    insight = {x["line"]: x["range"] for x in recs["shot-25"]["rolls"]}
    assert insight["Level 15 Meditation Aura When Equipped"] == [12, 17]
    assert "+5 to all Attributes" not in insight
    # Superior base mods under a runeword: the runeword has no enhanced defense.
    assert [(x["value"], x["range"]) for x in recs["shot-36"]["rolls"]] == [(9, [5, 15])]
    # Magic, rare and crafted items keep every stat line, with no range.
    assert [x["value"] for x in recs["shot-17"]["rolls"]] == [[6], [6], [3], [26], [27]]


def test_stats_hold_every_blue_stat_line_and_the_printed_defense(samples):
    tr = json.loads((samples / "expected" / "transcripts.json").read_text(encoding="utf-8"))
    for shot, tips in tr.items():
        for tip in tips:
            rec = item.build(tip["lines"])
            blue = ["".join(t for t, _ in ln) for ln in tip["lines"][1:]
                    if ln and all(c == "blue" for _, c in ln)]
            got = [s["line"] for s in rec["stats"]]
            assert all(g in blue for g in got) and len(got) == len(set(got)), shot
            # Only the socket and ethereal lines are left out.
            assert len(blue) - len(got) <= 1 + rec["ethereal"], (shot, set(blue) - set(got))
            # "Defense: 46" in white, or "Defense: " white and "164" blue when items raise it.
            printed = [int(t[len("Defense: "):]) for ln in tip["lines"]
                       if (t := "".join(s for s, _ in ln)).startswith("Defense: ")
                       and t[len("Defense: "):].isdigit()]
            assert rec.get("defense") == (printed[0] if printed else None), shot
    girth = {s["line"]: s for s in item.build(tr["shot-15"][0]["lines"])["stats"]}
    # A fixed stat of a set item, which `rolls` leaves out.
    assert girth["+66 to Life"]["value"] == [66] and girth["+66 to Life"]["key"]
    assert item.build(tr["shot-15"][0]["lines"])["defense"] == 164
