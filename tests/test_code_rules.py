import ast
import tokenize
from pathlib import Path

from tests.examples import PROJECT

DUBDUB_CHECKER = PROJECT / "check_puzzle.py"


def test_our_code_has_no_comments() -> None:
    assert [name(file) for file in our_python_files() if has_comment(file)] == []


def test_our_code_has_no_docstrings() -> None:
    assert [name(file) for file in our_python_files() if has_docstring(file)] == []


def test_only_the_ai_client_imports_openai() -> None:
    importers = [name(file) for file in our_python_files() if has_import_of(file, "openai")]

    assert importers == ["crossword/ai_client.py"]


def test_the_creator_and_the_player_never_import_each_other() -> None:
    assert importers_of("crossword.player", PROJECT / "crossword" / "creator") == []
    assert importers_of("crossword.creator", PROJECT / "crossword" / "player") == []


def importers_of(package: str, folder: Path) -> list[str]:
    return [name(file) for file in folder.glob("**/*.py") if has_import_of(file, package)]


def our_python_files() -> list[Path]:
    main_folder = PROJECT.glob("*.py")
    crossword = PROJECT.glob("crossword/**/*.py")
    tests = PROJECT.glob("tests/**/*.py")
    return [file for file in [*main_folder, *crossword, *tests] if file != DUBDUB_CHECKER]


def name(file: Path) -> str:
    return file.relative_to(PROJECT).as_posix()


def has_comment(file: Path) -> bool:
    with file.open("rb") as source:
        return any(token.type == tokenize.COMMENT for token in tokenize.tokenize(source.readline))


def has_docstring(file: Path) -> bool:
    can_have_docstring = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
    return any(
        isinstance(node, can_have_docstring) and ast.get_docstring(node) is not None
        for node in ast.walk(ast.parse(file.read_bytes()))
    )


def has_import_of(file: Path, package: str) -> bool:
    nodes = list(ast.walk(ast.parse(file.read_bytes())))
    imported = [
        alias.name for node in nodes if isinstance(node, ast.Import) for alias in node.names
    ]
    imported += [
        f"{node.module}.{alias.name}"
        for node in nodes
        if isinstance(node, ast.ImportFrom)
        for alias in node.names
    ]
    return any(module == package or module.startswith(f"{package}.") for module in imported)
