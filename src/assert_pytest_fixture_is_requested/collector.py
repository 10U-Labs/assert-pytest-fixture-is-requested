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
    path: str
    line_number: int
    name: str

    def __str__(self) -> str:
        return f"{self.path}:{self.line_number}:{self.name}"


@dataclass
class Collection:
    defined: set[Definition] = field(default_factory=set)
    requested: dict[Definition, set[str]] = field(default_factory=dict)
    registered: int = 0
    items: int = 0
    errors: list[str] = field(default_factory=list)

    def record(self, definition: Definition, requester: str) -> None:
        self.requested.setdefault(definition, set()).add(requester)


def _relative(path: str, root: str) -> str:
    try:
        return os.path.relpath(path, root)
    except ValueError:
        return path


def _definition_of(fixturedef: Any, root: str) -> Definition | None:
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
    info = getattr(item, "_fixtureinfo", None)
    mapping = getattr(info, "name2fixturedefs", None)
    if not mapping:
        return None
    candidates = mapping.get(name)
    return candidates[-1] if candidates else None


class _Plugin:
    def __init__(self, collection: Collection, root: str) -> None:
        self.collection = collection
        self.root = root

    def pytest_collection_modifyitems(self, session: Any, items: list[Any]) -> None:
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
        for fixturedef in _registered(session):
            self.collection.registered += 1
            definition = _definition_of(fixturedef, self.root)
            if definition is not None:
                self.collection.defined.add(definition)

    def pytest_collectreport(self, report: Any) -> None:
        if getattr(report, "failed", False):
            self.collection.errors.append(str(getattr(report, "nodeid", "")))


def _registered(session: Any) -> Iterator[Any]:
    manager = getattr(session, "_fixturemanager", None)
    list_definitions = getattr(manager, "_get_all_fixture_defs", None)
    if list_definitions is not None:
        yield from list_definitions()
        return
    for fixturedefs in getattr(manager, "_arg2fixturedefs", {}).values():
        yield from fixturedefs


def collect(
    trees: Sequence[str],
    root: str,
    import_mode: str,
    extra: Sequence[str] = (),
) -> Collection:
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
