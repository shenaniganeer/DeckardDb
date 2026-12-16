import json

import numpy as np
import pytest
from PIL import Image

from deckard import tooltip


def test_finds_every_tooltip(samples):
    """Expected boxes were checked by eye, framed and frameless; a screen listed with no box has no
    tooltip."""
    expected = json.loads((samples / "expected" / "tooltips.json").read_text(encoding="utf-8"))
    refs = tooltip.load_references(samples / "references")
    wrong = {}
    for shot, boxes in expected.items():
        rgb = np.asarray(Image.open(samples / "screens" / f"{shot}.png").convert("RGB"))
        got = sorted([t.left, t.top, t.right, t.bottom, t.body_bottom]
                     for t in tooltip.find(rgb, refs))
        if got != sorted(boxes):
            wrong[shot] = got
    assert not wrong, f"boxes differ from samples/expected/tooltips.json: {wrong}"


def test_a_side_over_empty_cells_is_mirrored_about_the_hovered_item(samples):
    """Shot 47: the Horadric Cube's tooltip ends over empty inventory cells, so its right side shows
    no darkening; the box spans the Cube's hovered cells, inventory 0,2 to 1,3."""
    rgb = np.asarray(Image.open(samples / "screens" / "shot-47.png").convert("RGB"))
    refs = tooltip.load_references(samples / "references")
    assert tooltip.find(rgb, refs) == []
    assert tooltip.find(rgb, refs, beside=(1694, 870, 1818, 994)) == \
        [tooltip.Tooltip(1570, 779, 1942, 866, 866)]


def test_no_frame_no_tooltip():
    assert tooltip.find(np.zeros((300, 400, 3), np.uint8)) == []


def test_frame_size_must_match_references():
    refs = {"panel": np.zeros((300, 400), np.float32)}
    with pytest.raises(ValueError, match="400x300"):
        tooltip.find(np.zeros((200, 400, 3), np.uint8), refs)
