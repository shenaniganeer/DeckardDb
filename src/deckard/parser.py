"""Reads an item tooltip into coloured lines by matching the game font's glyphs (method:
docs/tooltip.md, "Reading a tooltip").

The output form is ruled in records/decisions.md: per body line a list of [text, colour] spans, a
blank line as an empty list, the click hints as a separate list of strings.
"""

import argparse
import json
import re
import sys
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np
from PIL import Image

from deckard.tooltip import Tooltip

# Exact core pixel values of the tooltip text colours; antialiased edge pixels fall outside TOL.
TEXT = {"white": (255, 255, 255), "blue": (157, 157, 255), "gold": (255, 252, 169),
        "yellow": (255, 255, 143), "green": (0, 255, 0), "grey": (150, 150, 150),
        "red": (255, 111, 111), "orange": (255, 237, 0)}
HINT = {"hint": (209, 209, 209)}
TOL = 10            # L-inf distance to a palette colour that counts as text
PITCH = 36          # px between lines, from the box top for the body and the divider for hints
TEXT_TOP, TEXT_BOTTOM = 12, 38   # rows of a line's window, relative to its band's top
BODY_FOOT = (15, 16)             # px below the last body band: to the frame, or to the divider
GLYPH_COST = 4      # cost of placing a glyph, against one mismatched pixel
SPACE = 15          # px of gap between glyphs that is a word space; glyph gaps are narrower
MARKS = set(".,'")  # a word of these alone at either end of a line is art, not text
APART = 4 * SPACE   # px; a line is one run of words, so an end word this far from the next is art
NOISE = "grey"      # art matches this colour, and grey text fills a line alone: a line is its grey
                    # glyphs when they outnumber the rest, else the rest

GLYPHS = Path(__file__).parent / "data" / "glyphs.npz"


@dataclass(frozen=True)
class Glyph:
    char: str
    bits: np.ndarray    # (TEXT_BOTTOM - TEXT_TOP) x width bool


def load_glyphs(path: Path = GLYPHS) -> list[Glyph]:
    with np.load(path) as z:
        chars, widths, bits = z["chars"], z["widths"], z["bits"]
    h = TEXT_BOTTOM - TEXT_TOP
    flat = np.unpackbits(bits).astype(bool)
    out, at = [], 0
    for ch, w in zip(chars, widths):
        n = h * int(w)
        out.append(Glyph(str(ch), flat[at:at + n].reshape(h, int(w))))
        at += n
    return out


def save_glyphs(glyphs: list[Glyph], path: Path = GLYPHS) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(path, chars=np.array([g.char for g in glyphs]),
                        widths=np.array([g.bits.shape[1] for g in glyphs], np.int32),
                        bits=np.packbits(np.concatenate([g.bits.ravel() for g in glyphs])))


def _classes(rgb: np.ndarray, l, t, r, b, palette: dict) -> np.ndarray:
    """Palette index of each pixel in rows t..b, columns l..r, or -1; padded below so every
    line window fits."""
    crop = rgb[t:b + 1, l:r + 1].astype(np.int16)
    pal = np.array(list(palette.values()), np.int16)
    dist = np.abs(crop[:, :, None] - pal[None, None]).max(3)
    cls = np.where(dist.min(2) <= TOL, dist.argmin(2), -1)
    return np.pad(cls, ((0, TEXT_BOTTOM), (0, 0)), constant_values=-1)


def _divided(rgb: np.ndarray, tip: Tooltip) -> Tooltip:
    """The tooltip with its hint divider placed, for a box found with none whose height is lines
    plus both feet: the most trailing lines, on the hint pitch, whose ink is mostly hint grey."""
    bands = (tip.bottom - tip.top) // PITCH
    cls = _classes(rgb, tip.left, tip.top, tip.right, tip.bottom, {**TEXT, **HINT})
    hint = len(TEXT)
    for n in range(bands - 1, 0, -1):
        at = (bands - n) * PITCH + BODY_FOOT[1]
        ink = [cls[at + j * PITCH + TEXT_TOP:at + j * PITCH + TEXT_BOTTOM] for j in range(n)]
        if all((w == hint).sum() > (w >= 0).sum() / 2 for w in ink):
            return replace(tip, body_bottom=tip.top + at)
    raise ValueError(f"tooltip {tip} fits body and hint lines, but no trailing line is hints")


def _windows(rgb: np.ndarray, tip: Tooltip):
    """(body windows, hint windows): each a (palette names, class window) pair per line."""
    if tip.body_bottom == tip.bottom and (tip.bottom - tip.top) % PITCH == 2 * BODY_FOOT[1]:
        tip = _divided(rgb, tip)
    body_h = tip.body_bottom - tip.top
    if body_h % PITCH not in BODY_FOOT:
        raise ValueError(f"tooltip {tip} body height {body_h} is not lines of {PITCH} px plus "
                         f"{BODY_FOOT}")
    n_lines = body_h // PITCH
    hint_h = tip.bottom - tip.body_bottom
    if hint_h and hint_h % PITCH != BODY_FOOT[1]:
        raise ValueError(f"tooltip {tip} hint height {hint_h} is not lines of {PITCH} px plus "
                         f"{BODY_FOOT[1]}")
    n_hints = hint_h // PITCH
    body = _classes(rgb, tip.left, tip.top, tip.right, tip.body_bottom, TEXT)
    hint = _classes(rgb, tip.left, tip.body_bottom, tip.right, tip.bottom, HINT)
    cut = lambda cls, i: cls[i * PITCH + TEXT_TOP:i * PITCH + TEXT_BOTTOM]
    return ([(list(TEXT), cut(body, i)) for i in range(n_lines)],
            [(list(HINT), cut(hint, i)) for i in range(n_hints)])


_GROUPS: list = [None, None]    # [glyph list, its _grouped arrays]: the one in use


def _grouped(glyphs: list[Glyph]):
    """The glyphs by width, ascending: (w, float32 (w * n, H) array whose row j * n + i holds the
    group's glyph i's column j, each glyph's ink pixel count, each glyph's character)."""
    if _GROUPS[0] is not glyphs:
        groups = []
        for w in sorted({g.bits.shape[1] for g in glyphs}):
            gs = [g for g in glyphs if g.bits.shape[1] == w]
            bits = np.stack([g.bits for g in gs]).astype(np.float32)        # n, H, w
            groups.append((w, bits.transpose(2, 0, 1).reshape(w * len(gs), -1).copy(),
                           bits.sum((1, 2)), np.array([g.char for g in gs], dtype=object)))
        _GROUPS[:] = [glyphs, groups]
    return _GROUPS[1]


def _match(cls: np.ndarray, names: list[str], glyphs: list[Glyph]):
    """[(char, x0, x1, colour)] that explains the window's ink at least cost: a skipped column
    costs its ink, a placed glyph its mismatched pixels plus GLYPH_COST."""
    ink = cls >= 0
    H, W = ink.shape
    f = ink.astype(np.float32)
    total = f.sum(0)
    groups = _grouped(glyphs)
    ws = np.array([g[0] for g in groups], np.int64)
    wmax = int(ws.max())
    # A glyph that covers no ink costs more than skipping, which is free there: before the first
    # ink column by a glyph's width, and past the last, only skips. Glyphs are placed in between.
    inked = np.flatnonzero(total)
    start = max(0, int(inked[0]) - wmax) if len(inked) else 0
    end = int(inked[-1]) + 1 if len(inked) else 0
    span = f[:, start:min(W, end + wmax)]
    cum = np.concatenate([[0], np.cumsum(total)])
    # Per width: the best glyph's cost and character at each x (inf where none is placed).
    bx = np.full((len(ws), W), np.inf)
    bc = np.empty((len(ws), W), dtype=object)
    for i, (w, stack, sums, chars) in enumerate(groups):
        X = min(end, W - w + 1) - start         # placements start .. start + X - 1
        if X <= 0:
            continue
        # Overlap of each glyph at each x: its column j against ink column x + j, every column
        # in one product, then shifted and summed.
        cols = (stack @ span).reshape(w, len(sums), span.shape[1])
        overlap = cols[0, :, :X].copy()
        for j in range(1, w):
            overlap += cols[j, :, j:j + X]
        xs = np.arange(start, start + X)
        xor = (cum[xs + w] - cum[xs])[None] + sums[:, None] - 2 * overlap
        k = xor.argmin(0)
        bx[i, start:start + X] = xor[k, np.arange(X)] + GLYPH_COST
        bc[i, start:start + X] = chars[k]
    cost = np.full(W + 1 + wmax, np.inf)    # padded past W, where no glyph fits (bx is inf)
    cost[0] = 0
    back: list = [None] * (W + 1)
    for x in range(W):
        if cost[x] == np.inf:
            continue
        c = cost[x] + total[x]
        if c < cost[x + 1]:
            cost[x + 1], back[x + 1] = c, (x, None)
        if x >= end or x < start:
            continue
        c = cost[x] + bx[:, x]
        hit = c < cost[x + ws]
        if hit.any():
            for i in np.flatnonzero(hit):               # widths differ: one target each
                cost[x + ws[i]], back[x + ws[i]] = c[i], (x, bc[i, x])
    out = []
    x = W
    while x > 0:
        px, ch = back[x]
        if ch is not None:
            c = cls[:, px:x]
            c = c[c >= 0]
            out.append((ch, px, x, names[np.bincount(c, minlength=len(names)).argmax()]))
        x = px
    out.reverse()
    return _trim(_unart(_ungrey(out), cls, names))


def _unart(glyphs, cls=None, names=None):
    """Drops art read as glyphs of another colour than the text around it (silver item art under
    a set name read white, "S i igon's"): a run inside a word whose glyphs on both sides share
    another colour; a run ending a line's end word, in another colour than the rest of it and than
    every other glyph of the line ("Black Hades'": a white highlight of glove art); and a one-glyph end
    word in a colour no other glyph of the line has. A word is one colour. A glyph of a run inside
    or ending a word with any ink of the word's colour is text that art covers (the apostrophe of
    "Sigon's" under white gauntlet art) and stays, in the word's colour."""
    keep = lambda run, colour: [(g[0], g[1], g[2], colour) for g in run if cls is not None
                                and (cls[:, g[1]:g[2]] == names.index(colour)).any()]
    out = list(glyphs)
    i = 1
    while i < len(out) - 1:
        j = i
        while j < len(out) - 1 and out[j][3] == out[i][3]:
            j += 1
        before, after = out[i - 1], out[j]
        if (before[3] == after[3] != out[i][3] and out[i][1] - before[2] < SPACE
                and after[1] - out[j - 1][2] < SPACE):
            kept = keep(out[i:j], before[3])
            out[i:j] = kept
            i += len(kept)
        else:
            i = j
    words = _words(out)
    for end in (0, -1):
        w = words[end] if words else []
        n = 0                                       # the run at the word's outer end
        while n < len(w) and w[end - n if end else n][3] == w[end][3]:
            n += 1
        if 0 < n < len(w):
            run = w[-n:] if end else w[:n]
            rest = w[:-n] if end else w[n:]
            colour = run[0][3]
            if all(g[3] != colour for v in words if v is not w for g in v) \
                    and all(g[3] != colour for g in rest):
                kept = keep(run, rest[0][3])
                words[end] = rest + kept if end else kept + rest
        elif len(words) > 1 and len(words[end]) == 1:
            colour = words[end][0][3]
            if all(g[3] != colour for w in words if w is not words[end] for g in w):
                words.remove(words[end])
    return [g for w in words for g in w]


def _ungrey(glyphs):
    """The line's grey glyphs when they outnumber the rest, else the rest."""
    grey = sum(g[3] == NOISE for g in glyphs)
    return [g for g in glyphs if (g[3] == NOISE) == (2 * grey > len(glyphs))]


def _words(glyphs):
    words, prev = [], None
    for g in glyphs:
        if prev is None or g[1] - prev >= SPACE:
            words.append([])
        words[-1].append(g)
        prev = g[2]
    return words


def _trim(glyphs):
    """Drops art read as words from the line's ends: words of marks alone first, so a text word's
    distance is judged from the next real word, then words more than APART from the next."""
    words = _words(glyphs)
    while words and all(g[0] in MARKS for g in words[0]):
        words.pop(0)
    while words and all(g[0] in MARKS for g in words[-1]):
        words.pop()
    while len(words) > 1 and words[1][0][1] - words[0][-1][2] > APART:
        words.pop(0)
    while len(words) > 1 and words[-1][0][1] - words[-2][-1][2] > APART:
        words.pop()
    return [g for w in words for g in w]


def _context(glyphs):
    """The game font draws I and 1 almost alike, so the word decides: a 1 among letters is I, an
    I among digits is 1 (records/decisions.md)."""
    out = []
    for word in _words(glyphs):
        for i, g in enumerate(word):
            others = "".join(h[0] for j, h in enumerate(word) if j != i)
            letters = any(c.isalpha() for c in others) and not any(c.isdigit() for c in others)
            digits = any(c.isdigit() for c in others) and not any(c.isalpha() for c in others)
            if g[0] == "1" and letters:
                g = ("I", *g[1:])
            elif g[0] == "I" and digits:
                g = ("1", *g[1:])
            out.append(g)
    return out


def _spans(glyphs) -> list[list[str]]:
    """[[text, colour]]; a word space joins the span before it."""
    out: list[list[str]] = []
    prev = None
    for ch, x0, x1, col in glyphs:
        sp = " " if prev is not None and x0 - prev >= SPACE else ""
        if out and out[-1][1] == col:
            out[-1][0] += sp + ch
        else:
            if out:
                out[-1][0] += sp
            out.append([ch, col])
        prev = x1
    return out


def read(rgb: np.ndarray, tip: Tooltip, glyphs: list[Glyph]) -> dict:
    """{"lines": [[[text, colour], ...], ...], "hints": [text, ...]} for one tooltip."""
    body, hints = _windows(rgb, tip)
    return {"lines": [_spans(_context(_match(c, n, glyphs))) for n, c in body],
            "hints": ["".join(s[0] for s in _spans(_context(_match(c, n, glyphs))))
                      for n, c in hints]}


# Learning the glyphs from checked transcripts.

def labelled(samples: Path) -> list[tuple[str, list[str], np.ndarray, str]]:
    """(shot, palette names, class window, expected text) for every body and hint line of every
    sample tooltip, from samples/expected."""
    boxes = json.loads((samples / "expected" / "tooltips.json").read_text(encoding="utf-8"))
    tr = json.loads((samples / "expected" / "transcripts.json").read_text(encoding="utf-8"))
    out = []
    for shot, tips in tr.items():
        rgb = np.asarray(Image.open(samples / "screens" / f"{shot}.png").convert("RGB"))
        found = sorted(boxes[shot])
        if len(found) != len(tips):
            raise ValueError(f"{shot}: {len(found)} boxes but {len(tips)} transcripts")
        for box, tip in zip(found, tips):
            body, hints = _windows(rgb, Tooltip(*box))
            if len(body) != len(tip["lines"]) or len(hints) != len(tip["hints"]):
                raise ValueError(f"{shot} {box}: {len(body)} lines and {len(hints)} hints in the "
                                 f"box, {len(tip['lines'])} and {len(tip['hints'])} transcribed")
            for (n, c), ln in zip(body, tip["lines"]):
                out.append((shot, n, c, "".join(s[0] for s in ln)))
            for (n, c), h in zip(hints, tip["hints"]):
                out.append((shot, n, c, h))
    return out


def learn(lines) -> list[Glyph]:
    """Glyphs from labelled lines. First from lines whose empty columns cut them into one piece
    per non-space character; then, reading every line with those, from the placed glyphs of each
    line read with one glyph per transcribed character and its spaces in place, named by the
    transcript. Identical bitmaps of one character are kept once."""
    seen: dict[tuple, Glyph] = {}

    def add(ch, bits):
        key = (ch, bits.shape[1], bits.tobytes())
        if key not in seen:
            seen[key] = Glyph(ch, bits.copy())

    for _, _, cls, text in lines:
        chars = text.replace(" ", "")
        if not chars:
            continue
        ink = cls >= 0
        d = np.diff(np.concatenate(([0], ink.any(0).astype(np.int8), [0])))
        st, en = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
        # A piece more than APART from the rest of the line is art, as in _trim.
        while len(st) > 1 and st[-1] - en[-2] > APART:
            st, en = st[:-1], en[:-1]
        while len(st) > 1 and st[1] - en[0] > APART:
            st, en = st[1:], en[1:]
        if len(st) == len(chars):
            for ch, s, e in zip(chars, st, en):
                add(ch, ink[:, s:e])
    first = list(seen.values())
    for _, names, cls, text in lines:
        if not text:
            continue
        got = _match(cls, names, first)
        read = "".join(s[0] for s in _spans(got))
        chars = text.replace(" ", "")
        # A line read with every glyph placed but some misnamed, as a J whose tail falls below
        # the window reads I: each placed glyph takes the transcript's character.
        if (len(read) == len(text) and len(got) == len(chars)
                and all((a == " ") == (b == " ") for a, b in zip(read, text))):
            for ch, (_, x0, x1, _) in zip(chars, got):
                add(ch, cls[:, x0:x1] >= 0)
    return sorted(seen.values(), key=lambda g: (g.char, g.bits.shape[1], g.bits.tobytes()))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Learn the tooltip glyphs from the sample library.")
    ap.add_argument("samples", type=Path, help="the sample library folder")
    ap.add_argument("--holdout", action="store_true",
                    help="instead, read each screenshot with glyphs learned from the others and "
                         "print the lines read exactly")
    args = ap.parse_args(argv)
    lines = labelled(args.samples)
    if not args.holdout:
        glyphs = learn(lines)
        save_glyphs(glyphs)
        print(f"{len(glyphs)} glyphs written to {GLYPHS}")
        return 0
    exact = total = 0
    for shot in sorted({s for s, *_ in lines}):
        glyphs = learn([ln for ln in lines if ln[0] != shot])
        for _, names, cls, text in (ln for ln in lines if ln[0] == shot):
            if not text:
                continue
            got = "".join(s[0] for s in _spans(_match(cls, names, glyphs)))
            total += 1
            exact += got == text
            if got != text:
                print(f"{shot}: read {got!r}, transcribed {text!r}")
    print(f"{exact} of {total} lines read exactly with glyphs from the other screenshots")
    return 0


if __name__ == "__main__":
    sys.exit(main())
