"""End-to-end tests driving the installed command the way a workflow step does."""

from __future__ import annotations

from test import samples
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from pathlib import Path

ARGUMENTS = ["test"]

OWN_TESTS = ["test", "lib", "--defined-in", "lib/python", "--dont-search-in",
             "test/lib/python/test_{package}"]


@pytest.mark.e2e
def test_the_command_reports_nothing_on_a_healthy_tree(run_cli, write_tree) -> None:
    """The command reports nothing on a healthy tree."""
    tree = write_tree(
        {
            "test/conftest.py": samples.REQUESTED_CONFTEST,
            "test/test_thing.py": samples.REQUESTING_TEST,
        }
    )
    assert run_cli(ARGUMENTS, tree)[1].strip() == ""


@pytest.mark.e2e
def test_verbose_reports_the_item_count(run_cli, write_tree) -> None:
    """Verbose reports the item count."""
    tree = write_tree(
        {
            "test/conftest.py": samples.REQUESTED_CONFTEST,
            "test/test_thing.py": samples.REQUESTING_TEST,
        }
    )
    assert "Items collected: 1" in run_cli([*ARGUMENTS, "--verbose"], tree)[1]


@pytest.mark.e2e
def test_count_mode_reports_one_finding(run_cli, write_tree) -> None:
    """Count mode reports one finding."""
    tree = write_tree(
        {
            "test/conftest.py": samples.UNREQUESTED_CONFTEST,
            "test/test_thing.py": samples.REQUESTING_TEST,
        }
    )
    assert run_cli([*ARGUMENTS, "--count"], tree)[1].strip() == "1"


@pytest.mark.e2e
def test_quiet_prints_nothing(run_cli, write_tree) -> None:
    """Quiet prints nothing."""
    tree = write_tree(
        {
            "test/conftest.py": samples.UNREQUESTED_CONFTEST,
            "test/test_thing.py": samples.REQUESTING_TEST,
        }
    )
    assert run_cli([*ARGUMENTS, "--quiet"], tree)[1] == ""


@pytest.mark.e2e
def test_quiet_still_exits_one(run_cli, write_tree) -> None:
    """Quiet still exits one."""
    tree = write_tree(
        {
            "test/conftest.py": samples.UNREQUESTED_CONFTEST,
            "test/test_thing.py": samples.REQUESTING_TEST,
        }
    )
    assert run_cli([*ARGUMENTS, "--quiet"], tree)[0] == 1


@pytest.mark.e2e
def test_warn_only_exits_zero_with_findings(run_cli, write_tree) -> None:
    """Warn only exits zero with findings."""
    tree = write_tree(
        {
            "test/conftest.py": samples.UNREQUESTED_CONFTEST,
            "test/test_thing.py": samples.REQUESTING_TEST,
        }
    )
    assert run_cli([*ARGUMENTS, "--warn-only"], tree)[0] == 0


@pytest.mark.e2e
def test_annotation_mode_emits_a_workflow_error(run_cli, write_tree) -> None:
    """Annotation mode emits a workflow error."""
    tree = write_tree(
        {
            "test/conftest.py": samples.UNREQUESTED_CONFTEST,
            "test/test_thing.py": samples.REQUESTING_TEST,
        }
    )
    assert "::error file=" in run_cli([*ARGUMENTS, "--annotate"], tree)[1]


@pytest.mark.e2e
def test_a_library_fixture_its_own_suite_alone_asks_for_is_reported(run_cli, library_tree) -> None:
    """A library fixture its own suite alone asks for is reported."""
    assert "published" in run_cli(OWN_TESTS, library_tree)[1]


@pytest.mark.e2e
def test_help_names_the_command(run_cli, tmp_path: Path) -> None:
    """Help names the command."""
    assert "assert-pytest-fixture-is-requested" in run_cli(["--help"], tmp_path)[1]
