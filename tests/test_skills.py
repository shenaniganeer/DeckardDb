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
