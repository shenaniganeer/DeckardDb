import json

from deckard import lines


def test_every_line_after_the_name_matches_a_game_string(samples):
    """Lines past a tooltip's first three are stats and item properties; the first three hold the
    name, base and runeword runes, which item identification reads."""
    tr = json.loads((samples / "expected" / "transcripts.json").read_text(encoding="utf-8"))
    missing = [f"{shot}: {text!r}"
               for shot, tips in tr.items() for tip in tips
               for text in ("".join(s[0] for s in ln) for ln in tip["lines"][3:])
               if text and not lines.match(text)]
    assert not missing, "\n".join(missing)


def test_reads_numbers_and_placeholders():
    m = lines.match("50% Chance to cast level 16 Bone Spear on striking")[0]
    assert (m.key, m.numbers, m.texts) == ("ItemExpansiveChanc1", (50, 16), ("bone spear",))


def test_splits_class_only_and_per_level():
    m = lines.match("+2 to Combat Skills (Barbarian Only)")[0]
    assert m.numbers == (2,) and m.only is not None
    assert lines.match("(Barbarian Only)")[0].only is None
    m = lines.match("+33% Deadly Strike (Based on Character Level)")[0]
    assert (m.key, m.numbers, m.per_level) == ("ModStr5q", (33,), True)


def test_a_class_only_single_skill_names_the_whole_skill():
    for line, name in (("+1 to Flame Wave (Warlock Only)", "flame wave"),
                       ("+3 to Whirlwind (Barbarian Only)", "whirlwind")):
        got = {(m.key, m.texts) for m in lines.match(line)}
        assert ("ItemModifierClassSkill", (name,)) in got
        assert all(t == (name,) for _, t in got)


def test_single_skill_beats_class_skill():
    m = lines.match("+4 to Critical Strike")[0]
    assert (m.key, m.texts) == ("ItemModifierNonClassSkill", ("critical strike",))
