from __future__ import annotations

from test import samples
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from collections.abc import Callable
    from pathlib import Path


@pytest.fixture
def requested_tree(write_tree: Callable[[dict[str, str]], Path]) -> Path:
    return write_tree(
        {
            "test/conftest.py": samples.REQUESTED_CONFTEST,
            "test/test_thing.py": samples.REQUESTING_TEST,
        }
    )


@pytest.fixture
def unrequested_tree(write_tree: Callable[[dict[str, str]], Path]) -> Path:
    return write_tree(
        {
            "test/conftest.py": samples.UNREQUESTED_CONFTEST,
            "test/test_thing.py": samples.REQUESTING_TEST,
        }
    )
