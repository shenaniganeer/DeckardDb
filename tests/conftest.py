import json
import os
import subprocess

# A parallel worker (pytest -n) does its matrix work on one thread, so the gate's workers bound
# the cores the suite takes; numpy reads these before it is first imported.
if "PYTEST_XDIST_WORKER" in os.environ:
    for var in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[var] = "1"
from functools import cache
from pathlib import Path

import pytest


@cache
def _samples() -> Path:
    common = subprocess.run(["git", "rev-parse", "--path-format=absolute", "--git-common-dir"],
                            capture_output=True, text=True, check=True,
                            creationflags=subprocess.CREATE_NO_WINDOW).stdout.strip()
    return Path(common).parent / "samples"


@pytest.fixture(scope="session")
def samples() -> Path:
    """The git-ignored sample library in the main checkout (records/decisions.md), found from any
    job checkout through the shared git directory."""
    path = _samples()
    if not (path / "screens").is_dir():
        pytest.fail(f"sample library missing: {path / 'screens'}")
    return path


def pytest_generate_tests(metafunc):
    """A test taking `shot` runs once per screen in samples/expected/tooltips.json, so parallel
    workers (pytest -n) share the screens out."""
    if "shot" in metafunc.fixturenames:
        expected = _samples() / "expected" / "tooltips.json"
        metafunc.parametrize("shot", sorted(json.loads(expected.read_text(encoding="utf-8"))))
