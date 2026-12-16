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
SCALE = 2          # Windows' OCR misreads the class at 1x on the samples, and reads both at 2x
# The game's font draws 1 like a capital I and 0 as a slashed zero.
DIGITS = str.maketrans({"I": "1", "Ø": "0"})
NAME_FORM = re.compile(r"[A-Z][A-Z_-]{1,15}")   # D2R: 2 to 16 letters, with - or _


class SheetError(ValueError):
    pass


@dataclass(frozen=True)
class Character:
    name: str      # as the sheet prints it, in capitals
    level: int
    cls: str       # the game's class name, e.g. "Barbarian"


@cache
def classes() -> dict[str, str]:
    """Class name in capitals, spaces removed, to the game's spelling: the party screen strings."""
    strings = json.loads((DATA / "allstrings-eng.json").read_text(encoding="utf-8"))
    return {v.upper().replace(" ", ""): v for k, v in strings.items() if k.startswith("partychar")}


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
    return " / ".join(line.text for line in (await engine.recognize_async(bmp)).lines)


def _text(rgb: np.ndarray, box) -> str:
    l, t, r, b = box
    img = Image.fromarray(rgb[t:b, l:r]).resize(((r - l) * SCALE, (b - t) * SCALE), Image.LANCZOS)
    # On a thread of its own: dxcam makes the calling thread a single-threaded COM apartment, in
    # which awaiting a WinRT call never returns.
    with ThreadPoolExecutor(1) as pool:
        return pool.submit(asyncio.run, _ocr(img)).result().strip()


def read(rgb: np.ndarray) -> Character:
    """The character on an open character sheet; raises SheetError on any text it cannot place."""
    name = _text(rgb, NAME).replace(" ", "")
    if not NAME_FORM.fullmatch(name):
        raise SheetError(f"name read as {name!r}, not a character name")
    line = _text(rgb, LEVEL)
    m = re.fullmatch(r"LEVEL\s+(\S+)\s+(.+)", line)
    if not m:
        raise SheetError(f"level line read as {line!r}")
    digits = m[1].translate(DIGITS)
    if not digits.isdigit():
        raise SheetError(f"level read as {m[1]!r}")
    cls = classes().get(m[2].replace(" ", ""))
    if cls is None:
        raise SheetError(f"class read as {m[2]!r}, not one of {sorted(classes().values())}")
    return Character(name, int(digits), cls)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="deckard-sheet", description=__doc__.splitlines()[0])
    ap.add_argument("images", type=Path, nargs="+", help="screenshots with the character sheet open")
    for p in ap.parse_args(argv).images:
        print(p.name, read(np.asarray(Image.open(p).convert("RGB"))))
    return 0


if __name__ == "__main__":
    sys.exit(main())
