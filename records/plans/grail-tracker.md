# Plan: grail tracker of uniques, sets and runewords found

Docket entry: grail-tracker. The grail counts an item while the account holds it
(records/decisions.md, "The grail counts an item while the account holds it"). The list of what
the grail counts is the user's, written to the format in docs/grail.md.

## Phases

### 1. The grail from the store

- **Status:** done
- **Intent:** `deckard.grail.grail` marks each name of `data/grail.toml` held from
  `Store.tabs()`; `deckard.grail.load` checks the list against the item tables;
  `deckard-grail --candidates` prints the names a list may hold.
- **Check:** `uv run pytest tests/test_grail.py` passes.

### 2. The grail box on the Capture page

- **Status:** done
- **Intent:** a Grail box on the Capture page shows each kind's found and total, uniques grouped
  by base type, set items by set, held entries with where they are and missing ones dimmed, with
  a toggle to show only the missing; the unnamed count and the held items off the list show
  beside. The box's data comes from a `/api/grail` route computed in process, and a missing or
  failing list shows the load's message.
- **Files:** tools/portal/capture.html, tools/portal/serve.py.
- **Check:** with the portal running, a POST to `/api/grail` answers JSON holding the three kinds
  for the live store once `data/grail.toml` exists, and the load's error before.

### 3. The list, and close

- **Status:** blocked by the user's grail list
- **Intent:** the user's `data/grail.toml` is committed; the user judges the box against their
  account; the plan is deleted and the entry closed.
- **Check:** `uv run deckard-grail` exits 0, and
  `turbine run docket.cli sweep --id grail-tracker --confirm` reads GONE.
