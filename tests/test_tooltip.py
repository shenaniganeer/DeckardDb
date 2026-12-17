import json

import numpy as np
import pytest
from PIL import Image

from deckard import tooltip


# Tooltips found only around their hovered item (tooltip.near), by the item: the frame alone
# shows one side.
AROUND = {"shot-50": (2151, 739, 2210, 929)}
# Tooltips found only with one side mirrored about their hovered item: the left side lies over
# the dark panel border. Its left is the mirror image; its top is snapped to the darkening.
MIRRORED = {"shot-57": (349, 483, 473, 607)}


def test_finds_every_tooltip(samples, shot):
    """Expected boxes were checked by eye, framed and frameless; a screen listed with no box has no
    tooltip."""
    expected = json.loads((samples / "expected" / "tooltips.json").read_text(encoding="utf-8"))
    refs = tooltip.load_references(samples / "references")
    rgb = np.asarray(Image.open(samples / "screens" / f"{shot}.png").convert("RGB"))
    if shot in AROUND:
        tips = tooltip.near(rgb, refs, [AROUND[shot]])
    elif shot in MIRRORED:
        tips = tooltip.near(rgb, refs, [MIRRORED[shot]], mirrored=True)
    else:
        tips = tooltip.find(rgb, refs)
    got = sorted([t.left, t.top, t.right, t.bottom, t.body_bottom] for t in tips)
    assert got == sorted(expected[shot]), "box differs from samples/expected/tooltips.json"


def test_a_side_over_empty_cells_is_mirrored_about_the_hovered_item(samples):
    """Shot 47: the Horadric Cube's tooltip ends over empty inventory cells, so its right side shows
    no darkening; the box spans the Cube's hovered cells, inventory 0,2 to 1,3."""
    rgb = np.asarray(Image.open(samples / "screens" / "shot-47.png").convert("RGB"))
    refs = tooltip.load_references(samples / "references")
    assert tooltip.find(rgb, refs) == []
    assert tooltip.find(rgb, refs, beside=(1694, 870, 1818, 994)) == \
        [tooltip.Tooltip(1570, 779, 1942, 866, 866)]
    assert tooltip.near(rgb, refs, [(1694, 870, 1818, 994)]) == []
    assert tooltip.near(rgb, refs, [(1694, 870, 1818, 994)], mirrored=True) == \
        [tooltip.Tooltip(1570, 779, 1942, 866, 866)]


def test_a_tooltip_is_found_around_its_hovered_item(samples):
    """Below the item (shot 23, Grief in the right hand, framed), above it (shot 22, stash
    shared 1 8,5), and pushed up by the screen's bottom edge over the item (shot 15, the belt).
    Around an item it does not sit at (shot 23's boots slot), nothing is found."""
    refs = tooltip.load_references(samples / "references")
    shot = lambda n: np.asarray(Image.open(samples / "screens" / f"{n}.png").convert("RGB"))
    assert tooltip.near(shot("shot-23"), refs, [(1700, 290, 1836, 556)]) == \
        [tooltip.Tooltip(1287, 553, 2248, 1413, 1325)]
    assert tooltip.near(shot("shot-22"), refs, [(741, 614, 800, 673)]) == \
        [tooltip.Tooltip(408, 327, 1135, 611, 487)]
    assert tooltip.near(shot("shot-15"), refs, [(1950, 644, 2086, 716)]) == \
        [tooltip.Tooltip(1745, 577, 2291, 1437, 1349)]
    assert tooltip.near(shot("shot-23"), refs, [(2200, 584, 2336, 716)]) == []


def test_no_frame_no_tooltip():
    assert tooltip.find(np.zeros((300, 400, 3), np.uint8)) == []


def test_frame_size_must_match_references():
    refs = {"panel": np.zeros((300, 400), np.float32)}
    with pytest.raises(ValueError, match="400x300"):
        tooltip.find(np.zeros((200, 400, 3), np.uint8), refs)
