"""Exits 0 while the frameless tooltip pass averages over 0.5 s per sample screenshot (docket:
frameless-tooltip-pass-speed)."""

import subprocess
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

from deckard import tooltip

LIMIT_S = 0.5

common = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
                        capture_output=True, text=True, check=True,
                        creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.strip()
samples = Path(common).parent / "samples"
refs = tooltip.load_references(samples / "references")
frames = [np.asarray(Image.open(p).convert("RGB")) for p in sorted((samples / "screens").glob("*.png"))]
start = time.perf_counter()
for rgb in frames:
    tooltip._frameless(rgb, refs)
mean = (time.perf_counter() - start) / len(frames)
print(f"frameless pass: {mean:.2f} s per frame over {len(frames)} screenshots")
sys.exit(0 if mean > LIMIT_S else 1)
