from __future__ import annotations

import subprocess
import sys
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from collections.abc import Callable


def pytest_configure(config: pytest.Config) -> None:
    config.addinivalue_line("markers", "unit: unit tests")
    config.addinivalue_line("markers", "integration: integration tests")
    config.addinivalue_line("markers", "e2e: end-to-end tests")


@pytest.fixture
def run_cli() -> Callable[[list[str], Path], tuple[int, str, str]]:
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
    def builder(files: dict[str, str]) -> Path:
        for relative, content in files.items():
            path = tmp_path / relative
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content, encoding="utf-8")
        return tmp_path

    return builder
