import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


@pytest.fixture(autouse=True)
def temporary_database(tmp_path, monkeypatch):
    """Les tests ne touchent jamais à l'état réel de la démo"""
    monkeypatch.setenv("SMARTEMS_DB", str(tmp_path / "test.db"))
