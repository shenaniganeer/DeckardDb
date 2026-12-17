"""The d2data item tables the parser reads, vendored at the pinned commit (records/decisions.md,
"d2data is pinned").

`uv run deckard-tables <d2data checkout>` copies the tables below from a checkout at the pinned
commit and records the commit in `source.json`.
"""

import argparse
import json
import shutil
import subprocess
import sys
from functools import cache
from pathlib import Path

DATA = Path(__file__).parent / "data" / "d2data"
TABLES = ["itemstatcost", "properties", "uniqueitems", "setitems", "sets", "runes",
          "allstrings-eng", "armor", "weapons", "misc", "itemtypes", "skills", "skilldesc",
          "magicprefix", "magicsuffix", "rareprefix", "raresuffix", "gems", "propertygroups",
          "qualityitems", "charstats"]


@cache
def table(name: str) -> dict:
    """A vendored table, as d2data's JSON gives it."""
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))


@cache
def strings() -> dict[str, str]:
    """English game strings by key; allstrings holds the UI and item-mod strings that
    localestrings lacks."""
    return table("allstrings-eng")


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Vendor the d2data tables from a d2data checkout.")
    ap.add_argument("checkout", type=Path)
    args = ap.parse_args(argv)
    commit = subprocess.run(["git", "-C", str(args.checkout), "rev-parse", "HEAD"],
                            capture_output=True, text=True, check=True,
                            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout.strip()
    DATA.mkdir(parents=True, exist_ok=True)
    for name in TABLES:
        shutil.copyfile(args.checkout / "json" / f"{name}.json", DATA / f"{name}.json")
    shutil.copyfile(args.checkout / "LICENSE", DATA / "LICENSE")
    (DATA / "source.json").write_text(
        json.dumps({"repository": "https://github.com/blizzhackers/d2data", "commit": commit},
                   indent=2) + "\n", encoding="utf-8")
    print(f"{len(TABLES)} tables from {commit} written to {DATA}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
