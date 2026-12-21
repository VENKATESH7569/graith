"""Every bundle in skills/ must verify (hashes, receipts, rules, card)."""

from __future__ import annotations

from pathlib import Path

import pytest

from graith.bundle import find_bundles
from graith.verify import verify_path

SKILLS = Path(__file__).resolve().parent.parent / "skills"
BUNDLES = find_bundles(SKILLS) if SKILLS.is_dir() else []


@pytest.mark.parametrize("path", BUNDLES, ids=[p.name for p in BUNDLES])
def test_catalogue_bundle_verifies(path):
    rep = verify_path(path)
    assert rep.passed, rep.render()
