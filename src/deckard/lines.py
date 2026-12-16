"""Matches a tooltip line's text to the game string that produced it (method: docs/tooltip.md,
"Matching lines to game strings").

A game string with placeholders (%d, %i, %+d, %s, %0) becomes a pattern; a string without them
matches the whole line, or the line less one number before or after it.
"""

import re
from dataclasses import dataclass, field
from functools import cache

from deckard import tables

_PLACE = re.compile(r"%%|%\+?[dis]|%\d")
_COLOUR = re.compile(r"(?:ÿ|�)c.")      # game colour codes inside a string
_NUM = r"([+-]?\d+)"
_NUM_FORMS = ("{n}%? {s}", "{s} {n}%?")    # a plain string's number before or after it
MIN_LETTERS = 2     # a pattern needs this many literal letters; "%s" alone matches anything
PLAIN_MIN = 4       # literal letters a plain string needs before it takes a number


@dataclass(frozen=True)
class Match:
    key: str                    # game string key
    numbers: tuple[int, ...]
    texts: tuple[str, ...]      # what %s or %0-%9 placeholders matched, in order
    prefix: str | None = None   # gem or rune slot key ("Helms:") the line starts with
    only: str | None = None     # class-only key ("(Barbarian Only)") the line ends with
    per_level: bool = False     # the line ends "(Based on Character Level)"


def _norm(s: str) -> str:
    return " ".join(_COLOUR.sub("", s).split()).lower()


def _pattern(fmt: str) -> tuple[str, int] | None:
    """Regex for a format string and its literal letter count, or None for a plain string."""
    parts, at, places = [], 0, 0
    for m in _PLACE.finditer(fmt):
        parts.append(re.escape(fmt[at:m.start()]))
        tok = m.group()
        if tok == "%%":
            parts.append("%")
        else:
            places += 1
            parts.append(_NUM if tok[-1] in "di" else "(.+?)")
        at = m.end()
    if not places:
        return None
    parts.append(re.escape(fmt[at:]))
    literal = _PLACE.sub("", fmt)
    return "".join(parts).replace(r"\ ", " "), sum(c.isalpha() for c in literal)


@cache
def _index():
    """(plain strings by normalized text, [(compiled pattern, key, letters)] longest first)."""
    plain: dict[str, list[str]] = {}
    pats = []
    for key, raw in tables.strings().items():
        s = _norm(raw)
        if not s or "\n" in raw:
            continue
        p = _pattern(s)
        if p is None:
            plain.setdefault(s, []).append(key)
            if sum(c.isalpha() for c in s) >= PLAIN_MIN:
                for form in _NUM_FORMS:
                    body = form.format(n=_NUM, s=re.escape(s).replace(r"\ ", " "))
                    pats.append((re.compile("^" + body + "$"), key, sum(c.isalpha() for c in s)))
        elif p[1] >= MIN_LETTERS:
            pats.append((re.compile("^" + p[0] + "$"), key, p[1]))
    # More literal letters first; at a tie, fewer text placeholders.
    pats.sort(key=lambda x: (-x[2], x[0].pattern.count("(.+?)")))
    return plain, pats


@cache
def _affixes():
    """Gem and rune slot prefixes ("helms:") and class-only suffixes ("(barbarian only)")."""
    S = tables.strings()
    pre = {_norm(S[k]): k for k in ("GemXp1", "GemXp2", "GemXp3", "GemXp4")}
    only = {_norm(v): k for k, v in S.items() if re.fullmatch(r"\((\w+) Only\)", v)}
    return pre, only


def match(text: str) -> list[Match]:
    """Every game string that explains the line, best first: a whole-line string, then patterns
    with more literal letters. Empty when none does."""
    s = _norm(text)
    pre, only = _affixes()
    prefix = suffix = None
    for p, k in pre.items():
        if s.startswith(p + " "):
            prefix, s = k, s[len(p) + 1:]
            break
    for o, k in only.items():
        if s.endswith(" " + o) and s != o:
            suffix, s = k, s[:-len(o) - 1]
            break
    lvl = _norm(tables.strings()["increaseswithplaylevelX"])
    per_level = s.endswith(" " + lvl)
    if per_level:
        s = s[:-len(lvl) - 1]
    plain, pats = _index()
    out = [Match(k, (), (), prefix, suffix, per_level) for k in plain.get(s, ())]
    for rx, key, _ in pats:
        m = rx.match(s)
        if m:
            nums = tuple(int(g) for g in m.groups() if g is not None and re.fullmatch(r"[+-]?\d+", g))
            texts = tuple(g for g in m.groups() if g is not None and not re.fullmatch(r"[+-]?\d+", g))
            out.append(Match(key, nums, texts, prefix, suffix, per_level))
    if suffix:
        # ItemModifierClassSkill's second %s is the class-only suffix stripped above, so its
        # skill name is the whole of what ItemModifierNonClassSkill's one %s matched.
        out = [m for m in out if m.key != "ItemModifierClassSkill"]
        out += [Match("ItemModifierClassSkill", m.numbers, m.texts, prefix, suffix, per_level)
                for m in out if m.key == "ItemModifierNonClassSkill"]
    return out
