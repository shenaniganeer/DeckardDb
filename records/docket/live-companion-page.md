# live-companion-page — feature: live companion page on the second monitor

- **Status:** open
- **Kind:** feature
- **Tags:** design
- **Impact:** development
- **Reach:** objective
- **Anchor:** ae542e7 2026-12-15
- **Paths:** tools/portal
- **Verify:** python -c "import pathlib,sys; sys.exit(pathlib.Path('tools/portal/live.html').exists())"
- **Expect:** zero

## Observation

The user wants a portal page running on the second monitor beside the game, updating in real time: the item just read, its owned count and verdicts from the other features, and tab progress. It grows out of the Capture page, which already refreshes every 2 s from deckard_status.json and is getting Start and Stop buttons for deckard-capture. A browser page keeps to the no-overlay ruling.

## Cost

TODO: what this breaks or wastes.
