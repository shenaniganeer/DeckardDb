# stat-search-page — feature: search the account's items by stat

- **Status:** open
- **Kind:** feature
- **Tags:** design
- **Impact:** development
- **Reach:** output
- **Anchor:** ae542e7 2026-12-15
- **Paths:** tools/portal
- **Verify:** python -c "import pathlib,sys; sys.exit(pathlib.Path('tools/portal/search.html').exists())"
- **Expect:** zero

## Observation

A portal page filtering every stored item by stat, base, rarity, character or tab (for example every item with Faster Cast Rate), without asking the chat.

## Cost

TODO: what this breaks or wastes.
