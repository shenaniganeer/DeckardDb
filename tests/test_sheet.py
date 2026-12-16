import numpy as np
from PIL import Image

from deckard import sheet

# Each character-sheet sample and the character on it, checked by eye.
EXPECTED = {
    "references/character.png": sheet.Character("TEST", 1, "Barbarian"),
    "references/character-advanced.png": sheet.Character("TEST", 1, "Barbarian"),
    "screens/shot-37.png": sheet.Character("HROTHGAR", 89, "Barbarian"),
    "screens/shot-38.png": sheet.Character("HROTHGAR", 89, "Barbarian"),
}


def test_reads_every_character_sheet(samples):
    got = {f: sheet.read(np.asarray(Image.open(samples / f).convert("RGB"))) for f in EXPECTED}
    assert got == EXPECTED


def test_classes_come_from_the_game_strings():
    assert sorted(sheet.classes().values()) == ["Amazon", "Assassin", "Barbarian", "Druid",
                                                "Necromancer", "Paladin", "Sorceress", "Warlock"]
