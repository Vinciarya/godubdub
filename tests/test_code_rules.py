import ast
import tokenize
from pathlib import Path

import pytest

ROOT = Path(__file__).parent.parent
PACKAGE = ROOT / "crossword"
SOURCE_FILES = sorted([*PACKAGE.rglob("*.py"), *(ROOT / "tests").rglob("*.py")])
CAN_HAVE_DOCSTRING = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)


def imported_modules(path: Path) -> set[str]:
    modules: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            modules.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            source = "." * node.level + (node.module or "")
            modules.add(source)
            modules.update(f"{source}.{alias.name}" for alias in node.names)
    return modules


def comment_lines(path: Path) -> list[int]:
    with tokenize.open(path) as file:
        return [
            token.start[0]
            for token in tokenize.generate_tokens(file.readline)
            if token.type == tokenize.COMMENT
        ]


def docstring_owners(path: Path) -> list[str]:
    return [
        getattr(node, "name", path.name)
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8")))
        if isinstance(node, CAN_HAVE_DOCSTRING) and ast.get_docstring(node) is not None
    ]


@pytest.mark.parametrize("path", SOURCE_FILES, ids=lambda path: str(path.relative_to(ROOT)))
def test_imports_use_full_paths(path: Path) -> None:
    assert [name for name in imported_modules(path) if name.startswith(".")] == []


@pytest.mark.parametrize("path", SOURCE_FILES, ids=lambda path: str(path.relative_to(ROOT)))
def test_files_have_no_comments_or_docstrings(path: Path) -> None:
    assert comment_lines(path) == []
    assert docstring_owners(path) == []
