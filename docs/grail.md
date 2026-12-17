# The grail

`src/deckard/grail.py` marks each unique, set item and runeword on the grail list as found while
some character or shared tab of the account and realm set on the Capture page holds it
([records/decisions.md](../records/decisions.md), "The grail counts an item while the account
holds it"). `uv run deckard-grail` prints each kind's found and total, then the names still
missing. The Grail box on the portal's Capture page (`tools/portal/grail.html`) shows the same
through the `/api/grail` route, which runs `deckard.grail` inside the portal: it and what it
imports use only the standard library. The box counts again whenever the capture status shows a
new read, account or realm.

An item is matched by its record's rarity (unique, set, runeword) and its name, ignoring case and
spacing. An unidentified unique or set item whose base has more than one entry has no name, so
it is counted as unnamed rather than credited. A held item whose name the list leaves out is
reported under "held but not on the list".

## The list: `src/deckard/data/grail.toml`

The list says which items the grail counts. It is written by hand or by an agent; the code only
checks it. The file holds exactly three keys, each a list of display names:

```toml
uniques = ["Harlequin Crest", "The Stone of Jordan"]
sets = ["Tal Rasha's Horadric Crest"]
runewords = ["Insight", "Enigma"]
```

- A name is the item's display name as the item tables give it: the `name` column of
  `uv run deckard-grail --candidates`, under the same `kind`. Any other name fails the load.
- Each name appears once. Items that share a display name (the Rainbow Facet variants) are one
  entry.
- A unique whose `base` column is empty has no base item in the vendored tables and fails the
  load: it waits for the d2data pin to move.
- A `#` line is a comment; list order is free, because the grail groups entries itself.

### The candidates file

`uv run deckard-grail --candidates > grail-candidates.tsv` writes one tab-separated line per
display name:

| Column | Holds |
|---|---|
| `kind` | `uniques`, `sets` or `runewords`: the list key the name belongs under |
| `name` | the display name to copy into the list |
| `base` | the base item's name; empty for a runeword, and for a unique the tables give no base |
| `group` | where the grail shows it: a unique's base type, a set item's set |
| `drop_flag` | `1` when the tables flag a row of the name a normal drop (`spawnable`, or `complete` for a runeword) |
| `versions` | the tables' `version` of its rows: `0` classic, `100` the expansion and D2R additions |

### Brief for an agent writing the list

Give the agent this section, the format above and the candidates file, with the user's rule for
what belongs on the grail. The agent writes `grail.toml` choosing only names from the candidates
file under their own `kind`, and lists the names it left out with the reason for each. The list is
checked with `uv run deckard-grail`, which fails on any name the tables do not hold.
