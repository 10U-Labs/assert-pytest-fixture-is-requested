from __future__ import annotations

import ast

import pytest

from assert_pytest_fixture_is_requested.scanner import (
    Requests,
    read_requests,
    string_requests,
)

LITERAL = 'def reader(request):\n    return request.getfixturevalue("wanted")\n'

VARIABLE = "def reader(request, name):\n    return request.getfixturevalue(name)\n"

BARE = "def reader(request):\n    return request.getfixturevalue()\n"

OTHER_CALL = 'def reader(request):\n    return request.getvalue("wanted")\n'

CONSTANT = 'VALUE = "spelled_like_a_fixture"\n'


def _read(content: str) -> Requests:
    return string_requests(ast.parse(content))


@pytest.mark.unit
def test_literal_call_is_collected() -> None:
    assert "wanted" in _read(LITERAL).literal


@pytest.mark.unit
def test_literal_call_is_not_dynamic() -> None:
    assert _read(LITERAL).dynamic is False


@pytest.mark.unit
def test_variable_call_is_dynamic() -> None:
    assert _read(VARIABLE).dynamic is True


@pytest.mark.unit
def test_variable_call_names_nothing_literally() -> None:
    assert _read(VARIABLE).literal == set()


@pytest.mark.unit
def test_call_without_argument_is_not_dynamic() -> None:
    assert _read(BARE).dynamic is False


@pytest.mark.unit
def test_unrelated_method_is_ignored() -> None:
    assert _read(OTHER_CALL).literal == set()


@pytest.mark.unit
def test_string_constants_are_collected() -> None:
    assert "spelled_like_a_fixture" in _read(CONSTANT).constants


@pytest.mark.unit
def test_literal_request_credits_its_name() -> None:
    assert _read(LITERAL).credits("wanted") is True


@pytest.mark.unit
def test_literal_request_credits_nothing_else() -> None:
    assert _read(LITERAL).credits("other") is False


@pytest.mark.unit
def test_constant_credits_nothing_without_a_dynamic_call() -> None:
    assert _read(CONSTANT).credits("spelled_like_a_fixture") is False


@pytest.mark.unit
def test_constant_credits_once_a_dynamic_call_is_present() -> None:
    assert _read(VARIABLE + CONSTANT).credits("spelled_like_a_fixture") is True


@pytest.mark.unit
def test_absorb_takes_the_other_literals() -> None:
    requests = _read(CONSTANT)
    requests.absorb(_read(LITERAL))
    assert "wanted" in requests.literal


@pytest.mark.unit
def test_absorb_takes_the_other_dynamic_flag() -> None:
    requests = _read(CONSTANT)
    requests.absorb(_read(VARIABLE))
    assert requests.dynamic is True


@pytest.mark.unit
def test_absorb_keeps_a_dynamic_flag_already_set() -> None:
    requests = _read(VARIABLE)
    requests.absorb(_read(CONSTANT))
    assert requests.dynamic is True


@pytest.mark.unit
def test_read_requests_reports_an_unparsable_file(tmp_path) -> None:
    broken = tmp_path / "broken.py"
    broken.write_text("def (\n", encoding="utf-8")
    assert read_requests([str(broken)])[1] == [str(broken)]


@pytest.mark.unit
def test_read_requests_reports_a_missing_file() -> None:
    assert read_requests(["nowhere.py"])[1] == ["nowhere.py"]


@pytest.mark.unit
def test_read_requests_collects_across_files(tmp_path) -> None:
    first = tmp_path / "first.py"
    first.write_text(LITERAL, encoding="utf-8")
    assert "wanted" in read_requests([str(first)])[0].literal
