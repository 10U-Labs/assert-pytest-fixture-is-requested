"""Sample source trees the integration and end-to-end tiers are run against."""

from __future__ import annotations

REQUESTED_CONFTEST = """\
import pytest


@pytest.fixture
def config():
    return 1
"""

REQUESTING_TEST = """\
def test_reads_it(config):
    assert config == 1
"""

UNREQUESTED_CONFTEST = """\
import pytest


@pytest.fixture
def config():
    return 1


@pytest.fixture
def forgotten():
    return 2
"""

CHAINED_CONFTEST = """\
import pytest


@pytest.fixture
def inner():
    return 1


@pytest.fixture
def outer(inner):
    return inner + 1
"""

CHAINED_TEST = """\
def test_reads_outer(outer):
    assert outer == 2
"""

AUTOUSE_CONFTEST = """\
import pytest


@pytest.fixture(autouse=True)
def always():
    return 1
"""

USEFIXTURES_TEST = """\
import pytest


@pytest.mark.usefixtures("marked")
def test_marked():
    assert True
"""

USEFIXTURES_CONFTEST = """\
import pytest


@pytest.fixture
def marked():
    return 1
"""

GETFIXTUREVALUE_CONFTEST = """\
import pytest


@pytest.fixture
def looked_up():
    return 1


@pytest.fixture
def reader(request):
    return request.getfixturevalue("looked_up")
"""

GETFIXTUREVALUE_TEST = """\
def test_reads_reader(reader):
    assert reader == 1
"""

DYNAMIC_FACTORY = """\
import pytest


def build(name):
    def test_dynamic(self, request):
        assert request.getfixturevalue(name)

    return type("TestDynamic", (), {"test_dynamic": test_dynamic})
"""

DYNAMIC_CONFTEST = """\
import pytest


@pytest.fixture
def reached_by_string():
    return 1
"""

DYNAMIC_TEST = """\
from factory import build

TestDynamic = build("reached_by_string")
"""

SHADOWED_PARENT_CONFTEST = """\
import pytest


@pytest.fixture
def shadowed():
    return "parent"
"""

SHADOWING_CHILD_CONFTEST = """\
import pytest


@pytest.fixture
def shadowed():
    return "child"
"""

SHADOWING_CHILD_TEST = """\
def test_reads_child(shadowed):
    assert shadowed == "child"
"""

UNCALLED_FACTORY = """\
import pytest


def create_tests():
    class TestGenerated:
        def test_uses(self, never_built):
            assert never_built

    return TestGenerated
"""

UNCALLED_FACTORY_CONFTEST = """\
import pytest


@pytest.fixture
def never_built():
    return 1
"""
