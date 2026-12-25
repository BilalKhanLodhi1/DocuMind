"""Enforces the dependency rules in section 4 of ARCHITECTURE.md."""

import ast
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[2]
PACKAGE = ROOT / "src" / "documind"

# What each part may import, besides the standard library.
ALLOWED = {
    "domain": ("documind.domain",),
    "config.py": (),
    "ports.py": ("documind.domain",),
    "services": ("documind.domain", "documind.ports", "documind.config", "documind.services"),
    "ui/handlers.py": ("documind.domain", "documind.services", "documind.ui"),
    "ui": ("documind.domain", "documind.services", "documind.ui", "documind.config", "gradio"),
}


def imported_modules(source: str) -> set[str]:
    modules: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.level == 0, "use absolute imports"
            module = node.module or ""
            if module == "documind":
                modules.update(f"documind.{alias.name}" for alias in node.names)
            else:
                modules.add(module)
    return modules


def forbidden_imports(source: str, allowed: tuple[str, ...]) -> set[str]:
    return {
        module
        for module in imported_modules(source)
        if module.split(".")[0] not in sys.stdlib_module_names
        and not any(module == name or module.startswith(name + ".") for name in allowed)
    }


@pytest.mark.parametrize("part", ALLOWED)
def test_layer_imports_only_what_it_may(part: str) -> None:
    target = PACKAGE / part
    files = [target] if target.is_file() else sorted(target.rglob("*.py"))
    assert files, f"nothing found for {part}"
    problems = {
        file.name: bad
        for file in files
        if (bad := forbidden_imports(file.read_text(), ALLOWED[part]))
    }
    assert problems == {}


def test_only_adapters_and_app_know_about_adapters() -> None:
    for file in PACKAGE.rglob("*.py"):
        if "adapters" not in file.relative_to(PACKAGE).parts:
            modules = imported_modules(file.read_text())
            assert not any(name.startswith("documind.adapters") for name in modules), file.name


def test_the_checker_detects_violations() -> None:
    source = "import re\nimport torch.nn\nfrom documind import config\nfrom gradio import Blocks"
    assert forbidden_imports(source, ("documind.domain",)) == {
        "torch.nn",
        "documind.config",
        "gradio",
    }


def test_image_does_not_download_an_unpinned_model_copy() -> None:
    """Regression test for bug 1 in docs/debugging-log.md."""
    assert "ENV DISABLE_SAFETENSORS_CONVERSION=1" in (ROOT / "Dockerfile").read_text()
