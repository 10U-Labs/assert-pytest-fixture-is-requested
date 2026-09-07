"""End-to-end test configuration."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path

LIBRARY_FIXTURE = """\
import pytest


@pytest.fixture
def published():
    return 1
"""

OWN_SUITE = """\
def test_exercises_it(published):
    assert published == 1
"""

BRIDGE = "import sys\nsys.path.insert(0, 'lib/python')\nfrom fixtures.unit import published\n"


@pytest.fixture
def library_tree(write_tree: Callable[[dict[str, str]], Path]) -> Path:
    """A library package whose only requester is the suite that tests it."""
    return write_tree(
        {
            "lib/python/fixtures/__init__.py": "",
            "lib/python/fixtures/unit.py": LIBRARY_FIXTURE,
            "test/lib/python/test_fixtures/conftest.py": (
                BRIDGE
            ),
            "test/lib/python/test_fixtures/test_unit.py": OWN_SUITE,
        }
    )
