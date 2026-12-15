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
    literal: set[str] = field(default_factory=set)
    dynamic: bool = False
    constants: set[str] = field(default_factory=set)

    def credits(self, name: str) -> bool:
        if name in self.literal:
            return True
        return self.dynamic and name in self.constants

    def absorb(self, other: Requests) -> None:
        self.literal |= other.literal
        self.constants |= other.constants
        self.dynamic = self.dynamic or other.dynamic


def _is_getfixturevalue(node: ast.Call) -> bool:
    return isinstance(node.func, ast.Attribute) and node.func.attr == GETFIXTUREVALUE


def _first_argument(node: ast.Call) -> ast.expr | None:
    return node.args[0] if node.args else None


def string_requests(tree: ast.Module) -> Requests:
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
