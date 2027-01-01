import pytest

from crossword.creator import grid


@pytest.fixture(autouse=True)
def fewer_grid_tries(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(grid, "TRIES", 40)
