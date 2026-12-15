# DeckardDb first version

Status: project scaffold and the sample capture tool (`src/deckard/snap.py`) built. Rulings:
[records/decisions.md](../decisions.md).

A Windows Python app that reads D2R panels from the screen while armed, keeps the account's items
and characters, and answers game questions through Gemini on a portal page.

## Design

- **Runtime.** Python 3.11 or later, managed by `uv`; one process started by the user, which exits on quit.
  Packages: `mss` (capture), `pynput` (toggle key, listen only), `winrt` Windows OCR bindings,
  `google-genai` (chat). Nothing else runs in the background.
- **Capture loop.** While armed: sample anchor pixels of each panel per tick; on an open, still
  panel grab the frame, crop the tooltip box, OCR it. Layout anchors are per resolution and UI
  scale, in a data file. Every grab is the D2R window's client area only, located through the
  Win32 window API (`src/deckard/window.py`); the user runs two monitors.
- **Parser.** OCR lines plus text colour → item record (name, base, rarity, eth, sockets, variable
  rolls). Fixed stats of uniques, sets and runewords come from the reference tables and are not
  stored. A line matching no table entry goes to a review list with its screenshot.
- **Store.** SQLite is the source of truth (realm, character, container, tab, cell, item,
  quantity). The stash has Gems, Materials and Runes tabs whose cells hold stacks with a count.
  `deckard_state.md` is generated from it: pipe-delimited lines in D2R shorthand, the context the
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
  A tooltip crop as WebP quality 90 is about a fifth of its PNG size and OCRs as well.
- Blocked part: the character sheet sample waits on the user's throwaway character.

### 2. Choose the reference item tables
Status: done

- Ruled: blizzhackers/d2data at a pinned commit (`records/decisions.md`).
- Known: Windows OCR reads a tooltip once pixels below a brightness cut are blanked (the tooltip is
  semi-transparent and HUD text shows through); residual errors are the font's "o" and split "m",
  fixed by matching stat wording, and digits, which the parser checks against each stat's range.

### 3. Scaffold the project and its test gate
Status: done

- Intent: `uv` project with `pytest`, declared as `[closeout] gates` in `turbine.toml`.
- Check: `uv run pytest` exits 0.

### 4. Tooltip locator and parser
Status: open

- Built: `src/deckard/tooltip.py` finds a tooltip by its one-pixel grey frame and the divider above
  the click hints; it finds all 33 framed tooltips in the samples, about 120 ms per frame.
- Open: the game draws the frame and the click hints inconsistently and independently of each
  other (the same item can show either way; one ethereal item never shows a frame). Frameless
  tooltips (3 of 36 samples: shot-20, shot-21, shot-33) are not found. Next method to try: a
  long straight edge along which inside pixels are a constant fraction of outside pixels (the
  tooltip's own darkening), measured on the framed samples; the frame stays the fast first check.
- Intent: OCR lines and colour to an item record; unmatched lines go to the review list.
- Check: the locator's box holds every tooltip line on all tooltip screenshots; `uv run pytest
  tests/test_parser.py` passes on every sample tooltip.

### 5. Panel detection and the armed capture loop
Status: blocked by step 1

- Intent: the toggle key arms the loop; anchor pixels detect each panel; a still panel triggers
  one grab.
- Check: panel detection names the right panel on every fixture screenshot and none on a combat
  screenshot.

### 6. Store, stash tab completeness and the generated state file
Status: open

- Intent: items keyed by realm, character, container, tab and cell; a fully read tab replaces its
  stored items; the state file is regenerated on each change.
- Check: a test reads a tab, removes one item, rereads it, and the item is gone from the state file.

### 7. Character sheet and realm
Status: blocked by step 1

- Intent: the character sheet sets the active character; the user sets the realm in the app.
- Check: the character-sheet fixture parses to its name, class and level.

### 8. Gemini chat page in the portal
Status: open

- Intent: topic module and entry script per `turbine run help extend-portal`; a POST route sends
  the question with the state file to Gemini.
- Check: the page answers a question about a fixture state file with the key from `.env`.

## Next version

Skill trees (hard points per tab, then +skills from tooltips) and the mercenary screen.
