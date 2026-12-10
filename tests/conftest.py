import os
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
os.environ.setdefault("SAATHI_DB", str(Path(tempfile.mkdtemp()) / "test.db"))

import pytest

from app.data.loader import load_repo


@pytest.fixture(scope="session")
def repo():
    return load_repo()
