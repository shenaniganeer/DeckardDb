import pytest

from deckard import grail

A, R = "Acct", "Online SC"


def _rec(name, rarity):
    return {"name": name, "base": "x", "code": "x", "rarity": rarity, "ethereal": False,
            "sockets": 0, "rolls": [], "review": []}


def _list(tmp_path, text):
    path = tmp_path / "grail.toml"
    path.write_text(text, encoding="utf-8")
    return path


LIST = ('uniques = ["Harlequin Crest", "The Stone of Jordan"]\n'
        'sets = ["Tal Rasha\'s Horadric Crest"]\n'
        'runewords = ["Insight", "Enigma"]\n')


def test_held_items_of_the_account_and_realm_are_found_and_others_are_not(tmp_path):
    lists = grail.load(_list(tmp_path, LIST))
    tabs = {
        (A, R, "Sorc", "inventory", ""): {"0,0": (_rec("Harlequin Crest", "unique"), 1),
                                          "2,0": (_rec("", "unique"), 1),
                                          "4,0": (_rec("Nagelring", "unique"), 1)},
        (A, R, "", "stash", "shared1"): {"0,0": (_rec("Insight", "runeword"), 1)},
        (A, "Offline", "Sorc", "stash", "personal"):
            {"0,0": (_rec("Tal Rasha's Horadric Crest", "set"), 1)},
    }
    g = grail.grail(tabs, A, R, lists)
    u = g["uniques"]
    assert (u["found"], u["total"], u["unnamed"], u["off_list"]) == (1, 2, 1, ["Nagelring"])
    assert u["entries"][0]["held"] == [["Sorc", "inventory", "", "0,0"]]
    assert u["entries"][0]["group"] == "Helm"
    assert (g["sets"]["found"], g["sets"]["entries"][0]["group"]) == (0, "Tal Rasha's Wrappings")
    assert g["runewords"]["found"] == 1


@pytest.mark.parametrize("text, message", [
    ('uniques = ["No Such Thing"]\nsets = []\nrunewords = []\n', "lack"),
    ('uniques = ["Harlequin Crest", "harlequin crest"]\nsets = []\nrunewords = []\n', "twice"),
    ('uniques = []\nsets = []\n', "must be a list"),
    ('uniques = []\nsets = []\nrunewords = []\ncharms = []\n', "unknown keys"),
    ('uniques = ["Gore Ripper"]\nsets = []\nrunewords = []\n', "no base item"),
])
def test_a_list_the_tables_do_not_support_raises(tmp_path, text, message):
    with pytest.raises(ValueError, match=message):
        grail.load(_list(tmp_path, text))


def test_a_missing_list_names_the_format_doc(tmp_path):
    with pytest.raises(SystemExit, match="docs/grail.md"):
        grail.load(tmp_path / "grail.toml")
