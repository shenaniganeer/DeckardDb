import json

from deckard import skills, tables


def test_the_class_table_is_vendored_at_the_pinned_commit():
    source = json.loads((tables.DATA / "source.json").read_text(encoding="utf-8"))
    assert source["commit"] == "51e7826e67515f4a84583ebaa882339aeeb99758"
    rows = tables.table("charstats")
    assert set(skills.codes()) <= rows.keys()
    for cls in skills.codes():
        row = rows[cls]
        assert all(isinstance(row[k], int) for k in (
            "str", "dex", "int", "vit", "stamina", "hpadd", "ToHitFactor", "LifePerLevel",
            "ManaPerLevel", "StaminaPerLevel", "LifePerVitality", "StaminaPerVitality",
            "ManaPerMagic", "StatPerLevel")), cls
    assert rows["Necromancer"]["vit"] == 15 and rows["Necromancer"]["hpadd"] == 30
