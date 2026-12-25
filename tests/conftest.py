import shutil
import sys
from pathlib import Path

import pytest

SAMPLE_APP = Path(__file__).parent.parent / "sample_apps/shop"
# The development environment has FastAPI, so it stands in for the project's own .venv.
PYTHON = Path(sys.executable)


@pytest.fixture
def scratch(tmp_path):
    folder = tmp_path / "scratch"
    folder.mkdir()
    return folder


@pytest.fixture
def sample(tmp_path):
    """A private copy of the sample app in a folder with a space and non-English letters."""
    root = tmp_path / "नमूना app"
    shutil.copytree(SAMPLE_APP, root, ignore=shutil.ignore_patterns("__pycache__", ".*"))
    return root


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    """Keep every lab of a test inside its temporary folder."""
    folder = tmp_path / "patchlab home"
    monkeypatch.setenv("PATCHLAB_HOME", str(folder))
    return folder
