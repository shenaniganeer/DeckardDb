from types import SimpleNamespace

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


def test_an_underscore_is_read_from_the_gap_between_words():
    """OCR reads Umple_Nu as two words; a bright bar along the bottom of the gap is its
    underscore, as on the selection screen's frame of that character."""
    def word(text, x, w):
        return SimpleNamespace(text=text, bounding_rect=SimpleNamespace(x=x, y=10, width=w,
                                                                         height=30))
    grey = np.full((60, 200), 80, np.uint8)
    grey[44:46, 60:90] = 240                 # 4 px below the words' bottoms, across the gap
    assert sheet._joined([word("UmpLE", 0, 60), word("Nu", 90, 30)], grey) == "UmpLE_Nu"
    assert sheet._joined([word("Z", 120, 20), word("LECH", 150, 40)], grey) == "Z LECH"
    assert sheet._character("UmpLE_Nu", "LEVEL I DRUID") == sheet.Character("UMPLE_NU", 1, "Druid")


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


def test_a_mercenary_kind_is_the_kind_whose_first_word_is_read():
    # OCR's reading of a Desert Mercenary's level line on every sample.
    assert sheet._mercenary("FAZEL", 'LEVEL 88 DESERT ITIERCEN"ARY') == \
        sheet.Mercenary("FAZEL", 88, "Desert Mercenary")
    assert sheet._mercenary("KAS1M", "LEVEL 83 DESERT MERCENARY").name == "KASIM"
    assert sheet._kind("IRON WOLF") == "Iron Wolf"
    for read in ("ITIERCEN\"ARY", "ROGUE DESERT"):
        with pytest.raises(sheet.SheetError):
            sheet._kind(read)
    assert sorted(sheet.kinds()) == ["Barbarian", "Desert Mercenary", "Iron Wolf", "Rogue Scout"]


def test_classes_come_from_the_game_strings():
    assert sorted(sheet.classes().values()) == ["Amazon", "Assassin", "Barbarian", "Druid",
                                                "Necromancer", "Paladin", "Sorceress", "Warlock"]
