"""Ask pytest which fixtures a collection actually reaches.

Whether a fixture is asked for is not answerable by matching its name against
the source. A name is bound by all sorts of things that are not a request, the
same name may be published by conftests at two levels so that a request resolves
to one of them and not the other, and a request written inside a factory that
nothing calls is never made at all. pytest settles all three when it builds a
collection, so this module runs one and reads the answer off it.
"""

from __future__ import annotations

import contextlib
import io
import os
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Any

import pytest

if TYPE_CHECKING:
    from collections.abc import Iterator, Sequence

COLLECTION_ARGUMENTS = ("--collect-only", "-q", "-p", "no:cacheprovider")


@dataclass(frozen=True)
class Definition:
    """One fixture as pytest registered it.

    Attributes:
        path: The file the fixture function is written in.
        line_number: The line the fixture function is written on.
        name: The name the fixture is registered under.
    """

    path: str
    line_number: int
    name: str

    def __str__(self) -> str:
        """Format as path:line:name."""
        return f"{self.path}:{self.line_number}:{self.name}"


@dataclass
class Collection:
    """What one pytest collection says about the fixtures it reached.

    Attributes:
        defined: Every fixture pytest registered.
        requested: Each fixture an item resolved, against the files that
            resolved it.
        items: How many test items were collected.
        errors: The collection errors pytest reported.
    """

    defined: set[Definition] = field(default_factory=set)
    requested: dict[Definition, set[str]] = field(default_factory=dict)
    items: int = 0
    errors: list[str] = field(default_factory=list)

    def record(self, definition: Definition, requester: str) -> None:
        """Record that a file resolved a fixture.

        Args:
            definition: The fixture pytest resolved to.
            requester: The file whose item resolved it.
        """
        self.requested.setdefault(definition, set()).add(requester)


def _relative(path: str, root: str) -> str:
    """Express a path against the directory the collection ran from.

    Args:
        path: The path to express.
        root: The directory to express it against.

    Returns:
        The relative path, or the original where it lies outside the root.
    """
    try:
        return os.path.relpath(path, root)
    except ValueError:
        return path


def _definition_of(fixturedef: Any, root: str) -> Definition | None:
    """Read where a pytest FixtureDef was written.

    A fixture pytest builds rather than reads from a file - the ones its own
    plugins register - has no source location worth reporting and is left out,
    because nothing in the tree under test could delete it.

    Args:
        fixturedef: The FixtureDef to read.
        root: The directory to express its path against.

    Returns:
        The definition, or None where it has no readable source location.
    """
    function = getattr(fixturedef, "func", None)
    code = getattr(function, "__code__", None)
    if code is None:
        return None
    return Definition(
        path=_relative(code.co_filename, root),
        line_number=code.co_firstlineno,
        name=getattr(fixturedef, "argname", ""),
    )


def _resolved(item: Any, name: str) -> Any | None:
    """Find the FixtureDef one item resolves a fixture name to.

    Two conftests at different levels may publish the same name, and pytest
    hands the item the last one that is visible to it. Reading that rather than
    every definition of the name is what tells a shadowed fixture from the one
    that shadows it.

    Args:
        item: The collected test item.
        name: The fixture name to resolve.

    Returns:
        The winning FixtureDef, or None where the item resolves none.
    """
    info = getattr(item, "_fixtureinfo", None)
    mapping = getattr(info, "name2fixturedefs", None)
    if not mapping:
        return None
    candidates = mapping.get(name)
    return candidates[-1] if candidates else None


class _Plugin:
    """A pytest plugin that reads the fixtures off a finished collection."""

    def __init__(self, collection: Collection, root: str) -> None:
        """Store where to record what the collection says.

        Args:
            collection: The record to fill in.
            root: The directory to express paths against.
        """
        self.collection = collection
        self.root = root

    def pytest_collection_modifyitems(self, session: Any, items: list[Any]) -> None:
        """Read every registered fixture and every fixture an item resolves.

        Args:
            session: The pytest session, which holds the fixture manager.
            items: The collected test items.
        """
        self.collection.items = len(items)
        self._read_defined(session)
        for item in items:
            requester = _relative(str(getattr(item, "path", "")), self.root)
            for name in getattr(item, "fixturenames", ()):
                fixturedef = _resolved(item, name)
                if fixturedef is None:
                    continue
                definition = _definition_of(fixturedef, self.root)
                if definition is not None:
                    self.collection.record(definition, requester)

    def _read_defined(self, session: Any) -> None:
        """Record every fixture the session's manager registered.

        Args:
            session: The pytest session.
        """
        for fixturedef in _registered(session):
            definition = _definition_of(fixturedef, self.root)
            if definition is not None:
                self.collection.defined.add(definition)

    def pytest_collectreport(self, report: Any) -> None:
        """Record a collection error, which makes the whole answer unsafe.

        Args:
            report: The collection report.
        """
        if getattr(report, "failed", False):
            self.collection.errors.append(str(getattr(report, "nodeid", "")))


def _registered(session: Any) -> Iterator[Any]:
    """Walk every FixtureDef a session's fixture manager holds.

    Args:
        session: The pytest session.

    Yields:
        Each registered FixtureDef.
    """
    manager = getattr(session, "_fixturemanager", None)
    mapping = getattr(manager, "_arg2fixturedefs", None)
    if not mapping:
        return
    for fixturedefs in mapping.values():
        yield from fixturedefs


def collect(
    trees: Sequence[str],
    root: str,
    import_mode: str,
    extra: Sequence[str] = (),
) -> Collection:
    """Run one pytest collection and read the fixtures off it.

    Args:
        trees: The paths to collect.
        root: The directory to express reported paths against.
        import_mode: The pytest import mode to collect under.
        extra: Further arguments to hand pytest.

    Returns:
        What the collection says about the fixtures it reached.
    """
    collection = Collection()
    arguments = [
        *COLLECTION_ARGUMENTS,
        f"--import-mode={import_mode}",
        *extra,
        *trees,
    ]
    with contextlib.redirect_stdout(io.StringIO()):
        pytest.main(arguments, plugins=[_Plugin(collection, root)])
    return collection
