import numpy as np
import pytest
from PIL import Image

from deckard import sheet

# Each character-sheet sample and the character on it, checked by eye.
EXPECTED = {
    "references/character.png": sheet.Character("TEST", 1, "Barbarian"),
    "references/character-advanced.png": sheet.Character("TEST", 1, "Barbarian"),
    "screens/shot-37.png": sheet.Character("HROTHGAR", 89, "Barbarian"),
    "screens/shot-38.png": sheet.Character("HROTHGAR", 89, "Barbarian"),
    "panels/sheet-necromancer.png": sheet.Character("ZLECHAK", 88, "Necromancer"),
}


def test_reads_every_character_sheet(samples):
    got = {f: sheet.read(np.asarray(Image.open(samples / f).convert("RGB"))) for f in EXPECTED}
    assert got == EXPECTED


def test_a_misread_class_is_the_closest_class_name():
    # Readings of one Necromancer's sheet at 1x to 4x scale.
    for read in ("NECROTOANCER", "NECROrnANCER", "NECROIT!ANCER", "NECRO m AN CEQ"):
        assert sheet._class(read) == "Necromancer"
    for read in ("SORCE", "LEVEL"):
        with pytest.raises(sheet.SheetError):
            sheet._class(read)


def test_class_names_lie_further_apart_than_a_misreading():
    keys = list(sheet.classes())
    assert min(sheet._edits(a, b) for a in keys for b in keys if a != b) > sheet.CLASS_EDITS


def test_classes_come_from_the_game_strings():
    assert sorted(sheet.classes().values()) == ["Amazon", "Assassin", "Barbarian", "Druid",
                                                "Necromancer", "Paladin", "Sorceress", "Warlock"]
