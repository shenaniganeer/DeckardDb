"""Reads the character sheet's name, level and class with Windows' built-in text recognition
(records/decisions.md, "The character sheet is read with Windows' built-in text recognition").

The tooltip glyph reader does not apply: the sheet prints its name and level line in other fonts.
"""

import argparse
import asyncio
import io
import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from functools import cache
from pathlib import Path

import numpy as np
from PIL import Image

from deckard.tables import DATA

# Boxes in a 2560x1440 frame with the character sheet open.
NAME = (220, 240, 880, 290)
LEVEL = (220, 300, 500, 340)     # the experience figures to its right reach x 525 at level 91
# Boxes in a 2560x1440 frame with the mercenary screen open.
MERC_NAME = (236, 656, 860, 700)
MERC_LEVEL = (236, 718, 860, 752)
# The mercenary kinds' keys in the game's string table.
MERC_KINDS = ("RogueScout", "DesertMerc", "Iron Wolf", "Barbarian")
# The character selection screen's list: the strip down its entries' left edges, where the
# highlighted entry's frame is gold, and the span of its text.
LIST_EDGE = (2077, 80, 2082, 1260)
LIST_TEXT = (2090, 2470)
WARM = 40          # mean red minus blue over the strip on the gold frame; grey edges are near 0
ENTRY_MIN = 60     # rows of gold a whole entry spans at least; a full entry spans ~120
SCALE = 2         # Windows' OCR misreads the class at 1x on the samples, and reads both at 2x
# The game's font draws 1 like a capital I and 0 as a slashed zero.
DIGITS = str.maketrans({"I": "1", "Ø": "0"})
CLASS_EDITS = 3    # a class reading at most this many letters from its class name
CLASS_MARGIN = 3   # and every other class name at least this many further
NAME_FORM = re.compile(r"[A-Z][A-Z_-]{1,15}")   # D2R: 2 to 16 letters, with - or _
# OCR reads an underscore as a gap between words, and also splits names that have none. In a gap
# that holds an underscore, some row at or just below the words' bottoms (UNDER_PX, in the 2x
# image) is BRIGHT across at least UNDER_SHARE of the gap: 0.75 on Umple_Nu, at most 0.2 on
# Zlechak's split letters.
BRIGHT = 150
UNDER_SHARE = 0.5
UNDER_PX = 8


class SheetError(ValueError):
    pass


@dataclass(frozen=True)
class Character:
    name: str      # as the sheet prints it, in capitals
    level: int
    cls: str       # the game's class name, e.g. "Barbarian"


@dataclass(frozen=True)
class Mercenary:
    name: str      # as the screen prints it, in capitals
    level: int
    kind: str      # the game's kind name, e.g. "Desert Mercenary"


@cache
def _strings() -> dict[str, str]:
    return json.loads((DATA / "allstrings-eng.json").read_text(encoding="utf-8"))


def kinds() -> list[str]:
    """The mercenary kinds as the game names them."""
    return [_strings()[k] for k in MERC_KINDS]


@cache
def classes() -> dict[str, str]:
    """Class name in capitals, spaces removed, to the game's spelling: the party screen strings."""
    return {v.upper().replace(" ", ""): v for k, v in _strings().items() if k.startswith("partychar")}


async def _ocr(img: Image.Image) -> str:
    from winrt.windows.graphics.imaging import BitmapDecoder
    from winrt.windows.media.ocr import OcrEngine
    from winrt.windows.storage.streams import DataWriter, InMemoryRandomAccessStream
    buf = io.BytesIO()
    img.save(buf, "PNG")
    stream = InMemoryRandomAccessStream()
    writer = DataWriter(stream)
    writer.write_bytes(buf.getvalue())
    await writer.store_async()
    stream.seek(0)
    bmp = await (await BitmapDecoder.create_async(stream)).get_software_bitmap_async()
    engine = OcrEngine.try_create_from_user_profile_languages()
    if engine is None:
        raise SheetError("Windows has no text recognition language installed")
    grey = np.asarray(img.convert("L"))
    return " / ".join(_joined(line.words, grey) for line in (await engine.recognize_async(bmp)).lines)


def _joined(words, grey: np.ndarray) -> str:
    """A line's words, joined by "_" across a gap that holds an underscore, else by a space."""
    out = words[0].text
    for a, b in zip(words, words[1:]):
        ra, rb = a.bounding_rect, b.bounding_rect
        x0, x1 = int(ra.x + ra.width), int(rb.x)
        y1 = int(max(ra.y + ra.height, rb.y + rb.height))
        gap = grey[y1 - UNDER_PX:y1 + UNDER_PX, x0:x1] > BRIGHT
        under = x1 > x0 and gap.size and gap.mean(axis=1).max() >= UNDER_SHARE
        out += ("_" if under else " ") + b.text
    return out


def _text(rgb: np.ndarray, box) -> str:
    l, t, r, b = box
    img = Image.fromarray(rgb[t:b, l:r]).resize(((r - l) * SCALE, (b - t) * SCALE), Image.LANCZOS)
    # On a thread of its own: dxcam makes the calling thread a single-threaded COM apartment, in
    # which awaiting a WinRT call never returns.
    with ThreadPoolExecutor(1) as pool:
        return pool.submit(asyncio.run, _ocr(img)).result().strip()


def read(rgb: np.ndarray) -> Character:
    """The character on an open character sheet; raises SheetError on any text it cannot place."""
    return _character(_text(rgb, NAME), _text(rgb, LEVEL))


def mercenary(rgb: np.ndarray) -> Mercenary:
    """The mercenary on an open mercenary screen; raises SheetError on any text it cannot place."""
    return _mercenary(_text(rgb, MERC_NAME), _text(rgb, MERC_LEVEL))


def _mercenary(name: str, line: str) -> Mercenary:
    # A name holds no digits, and OCR reads this font's I as 1 ("KAS1M").
    name = name.replace(" ", "").upper().replace("1", "I")
    if not NAME_FORM.fullmatch(name):
        raise SheetError(f"mercenary name read as {name!r}")
    m = re.fullmatch(r"LEVEL\s+(\S+)\s+(.+)", line)
    if not m:
        raise SheetError(f"mercenary level line read as {line!r}")
    digits = m[1].translate(DIGITS)
    if not digits.isdigit():
        raise SheetError(f"mercenary level read as {m[1]!r}")
    return Mercenary(name, int(digits), _kind(m[2]))


def _kind(read: str) -> str:
    """The kind whose first word the reading holds (records/decisions.md, "A mercenary's kind is
    the one whose first word the level line holds")."""
    words = set(read.upper().split())
    hits = [k for k in kinds() if k.split()[0].upper() in words]
    if len(hits) != 1:
        raise SheetError(f"mercenary kind read as {read!r}, not one of {kinds()}")
    return hits[0]


def highlighted(rgb: np.ndarray) -> tuple[int, int] | None:
    """The rows (top, bottom) of the character selection list's highlighted entry, or None. The
    game frames it in gold; along LIST_EDGE every other entry's edge is grey."""
    l, t, r, b = LIST_EDGE
    strip = rgb[t:b, l:r].astype(np.int16)
    warm = np.flatnonzero((strip[..., 0] - strip[..., 2]).mean(axis=1) > WARM)
    if len(warm) == 0 or warm[-1] - warm[0] + 1 < ENTRY_MIN:
        return None
    return t + int(warm[0]), t + int(warm[-1]) + 1


def selected(rgb: np.ndarray) -> Character:
    """The character highlighted on the character selection screen; raises SheetError when the
    entry cannot be read, as when the list is scrolled so the entry is cut off."""
    rows = highlighted(rgb)
    if rows is None:
        raise SheetError("no character is highlighted")
    lines = _text(rgb, (LIST_TEXT[0], rows[0], LIST_TEXT[1], rows[1])).split(" / ")
    at = next((i for i, s in enumerate(lines) if s.startswith("LEVEL")), None)
    if not at:
        raise SheetError(f"highlighted entry read as {lines!r}")
    return _character(lines[at - 1], lines[at])


def _character(name: str, line: str) -> Character:
    # The selection list prints names in small capitals, which OCR reads in either case.
    name = name.replace(" ", "").upper()
    if not NAME_FORM.fullmatch(name):
        raise SheetError(f"name read as {name!r}, not a character name")
    m = re.fullmatch(r"LEVEL\s+(\S+)\s+(.+)", line)
    if not m:
        raise SheetError(f"level line read as {line!r}")
    digits = m[1].translate(DIGITS)
    if not digits.isdigit():
        raise SheetError(f"level read as {m[1]!r}")
    return Character(name, int(digits), _class(m[2]))


def _edits(a: str, b: str) -> int:
    """Levenshtein distance: the fewest letters inserted, deleted or replaced to turn a into b."""
    row = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        prev, row[0] = row[0], i
        for j, cb in enumerate(b, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (ca != cb))
    return row[-1]


def _class(read: str) -> str:
    """The class name closest to the OCR reading (records/decisions.md, "A misread class is the
    class name closest to the reading")."""
    key = read.replace(" ", "").upper()
    near = sorted((_edits(key, k), v) for k, v in classes().items())
    (best, cls), (second, _) = near[0], near[1]
    if best > CLASS_EDITS or second < best + CLASS_MARGIN:
        raise SheetError(f"class read as {read!r}, not one of {sorted(classes().values())}")
    return cls


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="deckard-sheet", description=__doc__.splitlines()[0])
    ap.add_argument("images", type=Path, nargs="+", help="screenshots with the character sheet open")
    for p in ap.parse_args(argv).images:
        print(p.name, read(np.asarray(Image.open(p).convert("RGB"))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
