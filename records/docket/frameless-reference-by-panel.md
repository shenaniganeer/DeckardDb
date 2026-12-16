# frameless-reference-by-panel — The frameless tooltip pass picks its empty-panel screenshot by best overall match, so a Horadric Cube screenshot among the references wins for some shared stash frames and yields false tooltip boxes; it should pick the reference by the panels deckard.panels detects.

- **Status:** open
- **Kind:** defect
- **Tags:** design
- **Impact:** latent
- **Reach:** objective
- **Anchor:** 0daed1b 2026-12-15
- **Paths:** src/deckard/tooltip.py,src/deckard/panels.py
- **Verify:** uv run python -c "import subprocess,sys,numpy as np;from pathlib import Path;from PIL import Image;from deckard import tooltip as t;s=Path(subprocess.run([\"git\",\"rev-parse\",\"--path-format=absolute\",\"--git-common-dir\"],capture_output=True,text=True).stdout.strip()).parent/\"samples\";r=t.load_references(s/\"references\");r[\"cube\"]=t._brightness(np.asarray(Image.open(s/\"panels\"/\"cube.png\").convert(\"RGB\")));sys.exit(0 if len(t.find(np.asarray(Image.open(s/\"screens\"/\"shot-18.png\").convert(\"RGB\")),r))>1 else 1)"
- **Expect:** zero

## Observation

With samples/panels/cube.png added to the references, tooltip.find reports extra boxes on shot-18 to shot-21 (shared stash page 3). The cube screenshot is kept out of samples/references until this is fixed.

## Cost

TODO: what this breaks or wastes.
