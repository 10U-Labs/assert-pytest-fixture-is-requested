from __future__ import annotations

import importlib
import sys
from typing import TYPE_CHECKING
from unittest.mock import patch

import pytest

from assert_pytest_fixture_is_requested import cli
from assert_pytest_fixture_is_requested.collector import Collection, Definition, collect

if TYPE_CHECKING:
    from pathlib import Path

MODULE = "assert_pytest_fixture_is_requested.__main__"


def _tree(tmp_path: Path) -> str:
    directory = tmp_path / "test"
    directory.mkdir()
    (directory / "conftest.py").write_text("", encoding="utf-8")
    return str(directory)


def _found(*definitions: Definition) -> Collection:
    return Collection(defined=set(definitions), registered=len(definitions), items=1)


def _exit_code(arguments: list[str]) -> int:
    try:
        cli.main(arguments)
    except SystemExit as request:
        return int(request.code) if request.code is not None else 0
    return 0


def _run(arguments: list[str], collection: Collection) -> int:
    with patch.object(cli, "collect", return_value=collection):
        try:
            cli.main(arguments)
        except SystemExit as request:
            return int(request.code) if request.code is not None else 0
    return 0


def _import_main() -> None:
    sys.modules.pop(MODULE, None)
    importlib.import_module(MODULE)


@pytest.mark.unit
def test_importing_main_runs_the_cli() -> None:
    with patch.object(cli, "main") as runner:
        _import_main()
        assert runner.called


@pytest.mark.unit
def test_a_missing_tree_exits_two(tmp_path: Path) -> None:
    assert _exit_code([str(tmp_path / "absent")]) == cli.EXIT_ERROR


@pytest.mark.unit
def test_a_missing_tree_is_named(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _exit_code([str(tmp_path / "absent")])
    assert "Path not found" in capsys.readouterr().err


@pytest.mark.unit
def test_a_clean_collection_exits_zero(tmp_path: Path) -> None:
    assert _run([_tree(tmp_path)], Collection(registered=1, items=1)) == cli.EXIT_SUCCESS


@pytest.mark.unit
def test_a_collection_registering_nothing_exits_two(tmp_path: Path) -> None:
    assert _run([_tree(tmp_path)], Collection(items=1)) == cli.EXIT_ERROR


@pytest.mark.unit
def test_a_collection_registering_nothing_names_the_pytest_version(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _run([_tree(tmp_path)], Collection(items=1))
    assert f"pytest {pytest.__version__}" in capsys.readouterr().err


@pytest.mark.unit
def test_an_unrequested_fixture_exits_one(tmp_path: Path) -> None:
    tree = _tree(tmp_path)
    definition = Definition(f"{tree}/conftest.py", 3, "forgotten")
    assert _run([tree], _found(definition)) == cli.EXIT_FINDINGS


@pytest.mark.unit
def test_warn_only_exits_zero_with_a_finding(tmp_path: Path) -> None:
    tree = _tree(tmp_path)
    definition = Definition(f"{tree}/conftest.py", 3, "forgotten")
    assert _run([tree, "--warn-only"], _found(definition)) == cli.EXIT_SUCCESS


@pytest.mark.unit
def test_fail_fast_keeps_one_finding(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    tree = _tree(tmp_path)
    first = Definition(f"{tree}/conftest.py", 3, "one")
    second = Definition(f"{tree}/conftest.py", 9, "two")
    _run([tree, "--fail-fast", "--count"], _found(first, second))
    assert capsys.readouterr().out.strip() == "1"


@pytest.mark.unit
def test_a_collection_error_exits_two(tmp_path: Path) -> None:
    collection = Collection(registered=1, items=1, errors=["test/test_broken.py"])
    assert _run([_tree(tmp_path)], collection) == cli.EXIT_ERROR


@pytest.mark.unit
def test_a_collection_error_is_named(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    collection = Collection(registered=1, items=1, errors=["test/test_broken.py"])
    _run([_tree(tmp_path)], collection)
    assert "test/test_broken.py" in capsys.readouterr().err


@pytest.mark.unit
def test_an_unreadable_file_exits_two(tmp_path: Path) -> None:
    tree = _tree(tmp_path)
    (tmp_path / "test" / "broken.py").write_text("def (\n", encoding="utf-8")
    assert _run([tree], Collection(registered=1, items=1)) == cli.EXIT_ERROR


@pytest.mark.unit
def test_quiet_prints_nothing(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    tree = _tree(tmp_path)
    definition = Definition(f"{tree}/conftest.py", 3, "forgotten")
    _run([tree, "--quiet"], _found(definition))
    assert capsys.readouterr().out == ""


@pytest.mark.unit
def test_verbose_reports_the_totals(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    _run([_tree(tmp_path), "--verbose"], Collection(registered=1, items=7))
    assert "Items collected: 7" in capsys.readouterr().out


@pytest.mark.unit
def test_verbose_reports_an_error(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    collection = Collection(registered=1, items=1, errors=["test/test_broken.py"])
    _run([_tree(tmp_path), "--verbose"], collection)
    assert "Errors occurred" in capsys.readouterr().out


@pytest.mark.unit
def test_collect_hands_pytest_the_import_mode() -> None:
    with patch("pytest.main") as runner:
        collect(["test"], ".", "importlib")
    assert "--import-mode=importlib" in runner.call_args.args[0]


@pytest.mark.unit
def test_collect_hands_pytest_the_trees() -> None:
    with patch("pytest.main") as runner:
        collect(["test", "lib"], ".", "importlib")
    assert runner.call_args.args[0][-2:] == ["test", "lib"]


@pytest.mark.unit
def test_collect_hands_pytest_the_extra_arguments() -> None:
    with patch("pytest.main") as runner:
        collect(["test"], ".", "importlib", ["--confcutdir=test"])
    assert "--confcutdir=test" in runner.call_args.args[0]


@pytest.mark.unit
def test_a_glob_own_test_pattern_matches() -> None:
    assert cli.is_own_test("test/lib/test_fixtures/x.py", "fixtures", ["test/*/test_*/x.py"])
