"""The digit templates are learned from the user-checked counts (samples/expected/counts.json) and
read every one of them back (docs/capture.md, "Gems, Materials and Runes")."""

import json

import numpy as np
from PIL import Image

from deckard import counts


def _checked(samples):
    expected = json.loads((samples / "expected" / "counts.json").read_text(encoding="utf-8"))
    expected = {k: v for k, v in expected.items() if not k.startswith("_")}
    frames = {k: np.asarray(Image.open(samples / "references" / f"{k}.png").convert("RGB"))
              for k in expected}
    return expected, frames


def test_the_templates_are_the_ones_the_checked_counts_teach(samples):
    expected, frames = _checked(samples)
    learned = counts.learn(frames, expected)        # raises unless every checked count reads back
    stored = counts.load()
    assert sorted(learned) == sorted(stored)
    for d, t in learned.items():
        assert np.array_equal(t, stored[d]), f"digit {d} differs from digits.npz: rebuild it"


def test_every_checked_count_reads(samples):
    expected, frames = _checked(samples)
    digits = counts.load()
    for name, checked in expected.items():
        tab = name.removeprefix("stash-")
        assert counts.read(frames[name], tab, digits) == checked, name
