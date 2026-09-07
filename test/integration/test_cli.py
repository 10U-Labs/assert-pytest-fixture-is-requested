"""Integration tests running the tool over real trees it collects for itself."""

from __future__ import annotations

from test import samples
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from pathlib import Path

ARGUMENTS = ["test"]


@pytest.mark.integration
def test_a_requested_fixture_exits_zero(run_cli, requested_tree: Path) -> None:
    """A requested fixture exits zero."""
    assert run_cli(ARGUMENTS, requested_tree)[0] == 0


@pytest.mark.integration
def test_an_unrequested_fixture_exits_one(run_cli, unrequested_tree: Path) -> None:
    """An unrequested fixture exits one."""
    assert run_cli(ARGUMENTS, unrequested_tree)[0] == 1


@pytest.mark.integration
def test_an_unrequested_fixture_is_named(run_cli, unrequested_tree: Path) -> None:
    """An unrequested fixture is named."""
    assert "forgotten" in run_cli(ARGUMENTS, unrequested_tree)[1]


@pytest.mark.integration
def test_a_requested_fixture_is_not_named(run_cli, unrequested_tree: Path) -> None:
    """A requested fixture is not named."""
    assert "config" not in run_cli(ARGUMENTS, unrequested_tree)[1]


@pytest.mark.integration
def test_a_fixture_another_fixture_asks_for_is_spared(run_cli, write_tree) -> None:
    """A fixture another fixture asks for is spared."""
    tree = write_tree(
        {
            "test/conftest.py": samples.CHAINED_CONFTEST,
            "test/test_thing.py": samples.CHAINED_TEST,
        }
    )
    assert run_cli(ARGUMENTS, tree)[0] == 0


@pytest.mark.integration
def test_an_autouse_fixture_is_spared(run_cli, write_tree) -> None:
    """An autouse fixture is spared."""
    tree = write_tree(
        {
            "test/conftest.py": samples.AUTOUSE_CONFTEST,
            "test/test_thing.py": "def test_anything():\n    assert True\n",
        }
    )
    assert run_cli(ARGUMENTS, tree)[0] == 0


@pytest.mark.integration
def test_a_usefixtures_mark_spares_its_fixture(run_cli, write_tree) -> None:
    """A usefixtures mark spares its fixture."""
    tree = write_tree(
        {
            "test/conftest.py": samples.USEFIXTURES_CONFTEST,
            "test/test_thing.py": samples.USEFIXTURES_TEST,
        }
    )
    assert run_cli(ARGUMENTS, tree)[0] == 0


@pytest.mark.integration
def test_a_literal_getfixturevalue_spares_its_fixture(run_cli, write_tree) -> None:
    """A literal getfixturevalue spares its fixture."""
    tree = write_tree(
        {
            "test/conftest.py": samples.GETFIXTUREVALUE_CONFTEST,
            "test/test_thing.py": samples.GETFIXTUREVALUE_TEST,
        }
    )
    assert run_cli(ARGUMENTS, tree)[0] == 0


@pytest.mark.integration
def test_a_shadowed_definition_is_reported(run_cli, write_tree) -> None:
    """A shadowed definition is reported."""
    tree = write_tree(
        {
            "test/conftest.py": samples.SHADOWED_PARENT_CONFTEST,
            "test/child/conftest.py": samples.SHADOWING_CHILD_CONFTEST,
            "test/child/test_thing.py": samples.SHADOWING_CHILD_TEST,
        }
    )
    assert "test/conftest.py" in run_cli(ARGUMENTS, tree)[1]


@pytest.mark.integration
def test_the_shadowing_definition_is_spared(run_cli, write_tree) -> None:
    """The shadowing definition is spared."""
    tree = write_tree(
        {
            "test/conftest.py": samples.SHADOWED_PARENT_CONFTEST,
            "test/child/conftest.py": samples.SHADOWING_CHILD_CONFTEST,
            "test/child/test_thing.py": samples.SHADOWING_CHILD_TEST,
        }
    )
    assert "test/child/conftest.py" not in run_cli(ARGUMENTS, tree)[1]


@pytest.mark.integration
def test_a_fixture_only_an_uncalled_factory_asks_for_is_reported(run_cli, write_tree) -> None:
    """A fixture only an uncalled factory asks for is reported."""
    tree = write_tree(
        {
            "test/conftest.py": samples.UNCALLED_FACTORY_CONFTEST,
            "test/factory.py": samples.UNCALLED_FACTORY,
            "test/test_thing.py": "def test_anything():\n    assert True\n",
        }
    )
    assert "never_built" in run_cli(ARGUMENTS, tree)[1]


@pytest.mark.integration
def test_a_missing_tree_exits_two(run_cli, tmp_path: Path) -> None:
    """A missing tree exits two."""
    assert run_cli(["nowhere"], tmp_path)[0] == 2


@pytest.mark.integration
def test_a_missing_tree_is_named(run_cli, tmp_path: Path) -> None:
    """A missing tree is named."""
    assert "nowhere" in run_cli(["nowhere"], tmp_path)[2]
