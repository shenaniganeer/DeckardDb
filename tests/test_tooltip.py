import json

import numpy as np
from PIL import Image

from deckard import tooltip


def test_finds_every_framed_tooltip(samples):
    """Expected boxes were checked by eye; a screen listed with no box has no framed tooltip."""
    expected = json.loads((samples / "expected" / "tooltips.json").read_text(encoding="utf-8"))
    wrong = {}
    for shot, boxes in expected.items():
        rgb = np.asarray(Image.open(samples / "screens" / f"{shot}.png").convert("RGB"))
        got = sorted([t.left, t.top, t.right, t.bottom, t.body_bottom] for t in tooltip.find(rgb))
        if got != sorted(boxes):
            wrong[shot] = got
    assert not wrong, f"boxes differ from samples/expected/tooltips.json: {wrong}"


def test_no_frame_no_tooltip():
    assert tooltip.find(np.zeros((300, 400, 3), np.uint8)) == []
