"""Unit tests for weighing a collection against the requests read from source."""

from __future__ import annotations

import pytest

from assert_pytest_fixture_is_requested.cli import (
    EXIT_ERROR,
    EXIT_FINDINGS,
    EXIT_SUCCESS,
    ScanResult,
    create_parser,
    crediting_requesters,
    determine_exit_code,
    in_scope,
    is_own_test,
    output_findings,
    package_of,
    unrequested,
    walk_python_files,
)
from assert_pytest_fixture_is_requested.collector import Collection, Definition
from assert_pytest_fixture_is_requested.scanner import Requests

PACKAGE_PATTERN = "test/lib/python/test_{package}"

DEFINED_IN = ["lib/python"]

LIBRARY = Definition("lib/python/fixtures/aws.py", 10, "client")

LOCAL = Definition("test/api/conftest.py", 5, "config")


def _collection(*pairs: tuple[Definition, str]) -> Collection:
    """Build a collection where each definition is requested by one file."""
    collection = Collection(defined={definition for definition, _ in pairs})
    for definition, requester in pairs:
        if requester:
            collection.record(definition, requester)
    return collection


def _files(*paths: str) -> frozenset[str]:
    """Name the files a scope holds."""
    return frozenset(paths)


@pytest.mark.unit
def test_package_of_reads_the_first_segment() -> None:
    """Package of reads the first segment."""
    assert package_of("lib/python/fixtures/aws.py", DEFINED_IN) == "fixtures"


@pytest.mark.unit
def test_package_of_is_none_outside_the_trees() -> None:
    """Package of is none outside the trees."""
    assert package_of("test/api/conftest.py", DEFINED_IN) is None


@pytest.mark.unit
def test_package_of_is_none_without_trees() -> None:
    """Package of is none without trees."""
    assert package_of("lib/python/fixtures/aws.py", []) is None


@pytest.mark.unit
def test_own_test_matches_the_package_suite() -> None:
    """Own test matches the package suite."""
    assert is_own_test("test/lib/python/test_fixtures/test_aws.py", "fixtures", [PACKAGE_PATTERN])


@pytest.mark.unit
def test_own_test_does_not_match_another_suite() -> None:
    """Own test does not match another suite."""
    assert not is_own_test("test/api/conftest.py", "fixtures", [PACKAGE_PATTERN])


@pytest.mark.unit
def test_own_test_does_not_match_a_neighbouring_package() -> None:
    """Own test does not match a neighbouring package."""
    assert not is_own_test(
        "test/lib/python/test_other/test_aws.py", "fixtures", [PACKAGE_PATTERN]
    )


@pytest.mark.unit
def test_own_tests_do_not_credit_a_library_fixture() -> None:
    """Own tests do not credit a library fixture."""
    collection = _collection((LIBRARY, "test/lib/python/test_fixtures/test_aws.py"))
    assert crediting_requesters(LIBRARY, collection, DEFINED_IN, [PACKAGE_PATTERN]) == set()


@pytest.mark.unit
def test_another_suite_credits_a_library_fixture() -> None:
    """Another suite credits a library fixture."""
    collection = _collection((LIBRARY, "test/api/conftest.py"))
    assert crediting_requesters(LIBRARY, collection, DEFINED_IN, [PACKAGE_PATTERN])


@pytest.mark.unit
def test_a_local_fixture_is_credited_by_its_own_subtree() -> None:
    """A local fixture is credited by its own subtree."""
    collection = _collection((LOCAL, "test/api/conftest.py"))
    assert crediting_requesters(LOCAL, collection, DEFINED_IN, [PACKAGE_PATTERN])


@pytest.mark.unit
def test_in_scope_accepts_a_file_the_trees_hold() -> None:
    """In scope accepts a file the trees hold."""
    assert in_scope(LOCAL, _files("test/api/conftest.py"))


@pytest.mark.unit
def test_in_scope_rejects_a_file_outside_them() -> None:
    """In scope rejects a file outside them."""
    assert not in_scope(LOCAL, _files("test/other.py"))


@pytest.mark.unit
def test_an_unrequested_fixture_is_reported() -> None:
    """An unrequested fixture is reported."""
    collection = _collection((LOCAL, ""))
    found = unrequested(collection, Requests(), _files(LOCAL.path), DEFINED_IN, [])
    assert found == [LOCAL]


@pytest.mark.unit
def test_a_requested_fixture_is_not_reported() -> None:
    """A requested fixture is not reported."""
    collection = _collection((LOCAL, "test/api/test_thing.py"))
    assert unrequested(collection, Requests(), _files(LOCAL.path), DEFINED_IN, []) == []


@pytest.mark.unit
def test_a_string_request_spares_an_unrequested_fixture() -> None:
    """A string request spares an unrequested fixture."""
    collection = _collection((LOCAL, ""))
    requests = Requests(literal={"config"})
    assert unrequested(collection, requests, _files(LOCAL.path), DEFINED_IN, []) == []


@pytest.mark.unit
def test_a_fixture_outside_the_trees_is_not_reported() -> None:
    """A fixture outside the trees is not reported."""
    collection = _collection((LOCAL, ""))
    assert unrequested(collection, Requests(), _files("other.py"), DEFINED_IN, []) == []


@pytest.mark.unit
def test_findings_are_ordered_by_path() -> None:
    """Findings are ordered by path."""
    first = Definition("test/a.py", 1, "one")
    second = Definition("test/b.py", 1, "two")
    collection = _collection((second, ""), (first, ""))
    found = unrequested(collection, Requests(), _files("test/a.py", "test/b.py"), [], [])
    assert found == [first, second]


@pytest.mark.unit
def test_definition_formats_as_path_line_name() -> None:
    """Definition formats as path line name."""
    assert str(LOCAL) == "test/api/conftest.py:5:config"


@pytest.mark.unit
def test_exit_code_is_success_when_clean() -> None:
    """Exit code is success when clean."""
    assert determine_exit_code(ScanResult()) == EXIT_SUCCESS


@pytest.mark.unit
def test_exit_code_is_findings_when_something_is_unrequested() -> None:
    """Exit code is findings when something is unrequested."""
    assert determine_exit_code(ScanResult(findings=[LOCAL])) == EXIT_FINDINGS


@pytest.mark.unit
def test_exit_code_is_error_when_collection_failed() -> None:
    """Exit code is error when collection failed."""
    assert determine_exit_code(ScanResult(had_error=True)) == EXIT_ERROR


@pytest.mark.unit
def test_an_error_outranks_a_finding() -> None:
    """An error outranks a finding."""
    assert determine_exit_code(ScanResult(findings=[LOCAL], had_error=True)) == EXIT_ERROR


@pytest.mark.unit
def test_warn_only_always_succeeds() -> None:
    """Warn only always succeeds."""
    assert determine_exit_code(ScanResult(findings=[LOCAL]), warn_only=True) == EXIT_SUCCESS


@pytest.mark.unit
def test_count_mode_prints_the_number(capsys) -> None:
    """Count mode prints the number."""
    output_findings([LOCAL], count_mode=True)
    assert capsys.readouterr().out == "1\n"


@pytest.mark.unit
def test_annotation_names_the_file(capsys) -> None:
    """Annotation names the file."""
    output_findings([LOCAL], annotate=True)
    assert "::error file=test/api/conftest.py,line=5::" in capsys.readouterr().out


@pytest.mark.unit
def test_plain_output_names_the_fixture(capsys) -> None:
    """Plain output names the fixture."""
    output_findings([LOCAL])
    assert "test/api/conftest.py:5:config" in capsys.readouterr().out


@pytest.mark.unit
def test_walk_finds_python_files(tmp_path) -> None:
    """Walk finds python files."""
    (tmp_path / "kept.py").write_text("", encoding="utf-8")
    (tmp_path / "skipped.txt").write_text("", encoding="utf-8")
    assert [path.endswith("kept.py") for path in walk_python_files(str(tmp_path))] == [True]


@pytest.mark.unit
def test_walk_skips_pycache(tmp_path) -> None:
    """Walk skips pycache."""
    cache = tmp_path / "__pycache__"
    cache.mkdir()
    (cache / "hidden.py").write_text("", encoding="utf-8")
    assert not walk_python_files(str(tmp_path))


@pytest.mark.unit
def test_parser_defaults_to_importlib() -> None:
    """Parser defaults to importlib."""
    assert create_parser().parse_args(["test"]).import_mode == "importlib"


@pytest.mark.unit
def test_parser_takes_repeated_own_test_patterns() -> None:
    """Parser takes repeated own test patterns."""
    arguments = create_parser().parse_args(
        ["test", "--dont-search-in", "a", "--dont-search-in", "b"]
    )
    assert arguments.dont_search_in == ["a", "b"]
