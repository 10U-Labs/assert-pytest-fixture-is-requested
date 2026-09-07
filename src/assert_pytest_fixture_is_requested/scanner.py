"""Read the fixture requests a pytest collection cannot see.

A collection knows every fixture an item resolves through its signature, through
another fixture, through a ``usefixtures`` mark and through ``autouse``, because
pytest builds that closure itself. It knows nothing about
``request.getfixturevalue``, which asks for a fixture by a string at run time and
so leaves no trace in the closure. This module reads those calls out of the
source instead.
"""

from __future__ import annotations

import ast
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Iterable

GETFIXTUREVALUE = "getfixturevalue"

SUFFIX = ".py"


@dataclass
class Requests:
    """The fixture names a tree asks for by string.

    Attributes:
        literal: Names handed to ``getfixturevalue`` as a written-out string.
        dynamic: Whether any call was handed something other than a literal.
        constants: Every string constant in the tree, which is what a dynamic
            call is answered with.
    """

    literal: set[str] = field(default_factory=set)
    dynamic: bool = False
    constants: set[str] = field(default_factory=set)

    def credits(self, name: str) -> bool:
        """Check whether these requests ask for a fixture of a given name.

        A literal call names its fixture and credits that name alone. A call on
        a variable names nothing the source can be read for, so every string
        constant in the tree is taken as a possible name for it. That
        over-credits, and deliberately: a fixture wrongly kept costs a line,
        while a fixture wrongly deleted costs a red suite in whichever tier
        asked for it.

        Args:
            name: The fixture name to check.

        Returns:
            True when something in the tree may ask for it by string.
        """
        if name in self.literal:
            return True
        return self.dynamic and name in self.constants

    def absorb(self, other: Requests) -> None:
        """Fold another file's requests into these.

        Args:
            other: The requests to add.
        """
        self.literal |= other.literal
        self.constants |= other.constants
        self.dynamic = self.dynamic or other.dynamic


def _is_getfixturevalue(node: ast.Call) -> bool:
    """Check whether a call reaches pytest's dynamic fixture lookup.

    The receiver is not checked, because the request object is conventionally
    named ``request`` but may be bound to anything, and a method of this name on
    something else is not a shape that occurs in test code.

    Args:
        node: The call to read.

    Returns:
        True when the call names getfixturevalue.
    """
    return isinstance(node.func, ast.Attribute) and node.func.attr == GETFIXTUREVALUE


def _first_argument(node: ast.Call) -> ast.expr | None:
    """Read the argument a lookup call names its fixture with.

    Returns:
        The first positional argument, or None where the call has none.
    """
    return node.args[0] if node.args else None


def string_requests(tree: ast.Module) -> Requests:
    """Collect the string fixture requests one parsed module makes.

    Args:
        tree: The parsed module.

    Returns:
        The literal names, whether any call was dynamic, and every string
        constant the module holds.
    """
    requests = Requests()
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            requests.constants.add(node.value)
        if not isinstance(node, ast.Call) or not _is_getfixturevalue(node):
            continue
        argument = _first_argument(node)
        if isinstance(argument, ast.Constant) and isinstance(argument.value, str):
            requests.literal.add(argument.value)
        elif argument is not None:
            requests.dynamic = True
    return requests


def read_requests(paths: Iterable[str]) -> tuple[Requests, list[str]]:
    """Read every file for the fixture requests a collection cannot see.

    Args:
        paths: The Python files to read.

    Returns:
        The requests they make between them, and the paths that could not be
        read or parsed.
    """
    requests = Requests()
    unreadable: list[str] = []
    for path in paths:
        try:
            with open(path, encoding="utf-8") as handle:
                tree = ast.parse(handle.read(), filename=path)
        except (OSError, SyntaxError, UnicodeDecodeError, ValueError):
            unreadable.append(path)
            continue
        requests.absorb(string_requests(tree))
    return (requests, unreadable)
