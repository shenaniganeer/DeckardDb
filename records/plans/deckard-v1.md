# DeckardDb first version

Status: project scaffold and the sample capture tool (`src/deckard/snap.py`) built. Rulings:
[records/decisions.md](../decisions.md).

A Windows Python app that reads D2R panels from the screen while armed, keeps the account's items
and characters, and answers game questions through Gemini on a portal page.

## Design

- **Runtime.** Python 3.11 or later, managed by `uv`; one process started by the user, which exits on quit.
  Packages: `mss` (capture), `pynput` (toggle key, listen only), `google-genai` (chat). Nothing else runs in the background.
- **Capture loop.** While armed: sample anchor pixels of each panel per tick; on an open, still
  panel grab the frame, crop the tooltip box, read it. Layout anchors are per resolution and UI
  scale, in a data file. Every grab is the D2R window's client area only, located through the
  Win32 window API (`src/deckard/window.py`); the user runs two monitors.
- **Parser.** Coloured lines → item record (name, base, rarity, eth, sockets, variable
  rolls). Fixed stats of uniques, sets and runewords come from the reference tables and are not
  stored. A line matching no table entry goes to a review list with its screenshot.
- **Store.** SQLite is the source of truth (realm, character, container, tab, cell, item,
  quantity). The stash has Gems, Materials and Runes tabs whose cells hold stacks with a count.
  `deckard_state.md` is generated from it: pipe-delimited lines in the game's wording, the context the
  chat sends; never edited in place.
- **Identity.** An item is the same item when its parsed text, realm, container and cell match.
- **Chat.** A portal topic page posts to a server route that sends the question,
  `deckard_state.md` and a D2R system prompt to Gemini. The key lives in `.env`, read only by the
  server.

## Steps

### 1. Build the local sample library
Status: open

- Intent: `samples/` in the main checkout (git-ignored; tests in a job checkout find it beside the
  common git dir) holds tooltip and panel regions cut from the user's 42 screenshots, each with its
  expected parse checked by the user. Crops come from the tooltip locator of step 4, not by hand.
- Check: every sample image has an expected-parse file beside it.
- Known: an `mss` grab of the user's D2R window at 2560x1440 returns the game image, not black.
  A tooltip crop as WebP quality 90 is about a fifth of its PNG size.
- Blocked part: the character sheet sample waits on the user's throwaway character.

### 2. Choose the reference item tables
Status: done

- Ruled: blizzhackers/d2data at a pinned commit (`records/decisions.md`), vendored by
  `src/deckard/tables.py`.

### 3. Scaffold the project and its test gate
Status: done

- Intent: `uv` project with `pytest`, declared as `[closeout] gates` in `turbine.toml`.
- Check: `uv run pytest` exits 0.

### 4. Tooltip locator and parser
Status: done

- Built: `src/deckard/tooltip.py` finds a tooltip by its one-pixel grey frame and the divider above
  the click hints (about 120 ms per frame), then finds frameless tooltips by their darkening
  (about 1 s per frame). Every tooltip in `samples/expected/tooltips.json`, framed and frameless,
  is found, with no false box; method in `docs/tooltip.md`.
- Built: `src/deckard/parser.py` reads a tooltip into coloured lines and hints by matching glyphs
  learned from the checked transcripts (about 60 ms per line); method in `docs/tooltip.md`.
- Built: `src/deckard/lines.py` matches each line to its game string, and `src/deckard/item.py`
  identifies the item and builds its record, checking unique, set, runeword and superior rolls
  against the d2data ranges; method in `docs/tooltip.md`. Speeding the frameless pass is a docket
  feature.
- Check: `uv run pytest tests/test_parser.py tests/test_item.py` passes on every sample tooltip.

### 5. Panel detection and the armed capture loop
Status: open

- Built: `src/deckard/panels.py` names the stash with its tab and shared page, the character
  sheet, the Horadric Cube and the inventory; `tests/test_panels.py` passes on every sample
  screen; method in `docs/panels.md`.
- Built: `src/deckard/capture.py` (`deckard-capture`) places the hovered item by its green cell
  tint, stores a grid tab once every occupied cell is read, takes the character from the sheet
  and the realm from the portal's Capture page; `src/deckard/counts.py` reads the Gems,
  Materials and Runes tabs from their slots and printed counts. `tests/test_capture.py` places
  every hovered sample item; method in `docs/capture.md`.
- Built: every slot of the three tabs is named; `tests/test_counts.py` learns the digit templates
  from the user-checked `samples/expected/counts.json` and reads every count back. The portal's
  Capture page starts and stops the loop.
- Ahead: the user runs the loop against the live game from the Capture page.
- Intent: the toggle key arms the loop; anchor pixels detect each panel; a still panel triggers
  one grab.
- Check: panel detection names the right panel on every fixture screenshot and none on a combat
  screenshot.

### 6. Store, stash tab completeness and the generated state file
Status: done

- Built: `src/deckard/store.py`; the state file writes each item's name, base, rarity, flags
  (eth, sockets) and roll lines. Tracking which occupied cells of a tab have been read belongs to
  the capture loop of step 5.
- Intent: items keyed by realm, character, container, tab and cell; a fully read tab replaces its
  stored items; the state file is regenerated on each change.
- Check: a test reads a tab, removes one item, rereads it, and the item is gone from the state file.

### 7. Character sheet and realm
Status: done

- Built: `src/deckard/sheet.py` reads name, level and class with Windows' built-in OCR;
  `tests/test_sheet.py` passes on every character-sheet sample. Setting the active character from
  it, and the realm the user sets, belong to the capture loop of step 5.
- Intent: the character sheet sets the active character; the user sets the realm in the app.
- Check: the character-sheet fixture parses to its name, class and level.

### 8. Gemini chat page in the portal
Status: done

- Built: the Chat page (`tools/portal/topics.py`, `tools/portal/chat.html`) and its route
  (`tools/portal/serve.py`) run `deckard-ask` (`src/deckard/chat.py`) with the key from `.env`;
  the model setting is in `settings.toml`, the system prompt in
  `src/deckard/data/chat_prompt.md`. Checked with the user's key: Gemini 3.8 Flash answered a
  question about a state file of 17 sample items correctly.

- Intent: topic module and entry script per `turbine run help extend-portal`; a POST route sends
  the question with the state file to Gemini.
- Check: the page answers a question about a fixture state file with the key from `.env`.

## Next version

Skill trees (hard points per tab, then +skills from tooltips) and the mercenary screen.
