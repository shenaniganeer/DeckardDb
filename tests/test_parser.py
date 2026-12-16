import json

import numpy as np
from PIL import Image

from deckard import parser
from deckard.tooltip import Tooltip


def test_reads_every_sample_tooltip(samples, shot):
    """Each sample tooltip's body lines, colours and hints equal the checked transcript."""
    boxes = json.loads((samples / "expected" / "tooltips.json").read_text(encoding="utf-8"))
    tr = json.loads((samples / "expected" / "transcripts.json").read_text(encoding="utf-8"))
    glyphs = parser.load_glyphs()
    wrong = []
    rgb = np.asarray(Image.open(samples / "screens" / f"{shot}.png").convert("RGB"))
    for box, tip in zip(sorted(boxes[shot]), tr.get(shot, [])):
        got = parser.read(rgb, Tooltip(*box), glyphs)
        for i, (g, w) in enumerate(zip(got["lines"], tip["lines"])):
            if g != w:
                wrong.append(f"{shot} line {i}: read {g}, transcribed {w}")
        if got["hints"] != tip["hints"]:
            wrong.append(f"{shot} hints: read {got['hints']}, transcribed {tip['hints']}")
        if len(got["lines"]) != len(tip["lines"]):
            wrong.append(f"{shot}: {len(got['lines'])} lines, {len(tip['lines'])} transcribed")
    assert not wrong, "\n".join(wrong)


def test_hints_are_found_in_a_box_with_no_divider(samples, shot):
    """A box found without its hint divider reads as the box with it."""
    boxes = json.loads((samples / "expected" / "tooltips.json").read_text(encoding="utf-8"))
    glyphs = parser.load_glyphs()
    rgb = np.asarray(Image.open(samples / "screens" / f"{shot}.png").convert("RGB"))
    for tip in (Tooltip(*box) for box in boxes[shot]):
        if tip.body_bottom != tip.bottom:
            undivided = Tooltip(tip.left, tip.top, tip.right, tip.bottom, tip.bottom)
            assert parser.read(rgb, undivided, glyphs) == parser.read(rgb, tip, glyphs)


def test_the_word_decides_between_i_and_1():
    def glyphs(text):
        out, x = [], 0
        for ch in text:
            if ch != " ":
                out.append((ch, x, x + 10, "white"))
            x += 10 + (parser.SPACE if ch == " " else 0)
        return out
    read = lambda text: "".join(s[0] for s in parser._spans(parser._context(glyphs(text))))
    assert read("1mmortal King's") == "Immortal King's"
    assert read("Strength: 1I0") == "Strength: 110"
    assert read("+1 to Skills") == "+1 to Skills"


def test_art_beside_a_line_is_dropped():
    # Glyph runs as (text, x of its first glyph, colour), each glyph 10 px wide, 2 px apart.
    def glyphs(*runs):
        return [(ch, x + 12 * i, x + 12 * i + 10, colour)
                for text, x, colour in runs for i, ch in enumerate(text)]
    read = lambda *runs: "".join(g[0] for g in parser._trim(parser._ungrey(glyphs(*runs))))
    # A socketed item's grey base name over art that reads as a few white specks.
    assert read(("-i,", 80, "white"), ("PhaseBlade", 380, "grey")) == "PhaseBlade"
    # Art far to the side of a name; and grey art on a white line.
    assert read((":,", 80, "gold"), ("Grief", 440, "gold")) == "Grief"
    assert read(("Damage", 300, "white"), ("i", 900, "grey")) == "Damage"


def test_art_inside_a_word_keeps_the_text_it_covers():
    # Sigon's Gage (live frame): white gauntlet art reads as "i'" between n and s; the
    # apostrophe holds some green ink, the art's i none.
    names = ["green", "white"]
    cls = np.full((4, 40), -1)
    spans = [("n", 0, 8, 0), ("i", 10, 12, 1), ("'", 12, 15, 1), ("s", 18, 26, 0)]
    for _, x0, x1, c in spans:
        cls[:, x0:x1] = c
    cls[0, 13] = 0
    got = parser._unart([(ch, x0, x1, names[c]) for ch, x0, x1, c in spans], cls, names)
    assert [(g[0], g[3]) for g in got] == [("n", "green"), ("'", "green"), ("s", "green")]


def test_art_ending_a_line_inside_its_last_word_is_dropped():
    # Black Hades (live frame): a white highlight of glove art reads as an apostrophe touching
    # the s; it holds no gold ink and no other glyph of the line is white.
    names = ["gold", "white"]
    cls = np.full((4, 60), -1)
    spans = [("H", 0, 8, 0), ("s", 30, 39, 0), ("'", 39, 42, 1)]
    for _, x0, x1, c in spans:
        cls[:, x0:x1] = c
    got = parser._unart([(ch, x0, x1, names[c]) for ch, x0, x1, c in spans], cls, names)
    assert "".join(g[0] for g in got) == "Hs"


def test_glyphs_are_current(samples):
    """The committed glyph file is what the sample library teaches; rebuild with
    `uv run deckard-glyphs <samples>`."""
    learned = parser.learn(parser.labelled(samples))
    saved = parser.load_glyphs()
    assert [(g.char, g.bits.tobytes(), g.bits.shape) for g in learned] == \
        [(g.char, g.bits.tobytes(), g.bits.shape) for g in saved]
