# jewellery-keep-rules — feature: keep-or-drop verdict for rare and crafted rings, amulets and jewels from a rule file

- **Status:** open
- **Kind:** feature
- **Tags:** design
- **Impact:** development
- **Reach:** objective
- **Anchor:** 8c49633 2026-12-15
- **Paths:** src/deckard
- **Verify:** python -c "import pathlib,sys; sys.exit(pathlib.Path('src/deckard/data/jewellery_rules.toml').exists())"
- **Expect:** zero

## Observation

Rare jewellery is hard to judge by eye: one ring with FCR, two resistances and strength is a keeper, another with three middling stats is not. The verdict comes from a rule file the user owns, in a documented format an outside AI can write: per item type (ring, amulet, jewel, and later circlet), rules naming the stats as the item record holds them (the d2data stat names the parser already resolves), the least value each needs, and a verdict with its reason (keep for which build, or drop). A rule might be all-of (FCR 10 and two resistances of 15 or more), any-n-of (three of: life, mana, resist all, +skills), or a weighted score with a keep threshold. The app checks the file on load, refusing a stat name it does not know or a value no roll can reach (d2data magicprefix and magicsuffix give each affix's range), and shows which rule matched beside each item read. Self-found play means use to the user's own characters (decisions: the player does not trade); slot-upgrade-judgement and good-base-keep-or-drop are its neighbours.

## Cost

TODO: what this breaks or wastes.
