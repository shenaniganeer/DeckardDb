import subprocess
from pathlib import Path

import pytest


@pytest.fixture(scope="session")
def samples() -> Path:
    """The git-ignored sample library in the main checkout (records/decisions.md), found from any
    job checkout through the shared git directory."""
    common = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
                            capture_output=True, text=True, check=True,
                            creationflags=subprocess.CREATE_NO_WINDOW).stdout.strip()
    path = Path(common).parent / "samples"
    if not (path / "screens").is_dir():
        pytest.fail(f"sample library missing: {path / 'screens'}")
    return path
