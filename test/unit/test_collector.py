"""Unit tests for reading fixtures off a finished pytest collection."""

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
    """Stand in for pytest's FixtureDef, which wraps the fixture function."""
    code = SimpleNamespace(co_filename=filename, co_firstlineno=line)
    function = SimpleNamespace(**{"__code__": code})
    return SimpleNamespace(argname=argname, func=function)


def _made(argname: str, filename: str = CONFTEST, line: int = 3) -> Definition:
    """Build the Definition one FixtureDef yields, which is never None here."""
    definition = _definition_of(_fixturedef(argname, filename, line), ROOT)
    assert definition is not None
    return definition


def _item(mapping: dict[str, tuple[Any, ...]]) -> Any:
    """Stand in for a collected item, which knows what it resolves each name to."""
    return SimpleNamespace(_fixtureinfo=SimpleNamespace(name2fixturedefs=mapping))


def _session(mapping: dict[str, list[Any]]) -> Any:
    """Stand in for the session, whose manager holds every registered fixture."""
    return SimpleNamespace(_fixturemanager=SimpleNamespace(_arg2fixturedefs=mapping))


@pytest.mark.unit
def test_relative_expresses_against_the_root() -> None:
    """A path is reported against the directory the collection ran from."""
    assert _relative(CONFTEST, ROOT) == "test/conftest.py"


@pytest.mark.unit
def test_definition_reads_the_name() -> None:
    """The fixture's registered name is read off the FixtureDef."""
    assert _made("config").name == "config"


@pytest.mark.unit
def test_definition_reads_the_path() -> None:
    """The fixture's file is read off the wrapped function's code object."""
    assert _made("config").path == "test/conftest.py"


@pytest.mark.unit
def test_definition_reads_the_line() -> None:
    """The fixture's line is read off the wrapped function's code object."""
    assert _made("config").line_number == 3


@pytest.mark.unit
def test_definition_is_none_without_source() -> None:
    """A fixture pytest builds rather than reads from a file is left out."""
    assert _definition_of(SimpleNamespace(), ROOT) is None


@pytest.mark.unit
def test_resolution_takes_the_last_definition() -> None:
    """Where two conftests publish a name, the item gets the nearer one."""
    winner = _fixturedef("shadowed", "/repo/test/child/conftest.py")
    item = _item({"shadowed": (_fixturedef("shadowed"), winner)})
    assert _resolved(item, "shadowed") is winner


@pytest.mark.unit
def test_resolution_is_none_for_an_unknown_name() -> None:
    """A name the item resolves nothing to yields nothing."""
    assert _resolved(_item({}), "absent") is None


@pytest.mark.unit
def test_resolution_is_none_without_fixture_info() -> None:
    """An item carrying no fixture info yields nothing."""
    assert _resolved(SimpleNamespace(), "absent") is None


@pytest.mark.unit
def test_registered_walks_every_definition() -> None:
    """Every FixtureDef the manager holds is read, repeats included."""
    session = _session({"config": [_fixturedef("config"), _fixturedef("config")]})
    assert len(list(_registered(session))) == 2


@pytest.mark.unit
def test_registered_is_empty_without_a_manager() -> None:
    """A session with no fixture manager yields nothing."""
    assert not list(_registered(SimpleNamespace()))


@pytest.mark.unit
def test_record_keeps_the_requester() -> None:
    """Recording a request remembers which file made it."""
    collection = Collection()
    definition = Definition("test/conftest.py", 3, "config")
    collection.record(definition, "test/test_thing.py")
    assert collection.requested[definition] == {"test/test_thing.py"}


@pytest.mark.unit
def test_record_gathers_several_requesters() -> None:
    """Two files asking for one fixture are both remembered."""
    collection = Collection()
    definition = Definition("test/conftest.py", 3, "config")
    collection.record(definition, "test/one.py")
    collection.record(definition, "test/two.py")
    assert len(collection.requested[definition]) == 2


def _plugin(root: str = ROOT) -> tuple[Any, Collection]:
    """Build the plugin that reads a collection, and the record it fills in."""
    collection = Collection()
    return (_Plugin(collection, root), collection)


@pytest.mark.unit
def test_relative_keeps_an_unrelatable_path() -> None:
    """A path that cannot be expressed against the root is kept as it stands."""
    with patch("os.path.relpath", side_effect=ValueError):
        assert _relative("C:/elsewhere", ROOT) == "C:/elsewhere"


@pytest.mark.unit
def test_the_plugin_counts_the_items() -> None:
    """How many items were collected is read off the list."""
    plugin, collection = _plugin()
    plugin.pytest_collection_modifyitems(_session({}), [_item({})])
    assert collection.items == 1


@pytest.mark.unit
def test_the_plugin_reads_the_registered_fixtures() -> None:
    """Every fixture the manager holds is recorded as defined."""
    plugin, collection = _plugin()
    plugin.pytest_collection_modifyitems(_session({"config": [_fixturedef("config")]}), [])
    assert Definition("test/conftest.py", 3, "config") in collection.defined


@pytest.mark.unit
def test_the_plugin_records_a_request() -> None:
    """A fixture an item resolves is recorded against the file that asked."""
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
    """A fixture name the item resolves nothing to records no request."""
    plugin, collection = _plugin()
    item = _item({})
    item.path = "/repo/test/test_thing.py"
    item.fixturenames = ["absent"]
    plugin.pytest_collection_modifyitems(_session({}), [item])
    assert not collection.requested


@pytest.mark.unit
def test_the_plugin_skips_a_fixture_without_source() -> None:
    """A fixture pytest built rather than read records no request."""
    plugin, collection = _plugin()
    item = _item({"built": (SimpleNamespace(argname="built"),)})
    item.path = "/repo/test/test_thing.py"
    item.fixturenames = ["built"]
    plugin.pytest_collection_modifyitems(_session({}), [item])
    assert not collection.requested


@pytest.mark.unit
def test_the_plugin_records_a_failed_collection() -> None:
    """A report that failed is what makes the whole answer unsafe."""
    plugin, collection = _plugin()
    plugin.pytest_collectreport(SimpleNamespace(failed=True, nodeid="test/test_broken.py"))
    assert collection.errors == ["test/test_broken.py"]


@pytest.mark.unit
def test_the_plugin_ignores_a_passing_report() -> None:
    """A report that did not fail records nothing."""
    plugin, collection = _plugin()
    plugin.pytest_collectreport(SimpleNamespace(failed=False, nodeid="test/test_fine.py"))
    assert not collection.errors


@pytest.mark.unit
def test_the_plugin_skips_a_registered_fixture_without_source() -> None:
    """A fixture pytest registered but did not read from a file is left out."""
    plugin, collection = _plugin()
    session = _session({"built": [SimpleNamespace(argname="built")]})
    plugin.pytest_collection_modifyitems(session, [])
    assert not collection.defined
