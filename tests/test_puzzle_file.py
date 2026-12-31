import json
from collections.abc import Callable
from dataclasses import replace
from datetime import date
from pathlib import Path

import pytest

from crossword.data_classes import PuzzleResult
from crossword.puzzle_file import InvalidPuzzleError, save_puzzle
from tests.examples import SAMPLE, sample_plays, sample_puzzle


def sample_result() -> PuzzleResult:
    return PuzzleResult(puzzle=sample_puzzle(), predicted_scores=(), plays=tuple(sample_plays()))


def a_result_with_one_play_missing() -> PuzzleResult:
    return replace(sample_result(), plays=tuple(sample_plays()[1:]))


def a_later_result(news_date: date, first_headline: str) -> PuzzleResult:
    result = sample_result()
    words = []
    for word in result.puzzle.words:
        article = replace(word.clue.article, published_date=news_date)
        words.append(replace(word, clue=replace(word.clue, article=article)))
    article = replace(words[0].clue.article, title=first_headline)
    words[0] = replace(words[0], clue=replace(words[0].clue, article=article))
    puzzle = replace(result.puzzle, news_date=news_date, words=tuple(words))
    return replace(result, puzzle=puzzle)


def crash_while_writing(monkeypatch: pytest.MonkeyPatch) -> None:
    write_bytes = Path.write_bytes

    def write_half_then_crash(path: Path, content: bytes) -> None:
        write_bytes(path, content[: len(content) // 2])
        raise OSError("the disk is full")

    monkeypatch.setattr(Path, "write_bytes", write_half_then_crash)


def crash_while_replacing(monkeypatch: pytest.MonkeyPatch) -> None:
    def crash(path: Path, target: Path) -> None:
        raise OSError("the disk is full")

    monkeypatch.setattr(Path, "replace", crash)


def test_dubdubs_sample_comes_back_as_it_was(tmp_path: Path) -> None:
    puzzle_file = save_puzzle("final-1", sample_result(), tmp_path)

    assert json.loads(puzzle_file.read_text(encoding="utf-8")) == SAMPLE


def test_the_file_is_named_after_the_puzzle_in_a_folder_made_for_it(tmp_path: Path) -> None:
    folder = tmp_path / "runs" / "puzzles"

    puzzle_file = save_puzzle("final-2", sample_result(), folder)

    assert puzzle_file == folder / "final-2.json"
    assert list(folder.iterdir()) == [puzzle_file]
    assert json.loads(puzzle_file.read_text(encoding="utf-8"))["puzzle_id"] == "final-2"


def test_a_different_puzzle_saved_again_takes_the_place_of_the_first(tmp_path: Path) -> None:
    save_puzzle("final-1", sample_result(), tmp_path)
    headline = "Caf\u00e9 trailer breaks a record"

    puzzle_file = save_puzzle("final-1", a_later_result(date(2027, 1, 2), headline), tmp_path)

    saved = json.loads(puzzle_file.read_text(encoding="utf-8"))
    assert saved["news_date"] == "2027-01-02"
    assert {word["source"]["published_date"] for word in saved["words"]} == {"2027-01-02"}
    assert saved["words"][0]["source"]["title"] == headline


def test_an_invalid_puzzle_is_not_saved_and_every_problem_is_listed(tmp_path: Path) -> None:
    result = a_result_with_one_play_missing()
    result = replace(result, puzzle=replace(result.puzzle, words=result.puzzle.words[:-1]))

    with pytest.raises(InvalidPuzzleError) as raised:
        save_puzzle("final-1", result, tmp_path / "puzzles")

    assert "final-1" in str(raised.value)
    assert "need exactly 8 words" in str(raised.value)
    assert "need one play per persona" in str(raised.value)
    assert list(tmp_path.iterdir()) == []


def test_an_invalid_puzzle_leaves_an_earlier_file_as_it_was(tmp_path: Path) -> None:
    puzzle_file = save_puzzle("final-1", sample_result(), tmp_path)
    before = puzzle_file.read_bytes()

    with pytest.raises(InvalidPuzzleError):
        save_puzzle("final-1", a_result_with_one_play_missing(), tmp_path)

    assert puzzle_file.read_bytes() == before
    assert list(tmp_path.iterdir()) == [puzzle_file]


@pytest.mark.parametrize("break_saving", [crash_while_writing, crash_while_replacing])
def test_a_crash_while_saving_again_leaves_the_earlier_file_whole(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    break_saving: Callable[[pytest.MonkeyPatch], None],
) -> None:
    puzzle_file = save_puzzle("final-1", sample_result(), tmp_path)
    before = puzzle_file.read_bytes()
    break_saving(monkeypatch)

    with pytest.raises(OSError, match="the disk is full"):
        save_puzzle("final-1", sample_result(), tmp_path)

    assert puzzle_file.read_bytes() == before


@pytest.mark.parametrize("break_saving", [crash_while_writing, crash_while_replacing])
def test_a_crash_on_the_first_save_leaves_no_puzzle_file(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    break_saving: Callable[[pytest.MonkeyPatch], None],
) -> None:
    break_saving(monkeypatch)

    with pytest.raises(OSError, match="the disk is full"):
        save_puzzle("final-1", sample_result(), tmp_path)

    assert not (tmp_path / "final-1.json").exists()


def test_a_problem_is_described_with_the_words_of_the_file(tmp_path: Path) -> None:
    result = sample_result()
    first, *others = result.puzzle.words
    words = (replace(first, number=9), *others)

    with pytest.raises(InvalidPuzzleError) as raised:
        save_puzzle(
            "final-1", replace(result, puzzle=replace(result.puzzle, words=words)), tmp_path
        )

    assert "9D: grid has None, words has ('down', 1, 1, 'TRAILER')" in str(raised.value)
