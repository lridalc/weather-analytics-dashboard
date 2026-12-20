"""The presentation layer never reaches the composition root or the infrastructure.

The entry points (main.py for the API, __main__.py for the CLI) build the container
and hand it in. An import of bootstrap from presentation would bring every
infrastructure module with it.
"""

import ast
from pathlib import Path

import pytest

from weather_analytics_dashboard import presentation

PACKAGE = "weather_analytics_dashboard"
FORBIDDEN = (f"{PACKAGE}.bootstrap", f"{PACKAGE}.infrastructure")
PRESENTATION_DIR = Path(presentation.__file__).parent


def imported_modules(source: Path) -> set[str]:
    """Return every absolute module a source file imports."""
    tree = ast.parse(source.read_text(encoding="utf-8"))
    modules: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            modules.add(node.module)
    return modules


def is_forbidden(module: str) -> bool:
    return any(module == name or module.startswith(f"{name}.") for name in FORBIDDEN)


@pytest.mark.parametrize(
    "source",
    sorted(PRESENTATION_DIR.rglob("*.py")),
    ids=lambda path: str(path.relative_to(PRESENTATION_DIR)),
)
def test_presentation_imports_neither_bootstrap_nor_infrastructure(source):
    assert sorted(filter(is_forbidden, imported_modules(source))) == []


def test_the_check_sees_a_forbidden_import():
    # Guards the check itself: a parser that found nothing would pass every file.
    assert is_forbidden(f"{PACKAGE}.bootstrap")
    assert is_forbidden(f"{PACKAGE}.infrastructure.http")
    assert not is_forbidden(f"{PACKAGE}.bootstrapping")
    assert not is_forbidden(f"{PACKAGE}.application")
