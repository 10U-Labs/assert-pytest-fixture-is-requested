from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from unittest.mock import patch

import pytest

from assert_pytest_fixture_is_requested.collector import (
    Collection,
    Definition,
    _Plugin,
    _definition_of,
    _registered,
    _relative,
    _resolved,
)

ROOT = "/repo"

CONFTEST = "/repo/test/conftest.py"


def _fixturedef(argname: str, filename: str = CONFTEST, line: int = 3) -> Any:
    code = SimpleNamespace(co_filename=filename, co_firstlineno=line)
    function = SimpleNamespace(**{"__code__": code})
    return SimpleNamespace(argname=argname, func=function)


def _made(argname: str, filename: str = CONFTEST, line: int = 3) -> Definition:
    definition = _definition_of(_fixturedef(argname, filename, line), ROOT)
    assert definition is not None
    return definition


def _item(mapping: dict[str, tuple[Any, ...]]) -> Any:
    return SimpleNamespace(_fixtureinfo=SimpleNamespace(name2fixturedefs=mapping))


def _session(mapping: dict[str, list[Any]]) -> Any:
    return SimpleNamespace(_fixturemanager=SimpleNamespace(_arg2fixturedefs=mapping))


@pytest.mark.unit
def test_relative_expresses_against_the_root() -> None:
    assert _relative(CONFTEST, ROOT) == "test/conftest.py"


@pytest.mark.unit
def test_definition_reads_the_name() -> None:
    assert _made("config").name == "config"


@pytest.mark.unit
def test_definition_reads_the_path() -> None:
    assert _made("config").path == "test/conftest.py"


@pytest.mark.unit
def test_definition_reads_the_line() -> None:
    assert _made("config").line_number == 3


@pytest.mark.unit
def test_definition_is_none_without_source() -> None:
    assert _definition_of(SimpleNamespace(), ROOT) is None


@pytest.mark.unit
def test_resolution_takes_the_last_definition() -> None:
    winner = _fixturedef("shadowed", "/repo/test/child/conftest.py")
    item = _item({"shadowed": (_fixturedef("shadowed"), winner)})
    assert _resolved(item, "shadowed") is winner


@pytest.mark.unit
def test_resolution_is_none_for_an_unknown_name() -> None:
    assert _resolved(_item({}), "absent") is None


@pytest.mark.unit
def test_resolution_is_none_without_fixture_info() -> None:
    assert _resolved(SimpleNamespace(), "absent") is None


@pytest.mark.unit
def test_registered_walks_every_definition() -> None:
    session = _session({"config": [_fixturedef("config"), _fixturedef("config")]})
    assert len(list(_registered(session))) == 2


@pytest.mark.unit
def test_registered_asks_a_manager_that_lists_its_definitions() -> None:
    definition = _fixturedef("config")
    manager = SimpleNamespace(_get_all_fixture_defs=lambda: [definition])
    assert list(_registered(SimpleNamespace(_fixturemanager=manager))) == [definition]


@pytest.mark.unit
def test_registered_is_empty_for_a_manager_it_cannot_read() -> None:
    assert not list(_registered(SimpleNamespace(_fixturemanager=SimpleNamespace())))


@pytest.mark.unit
def test_registered_is_empty_without_a_manager() -> None:
    assert not list(_registered(SimpleNamespace()))


@pytest.mark.unit
def test_record_keeps_the_requester() -> None:
    collection = Collection()
    definition = Definition("test/conftest.py", 3, "config")
    collection.record(definition, "test/test_thing.py")
    assert collection.requested[definition] == {"test/test_thing.py"}


@pytest.mark.unit
def test_record_gathers_several_requesters() -> None:
    collection = Collection()
    definition = Definition("test/conftest.py", 3, "config")
    collection.record(definition, "test/one.py")
    collection.record(definition, "test/two.py")
    assert len(collection.requested[definition]) == 2


def _plugin(root: str = ROOT) -> tuple[Any, Collection]:
    collection = Collection()
    return (_Plugin(collection, root), collection)


@pytest.mark.unit
def test_relative_keeps_an_unrelatable_path() -> None:
    with patch("os.path.relpath", side_effect=ValueError):
        assert _relative("C:/elsewhere", ROOT) == "C:/elsewhere"


@pytest.mark.unit
def test_the_plugin_counts_the_items() -> None:
    plugin, collection = _plugin()
    plugin.pytest_collection_modifyitems(_session({}), [_item({})])
    assert collection.items == 1


@pytest.mark.unit
def test_the_plugin_reads_the_registered_fixtures() -> None:
    plugin, collection = _plugin()
    plugin.pytest_collection_modifyitems(_session({"config": [_fixturedef("config")]}), [])
    assert Definition("test/conftest.py", 3, "config") in collection.defined


@pytest.mark.unit
def test_the_plugin_counts_a_registered_fixture_without_source() -> None:
    plugin, collection = _plugin()
    session = _session({"built": [SimpleNamespace(argname="built")]})
    plugin.pytest_collection_modifyitems(session, [])
    assert collection.registered == 1


@pytest.mark.unit
def test_the_plugin_records_a_request() -> None:
    plugin, collection = _plugin()
    definition = _fixturedef("config")
    item = _item({"config": (definition,)})
    item.path = "/repo/test/test_thing.py"
    item.fixturenames = ["config"]
    plugin.pytest_collection_modifyitems(_session({}), [item])
    assert collection.requested[Definition("test/conftest.py", 3, "config")] == {
        "test/test_thing.py"
    }


@pytest.mark.unit
def test_the_plugin_skips_a_name_resolving_to_nothing() -> None:
    plugin, collection = _plugin()
    item = _item({})
    item.path = "/repo/test/test_thing.py"
    item.fixturenames = ["absent"]
    plugin.pytest_collection_modifyitems(_session({}), [item])
    assert not collection.requested


@pytest.mark.unit
def test_the_plugin_skips_a_fixture_without_source() -> None:
    plugin, collection = _plugin()
    item = _item({"built": (SimpleNamespace(argname="built"),)})
    item.path = "/repo/test/test_thing.py"
    item.fixturenames = ["built"]
    plugin.pytest_collection_modifyitems(_session({}), [item])
    assert not collection.requested


@pytest.mark.unit
def test_the_plugin_records_a_failed_collection() -> None:
    plugin, collection = _plugin()
    plugin.pytest_collectreport(SimpleNamespace(failed=True, nodeid="test/test_broken.py"))
    assert collection.errors == ["test/test_broken.py"]


@pytest.mark.unit
def test_the_plugin_ignores_a_passing_report() -> None:
    plugin, collection = _plugin()
    plugin.pytest_collectreport(SimpleNamespace(failed=False, nodeid="test/test_fine.py"))
    assert not collection.errors


@pytest.mark.unit
def test_the_plugin_skips_a_registered_fixture_without_source() -> None:
    plugin, collection = _plugin()
    session = _session({"built": [SimpleNamespace(argname="built")]})
    plugin.pytest_collection_modifyitems(session, [])
    assert not collection.defined
