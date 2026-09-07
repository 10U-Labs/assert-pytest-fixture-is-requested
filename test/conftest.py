"""Root pytest configuration and shared test utilities."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from collections.abc import Callable


def pytest_configure(config: pytest.Config) -> None:
    """Register custom pytest markers."""
    config.addinivalue_line("markers", "unit: unit tests")
    config.addinivalue_line("markers", "integration: integration tests")
    config.addinivalue_line("markers", "e2e: end-to-end tests")


@pytest.fixture
def run_cli() -> Callable[[list[str], Path], tuple[int, str, str]]:
    """Run the CLI as a subprocess from a given directory.

    The tool drives a pytest collection of its own, so it is run out of process
    rather than in: a collection started inside a running session inherits that
    session's configuration and reports on the wrong tree.

    Returns:
        A function taking arguments and a working directory, and returning exit
        code, stdout and stderr.
    """

    def runner(args: list[str], cwd: Path) -> tuple[int, str, str]:
        result = subprocess.run(
            [sys.executable, "-m", "assert_pytest_fixture_is_requested", *args],
            capture_output=True,
            text=True,
            check=False,
            cwd=cwd,
        )
        return result.returncode, result.stdout, result.stderr

    return runner


@pytest.fixture
def write_tree(tmp_path: Path) -> Callable[[dict[str, str]], Path]:
    """Build a source tree to run the tool against.

    Returns:
        A function taking a mapping of relative path to content, writing each
        file and returning the tree root.
    """

    def builder(files: dict[str, str]) -> Path:
        for relative, content in files.items():
            path = tmp_path / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        return tmp_path

    return builder
