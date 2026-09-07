"""Command-line interface for assert-pytest-fixture-is-requested."""

from __future__ import annotations

import argparse
import fnmatch
import os
import sys
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from .collector import Collection, Definition, collect
from .scanner import Requests, read_requests

if TYPE_CHECKING:
    from collections.abc import Sequence

EXIT_SUCCESS = 0
EXIT_FINDINGS = 1
EXIT_ERROR = 2

SKIPPED_DIRECTORIES = (".git", "__pycache__", "node_modules")

SUFFIX = ".py"

PACKAGE_TOKEN = "{package}"

MESSAGE = "is asked for by nothing that pytest reaches"


@dataclass
class ScanResult:
    """The outcome of one run over a set of trees.

    Attributes:
        findings: The fixtures nothing asks for.
        defined: How many fixtures were registered.
        items: How many test items were collected.
        had_error: Whether anything went wrong that makes the answer unsafe.
    """

    findings: list[Definition] = field(default_factory=list)
    defined: int = 0
    items: int = 0
    had_error: bool = False


def create_parser() -> argparse.ArgumentParser:
    """Create the argument parser for the CLI."""
    parser = argparse.ArgumentParser(
        prog="assert-pytest-fixture-is-requested",
        description=(
            "Assert that every pytest fixture in the given trees is asked for by "
            "something. A fixture runs only when something asks for it, so one whose "
            "last requester has gone stays collected into every session that loads its "
            "file while the tests written for it keep passing. Requests are read off a "
            "real pytest collection, so a request that resolves to a different "
            "definition of the same name, and a request written inside a factory that "
            "nothing calls, are both seen for what they are."
        ),
    )

    parser.add_argument(
        "trees",
        nargs="+",
        metavar="TREE",
        help="One or more directories to collect and read, such as 'test' and 'lib'.",
    )

    parser.add_argument(
        "--dont-search-in",
        metavar="PATTERN",
        action="append",
        default=[],
        help=(
            "A path pattern whose requests do not credit a fixture defined under the "
            f"matching package, with {PACKAGE_TOKEN} standing for the package name, "
            "such as 'test/lib/python/test_{package}'. A suite written to exercise a "
            "fixture asks for it, so crediting that suite would make every such fixture "
            "look used. Repeatable."
        ),
    )

    parser.add_argument(
        "--defined-in",
        metavar="TREE",
        action="append",
        default=[],
        help=(
            "A tree whose fixtures the own-tests exclusion applies to, such as "
            "'lib/python'. Repeatable."
        ),
    )

    parser.add_argument(
        "--import-mode",
        default="importlib",
        choices=("importlib", "prepend", "append"),
        help=(
            "The pytest import mode to collect under. The default reads a whole tree "
            "whose test files repeat a basename, which prepend cannot."
        ),
    )

    parser.add_argument(
        "--rootdir",
        metavar="PATH",
        default=".",
        help="The directory to express reported paths against. Defaults to the cwd.",
    )

    parser.add_argument(
        "--pytest-argument",
        metavar="ARGUMENT",
        action="append",
        default=[],
        help="A further argument to hand the pytest collection. Repeatable.",
    )

    parser.add_argument(
        "--annotate",
        action="store_true",
        help="Print each finding as a GitHub Actions ::error annotation.",
    )

    output_group = parser.add_mutually_exclusive_group()
    output_group.add_argument(
        "--quiet",
        action="store_true",
        help="Suppress all output. Exit code indicates success (0) or findings (1).",
    )
    output_group.add_argument(
        "--count",
        action="store_true",
        help="Output only the count of findings.",
    )
    output_group.add_argument(
        "--verbose",
        action="store_true",
        help="Show the collection totals, the findings and a summary.",
    )

    behavior_group = parser.add_mutually_exclusive_group()
    behavior_group.add_argument(
        "--fail-fast",
        action="store_true",
        help="Exit immediately after finding the first unrequested fixture.",
    )
    behavior_group.add_argument(
        "--warn-only",
        action="store_true",
        help="Always exit with code 0, even if findings exist.",
    )

    return parser


def walk_python_files(directory: str) -> list[str]:
    """Find every Python file under a directory.

    Args:
        directory: The directory to walk.

    Returns:
        The Python files below it.
    """
    found: list[str] = []
    for root, directories, filenames in os.walk(directory):
        directories[:] = [name for name in directories if name not in SKIPPED_DIRECTORIES]
        found.extend(
            os.path.join(root, filename)
            for filename in filenames
            if filename.endswith(SUFFIX)
        )
    return found


def package_of(path: str, defined_in: Sequence[str]) -> str | None:
    """Name the package a fixture's file belongs to.

    Args:
        path: The file the fixture is written in.
        defined_in: The trees the own-tests exclusion applies to.

    Returns:
        The package name, or None where the file lies outside those trees.
    """
    normalised = os.path.normpath(path)
    for tree in defined_in:
        prefix = os.path.normpath(tree) + os.sep
        if not normalised.startswith(prefix):
            continue
        return normalised[len(prefix) :].split(os.sep)[0]
    return None


def is_own_test(requester: str, package: str, patterns: Sequence[str]) -> bool:
    """Check whether a requester is the suite written to exercise a package.

    Args:
        requester: The file whose item resolved the fixture.
        package: The package the fixture is published from.
        patterns: The own-tests path patterns.

    Returns:
        True when the requester is that package's own test suite.
    """
    normalised = os.path.normpath(requester)
    for pattern in patterns:
        prefix = os.path.normpath(pattern.replace(PACKAGE_TOKEN, package))
        if normalised == prefix or normalised.startswith(prefix + os.sep):
            return True
        if fnmatch.fnmatch(normalised, prefix):
            return True
    return False


def crediting_requesters(
    definition: Definition,
    collection: Collection,
    defined_in: Sequence[str],
    patterns: Sequence[str],
) -> set[str]:
    """Find the requesters that count towards a fixture being asked for.

    Args:
        definition: The fixture to weigh.
        collection: What the pytest collection reached.
        defined_in: The trees the own-tests exclusion applies to.
        patterns: The own-tests path patterns.

    Returns:
        The requesters that credit it, which is all of them where no exclusion
        applies.
    """
    requesters = collection.requested.get(definition, set())
    package = package_of(definition.path, defined_in) if patterns else None
    if package is None:
        return requesters
    return {
        requester
        for requester in requesters
        if not is_own_test(requester, package, patterns)
    }


def in_scope(definition: Definition, files: frozenset[str]) -> bool:
    """Check whether a fixture was written in one of the trees handed over.

    A collection registers pytest's own fixtures and every plugin's alongside
    the tree's, and none of those is the caller's to delete.

    Args:
        definition: The fixture to place.
        files: The Python files the trees hold.

    Returns:
        True when the fixture is written in one of them.
    """
    return os.path.normpath(definition.path) in files


def unrequested(
    collection: Collection,
    requests: Requests,
    files: frozenset[str],
    defined_in: Sequence[str],
    patterns: Sequence[str],
) -> list[Definition]:
    """Find the fixtures nothing asks for.

    Args:
        collection: What the pytest collection reached.
        requests: The string requests read out of the source.
        files: The Python files the trees hold.
        defined_in: The trees the own-tests exclusion applies to.
        patterns: The own-tests path patterns.

    Returns:
        The unrequested fixtures, in path and line order.
    """
    findings = [
        definition
        for definition in collection.defined
        if in_scope(definition, files)
        and not crediting_requesters(definition, collection, defined_in, patterns)
        and not requests.credits(definition.name)
    ]
    return sorted(findings, key=lambda found: (found.path, found.line_number, found.name))


def output_findings(
    findings: Sequence[Definition], count_mode: bool = False, annotate: bool = False
) -> None:
    """Print findings in the requested format.

    Args:
        findings: The findings to print.
        count_mode: Print only how many there are.
        annotate: Print each as a GitHub Actions ::error annotation.
    """
    if count_mode:
        print(len(findings))
        return
    for finding in findings:
        if annotate:
            print(
                f"::error file={finding.path},line={finding.line_number}::"
                f"{finding} {MESSAGE}"
            )
        else:
            print(f"{finding}: {MESSAGE}")


def determine_exit_code(result: ScanResult, warn_only: bool = False) -> int:
    """Choose the exit code for a result.

    Args:
        result: The scan result.
        warn_only: Always succeed when true.

    Returns:
        0 for success, 1 for findings, 2 for errors.
    """
    if warn_only:
        return EXIT_SUCCESS
    if result.had_error:
        return EXIT_ERROR
    if result.findings:
        return EXIT_FINDINGS
    return EXIT_SUCCESS


def _report(result: ScanResult, args: argparse.Namespace) -> None:
    """Print whatever the chosen output mode asks for."""
    if args.quiet:
        return
    output_findings(result.findings, args.count, args.annotate)
    if args.verbose:
        print()
        print(f"Items collected: {result.items}")
        print(f"Fixtures defined: {result.defined}")
        print(f"Findings: {len(result.findings)}")
        if result.had_error:
            print("Errors occurred during collection.")


def _scan(args: argparse.Namespace) -> ScanResult:
    """Run one collection and one read, and weigh the two together."""
    result = ScanResult()

    collection = collect(args.trees, args.rootdir, args.import_mode, args.pytest_argument)
    result.items = collection.items

    if collection.errors:
        for nodeid in collection.errors:
            print(f"Error: collection failed for {nodeid}", file=sys.stderr)
        result.had_error = True

    paths = [path for tree in args.trees for path in walk_python_files(tree)]
    files = frozenset(os.path.normpath(path) for path in paths)
    requests, unreadable = read_requests(paths)
    for path in unreadable:
        print(f"Error: could not read {path}", file=sys.stderr)
    if unreadable:
        result.had_error = True

    result.defined = sum(
        1 for definition in collection.defined if in_scope(definition, files)
    )
    findings = unrequested(
        collection, requests, files, args.defined_in, args.dont_search_in
    )
    result.findings = findings[:1] if (args.fail_fast and findings) else findings
    return result


def main(argv: Sequence[str] | None = None) -> None:
    """Run the CLI.

    Args:
        argv: Command-line arguments, defaulting to sys.argv[1:].
    """
    args = create_parser().parse_args(argv)

    missing = [tree for tree in args.trees if not os.path.exists(tree)]
    for tree in missing:
        print(f"Error: Path not found: {tree}", file=sys.stderr)
    if missing:
        sys.exit(EXIT_ERROR)

    if args.verbose:
        print(f"Collecting {', '.join(args.trees)} under --import-mode={args.import_mode}...")
        print()

    result = _scan(args)
    _report(result, args)
    sys.exit(determine_exit_code(result, args.warn_only))
