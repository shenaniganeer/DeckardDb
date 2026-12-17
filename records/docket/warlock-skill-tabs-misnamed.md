# warlock-skill-tabs-misnamed — skills.tab_name names the Warlock's tabs in reverse: page 3 (Sigil: Lethargy, Miasma Bolt), the leftmost tab labelled Chaos on screen, is named Demon, so the store files Warlock skills under the wrong tab name.

- **Status:** open
- **Kind:** defect
- **Tags:** design
- **Impact:** silent
- **Reach:** output
- **Anchor:** a9e18d4 2026-12-17
- **Paths:** src/deckard/skills.py
- **Verify:** uv run python -c "from deckard import skills; import sys; sys.exit(skills.tab_name('war', 3) == 'Chaos')"
- **Expect:** zero

## Observation

samples/panels/skills-warlock-3.png shows the rightmost tab, labelled Demon, lit over Summon Goatman and Demonic Mastery, which skilldesc places on page 1; tab_name(war, 1) gives SkillCategoryWa3, Chaos.

## Cost

TODO: what this breaks or wastes.
