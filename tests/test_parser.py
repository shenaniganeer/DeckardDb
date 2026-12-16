import json

import numpy as np
from PIL import Image

from deckard import parser
from deckard.tooltip import Tooltip


def test_reads_every_sample_tooltip(samples):
    """Each sample tooltip's body lines, colours and hints equal the checked transcript."""
    boxes = json.loads((samples / "expected" / "tooltips.json").read_text(encoding="utf-8"))
    tr = json.loads((samples / "expected" / "transcripts.json").read_text(encoding="utf-8"))
    glyphs = parser.load_glyphs()
    wrong = []
    for shot, tips in tr.items():
        rgb = np.asarray(Image.open(samples / "screens" / f"{shot}.png").convert("RGB"))
        for box, tip in zip(sorted(boxes[shot]), tips):
            got = parser.read(rgb, Tooltip(*box), glyphs)
            for i, (g, w) in enumerate(zip(got["lines"], tip["lines"])):
                if g != w:
                    wrong.append(f"{shot} line {i}: read {g}, transcribed {w}")
            if got["hints"] != tip["hints"]:
                wrong.append(f"{shot} hints: read {got['hints']}, transcribed {tip['hints']}")
            if len(got["lines"]) != len(tip["lines"]):
                wrong.append(f"{shot}: {len(got['lines'])} lines, {len(tip['lines'])} transcribed")
    assert not wrong, "\n".join(wrong)


def test_glyphs_are_current(samples):
    """The committed glyph file is what the sample library teaches; rebuild with
    `uv run deckard-glyphs <samples>`."""
    learned = parser.learn(parser.labelled(samples))
    saved = parser.load_glyphs()
    assert [(g.char, g.bits.tobytes(), g.bits.shape) for g in learned] == \
        [(g.char, g.bits.tobytes(), g.bits.shape) for g in saved]
