from __future__ import annotations

import sys
from pathlib import Path

import pytest

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

from bundle_factory import make_bundle  # noqa: E402


@pytest.fixture
def bundle_dir(tmp_path):
    """A complete, verified bundle on GraithTest/Line-v0 with a receipt."""
    return make_bundle(tmp_path / "line-walker")
