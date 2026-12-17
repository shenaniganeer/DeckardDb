import numpy as np
import pytest
from PIL import Image

from deckard import panels

# What each sample screen shows, checked by eye: left panel and stash tab, shared stash page where
# its label is uncovered, right panel. shot-42 has no panel open.
STASH = {"gems": "01 02 03 26 27 28", "runes": "29 30 31", "personal": "33 34 36 40 45 49 50 52 53 54 55 56 57",
         "materials": "51",
         "shared": "04 05 06 07 08 09 10 11 12 13 14 15 16 17 18 19 20 21 22 23 24 25 32 41 46 47 48"}
PAGE = {1: "07 08 09 10 11 12 13 15 16 17 22 23 24 32 41 46 47", 3: "06 18 19 20 21"}
CHARACTER = "37 38"
INVENTORY_ONLY = "35 39 43 44"


def _expected() -> dict[str, panels.Panels]:
    out = {}
    for tab, shots in STASH.items():
        for n in shots.split():
            page = next((p for p, s in PAGE.items() if n in s.split()), None)
            out[n] = panels.Panels("stash", "inventory", tab, page)
    out |= {n: panels.Panels("character") for n in CHARACTER.split()}
    out |= {n: panels.Panels(right="inventory") for n in INVENTORY_ONLY.split()}
    out["42"] = panels.Panels()
    return out


def _rgb(path):
    return np.asarray(Image.open(path).convert("RGB"))


def test_names_every_sample_screen(samples):
    expected = _expected()
    assert len(expected) == len(list((samples / "screens").glob("shot-*.png")))
    anchors = panels.load()
    wrong = {n: got for n, want in expected.items()
             if (got := panels.detect(_rgb(samples / "screens" / f"shot-{n}.png"), anchors)) != want}
    assert not wrong, wrong


def test_names_every_reference(samples):
    anchors = panels.load()
    for path in (samples / "references").glob("*.png"):
        got = panels.detect(_rgb(path), anchors)
        name = path.stem
        if name.startswith("stash-"):
            tab = name.removeprefix("stash-")
            assert got == panels.Panels("stash", "inventory", tab, 2 if tab == "shared" else None)
        else:
            assert got == panels.Panels(**{"character": {"left": "character"},
                                           "character-advanced": {"left": "character"},
                                           "inventory": {"right": "inventory"},
                                           "mercenary-empty": {"left": "mercenary",
                                                               "right": "inventory"},
                                           "cube": {"left": "cube", "right": "inventory"}}[name]), name


def test_reads_every_shared_page(samples):
    anchors = panels.load()
    for n in (4, 5):
        got = panels.detect(_rgb(samples / "panels" / f"shared-{n}.png"), anchors)
        assert got == panels.Panels("stash", "inventory", "shared", n)


def test_names_the_cube(samples):
    got = panels.detect(_rgb(samples / "panels" / "cube.png"), panels.load())
    assert got == panels.Panels("cube", "inventory")


def test_names_the_character_selection_screen(samples):
    got = panels.detect(_rgb(samples / "panels" / "menu.png"), panels.load())
    assert got == panels.Panels(menu=True)


def test_names_the_skill_tree_tab_and_the_mercenary_screen(samples):
    anchors = panels.load()
    expected = {"skills-summoning": panels.Panels(right="skills", skill_tab=0),
                "skills-poison-and-bone": panels.Panels(right="skills", skill_tab=1),
                "skills-curses": panels.Panels(right="skills", skill_tab=2),
                "mercenary": panels.Panels("mercenary", "skills", skill_tab=2),
                "mercenary-hover": panels.Panels("mercenary", "skills", skill_tab=2),
                "mercenary-empty": panels.Panels("mercenary", "inventory")}
    got = {n: panels.detect(_rgb(samples / "panels" / f"{n}.png"), anchors) for n in expected}
    assert got == expected


def test_anchors_rebuild_from_the_samples(samples):
    """The committed anchors are what `deckard-panels build` cuts from the sample library."""
    refs = {p.stem: _rgb(p) for p in (samples / "references").glob("*.png")}
    for name in ["cube", "menu", *panels.SKILL_REFS, "mercenary", "mercenary-empty"]:
        refs[name] = _rgb(samples / "panels" / f"{name}.png")
    refs["none-0"] = _rgb(samples / "screens" / "shot-42.png")
    pages = {1: _rgb(samples / "screens" / "shot-07.png"), 2: refs["stash-shared"],
             3: _rgb(samples / "screens" / "shot-06.png"),
             4: _rgb(samples / "panels" / "shared-4.png"),
             5: _rgb(samples / "panels" / "shared-5.png")}
    built, saved = panels.build(refs, pages), panels.load()
    assert list(built.variants) == list(saved.variants)
    for v in built.variants:
        for a, b in zip(built.variants[v], saved.variants[v]):
            assert np.array_equal(a, b), v
    assert sorted(built.pages) == sorted(saved.pages)
    for n in built.pages:
        assert np.array_equal(built.pages[n], saved.pages[n])


def test_frame_size_must_match_anchors():
    with pytest.raises(ValueError, match="1920x1080"):
        panels.detect(np.zeros((1080, 1920, 3), np.uint8), panels.load())
