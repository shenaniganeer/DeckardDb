import pytest

from deckard import skills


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
