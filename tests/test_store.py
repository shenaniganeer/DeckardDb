import sqlite3

import pytest

from deckard.store import Place, Store


def _rec(name, base="Ring", rarity="unique", rolls=(), sockets=0, ethereal=False):
    return {"name": name, "base": base, "code": "rin", "rarity": rarity, "ethereal": ethereal,
            "sockets": sockets, "rolls": [{"line": r} for r in rolls], "review": []}


def test_rereading_a_tab_drops_the_item_taken_out(tmp_path):
    state = tmp_path / "deckard_state.md"
    s = Store(tmp_path / "deckard.db", state)
    tab = {"0,0": (_rec("Nagelring", rolls=["+72 to Attack Rating"]), 1),
           "1,0": (_rec("Raven Frost"), 1),
           "2,0": (_rec("Dwarf Star"), 1)}
    s.replace_tab("Acct", "Online SC", "", "stash", "Shared 1", tab)
    assert "Raven Frost" in state.read_text(encoding="utf-8")
    del tab["1,0"]
    s.replace_tab("Acct", "Online SC", "", "stash", "Shared 1", tab)
    text = state.read_text(encoding="utf-8")
    assert "Raven Frost" not in text
    assert "Acct|Online SC||stash|Shared 1|0,0|Nagelring|Ring|unique||+72 to Attack Rating|1" in text
    s.close()


def test_other_tabs_realms_and_accounts_are_untouched(tmp_path):
    s = Store(tmp_path / "deckard.db", tmp_path / "deckard_state.md")
    s.put(Place("Acct", "Offline", "Kiss", "inventory", "", "3,1"), _rec("Gheed's Fortune"))
    s.put(Place("Other", "Online SC", "", "stash", "Shared 1", "0,0"), _rec("Raven Frost"))
    s.replace_tab("Acct", "Online SC", "", "stash", "Runes",
                  {"0,0": (_rec("Ber Rune", "Ber Rune", "normal"), 3)})
    s.replace_tab("Acct", "Online SC", "", "stash", "Shared 1", {})
    text = (tmp_path / "deckard_state.md").read_text(encoding="utf-8")
    assert "Acct|Offline|Kiss|inventory||3,1|Gheed's Fortune" in text
    assert "Acct|Online SC||stash|Runes|0,0|Ber Rune|Ber Rune|normal|||3" in text
    assert "Other|Online SC||stash|Shared 1|0,0|Raven Frost" in text
    s.close()


def test_flags_show_ethereal_and_sockets(tmp_path):
    s = Store(tmp_path / "deckard.db", tmp_path / "deckard_state.md")
    s.put(Place("Acct", "Online SC", "", "stash", "Shared 2", "0,0"),
          _rec("Dusk Shroud", "Dusk Shroud", "normal", sockets=4, ethereal=True))
    assert "|normal|eth 4os||1" in (tmp_path / "deckard_state.md").read_text(encoding="utf-8")
    s.close()


def test_characters_skills_and_mercenaries_are_kept_and_written(tmp_path):
    state = tmp_path / "deckard_state.md"
    s = Store(tmp_path / "deckard.db", state)
    s.put_sheet("Acct", "Online SC", "KEL", "Sorceress", 91)
    s.put_sheet("Acct", "Online SC", "KEL", "Sorceress", 92)
    s.replace_skill_tab("Acct", "Online SC", "KEL", "Cold Spells",
                        {"Frozen Orb": 20, "Ice Bolt": 1, "Frost Nova": 0})
    s.replace_skill_tab("Acct", "Online SC", "KEL", "Cold Spells", {"Frozen Orb": 20, "Ice Bolt": 0})
    s.put_mercenary("Acct", "Online SC", "KEL", "Aiden", "Desert Mercenary", 88)
    s.put(Place("Acct", "Online SC", "KEL", "mercenary", "", "helm"), _rec("Andariel's Visage"))
    assert s.sheets() == {("Acct", "Online SC", "KEL"): ("Sorceress", 92)}
    assert s.skills() == {("Acct", "Online SC", "KEL"): {"Frozen Orb": ("Cold Spells", 20)}}
    assert s.mercenaries() == {("Acct", "Online SC", "KEL"): ("Aiden", "Desert Mercenary", 88)}
    text = state.read_text(encoding="utf-8")
    assert "Acct|Online SC|KEL|Sorceress|92" in text
    assert "Acct|Online SC|KEL|Cold Spells|Frozen Orb|20" in text and "Ice Bolt" not in text
    assert "Acct|Online SC|KEL|Aiden|Desert Mercenary|88" in text
    assert "Acct|Online SC|KEL|mercenary||helm|Andariel's Visage" in text
    s.close()


def test_the_first_skill_table_of_hard_points_is_replaced(tmp_path):
    con = sqlite3.connect(tmp_path / "deckard.db")
    con.execute("CREATE TABLE skill (account, realm, character, tab, skill, hard)")
    con.close()
    s = Store(tmp_path / "deckard.db", tmp_path / "deckard_state.md")
    s.replace_skill_tab("Acct", "Online SC", "KEL", "Curses", {"Amplify Damage": 14})
    assert s.skills() == {("Acct", "Online SC", "KEL"): {"Amplify Damage": ("Curses", 14)}}
    s.close()


def test_a_store_without_accounts_is_refused(tmp_path):
    con = sqlite3.connect(tmp_path / "deckard.db")
    con.execute("CREATE TABLE item (realm TEXT, character TEXT)")
    con.close()
    with pytest.raises(RuntimeError, match="account"):
        Store(tmp_path / "deckard.db", tmp_path / "deckard_state.md")
