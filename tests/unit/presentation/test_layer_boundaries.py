"""The presentation layer never reaches the composition root or the infrastructure.

The entry points (main.py for the API, __main__.py for the CLI) build the container
and hand it in. An import of bootstrap from presentation would bring every
infrastructure module with it.
"""

import ast
from importlib.util import resolve_name
from pathlib import Path

import pytest

from weather_analytics_dashboard import presentation

PACKAGE = "weather_analytics_dashboard"
FORBIDDEN = (f"{PACKAGE}.bootstrap", f"{PACKAGE}.infrastructure")
PRESENTATION_DIR = Path(presentation.__file__).parent


def package_of(source: Path) -> str:
    """Return the absolute name of the package a presentation file belongs to."""
    folders = source.relative_to(PRESENTATION_DIR).parent.parts
    return ".".join((presentation.__name__, *folders))


def imported_modules(code: str, package: str) -> set[str]:
    """Return the absolute name of everything the code of a package imports."""
    tree = ast.parse(code)
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if node.level > 0:
                module = resolve_name("." * node.level + module, package)
            modules.add(module)
            # "from package import bootstrap" names the module after the import.
            modules.update(f"{module}.{alias.name}" for alias in node.names)
    return modules


def is_forbidden(module: str) -> bool:
    return any(module == name or module.startswith(f"{name}.") for name in FORBIDDEN)


@pytest.mark.parametrize(
    "source",
    sorted(PRESENTATION_DIR.rglob("*.py")),
    ids=lambda path: str(path.relative_to(PRESENTATION_DIR)),
)
def test_presentation_imports_neither_bootstrap_nor_infrastructure(source):
    modules = imported_modules(source.read_text(encoding="utf-8"), package_of(source))
    assert sorted(filter(is_forbidden, modules)) == []


def test_the_check_sees_a_forbidden_import():
    # Guards the check itself: a parser that found nothing would pass every file.
    assert is_forbidden(f"{PACKAGE}.bootstrap")
    assert is_forbidden(f"{PACKAGE}.infrastructure.http")
    assert not is_forbidden(f"{PACKAGE}.bootstrapping")
    assert not is_forbidden(f"{PACKAGE}.application")


@pytest.mark.parametrize(
    "code",
    [
        f"import {PACKAGE}.bootstrap",
        f"from {PACKAGE}.infrastructure.http import HttpClient",
        f"from {PACKAGE} import bootstrap",
        "from ...infrastructure.http import HttpClient",
        "from ...infrastructure import http",
        "from ... import bootstrap",
    ],
)
def test_the_check_sees_every_way_to_import_a_forbidden_module(code):
    modules = imported_modules(code, f"{PACKAGE}.presentation.api")

    assert any(map(is_forbidden, modules))
