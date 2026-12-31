import json
import pickle
from datetime import date
from pathlib import Path

import pytest

from check_puzzle import check
from crossword.loop import rounds
from crossword.loop.rounds import (
    RoundsError,
    Run,
    load_results,
    run_final_puzzles,
    run_learning_rounds,
)
from tests.examples import DAY_WORDS, AnsweringAI, news_of

LEARNING = (date(2026, 12, 26), date(2026, 12, 27))
FINAL = (date(2026, 12, 31), date(2027, 1, 1))
WORDS = dict(zip((*LEARNING, FINAL[0]), DAY_WORDS, strict=True))
TODAY = date(2027, 1, 1)


def a_run(folder: Path, ai: AnsweringAI) -> Run:
    return Run(
        load_news=lambda news_date: news_of(news_date, WORDS[news_date]),
        creator_ai=ai.client,
        player_ai=ai.client,
        data_folder=folder / "data",
        results_folder=folder / "results",
    )


def run_everything(folder: Path, ai: AnsweringAI) -> list[date]:
    run_learning_rounds(LEARNING, a_run(folder, ai))
    return run_final_puzzles(LEARNING, FINAL, TODAY, a_run(folder, ai))


def files_in(folder: Path) -> dict[str, bytes]:
    return {file.name: file.read_bytes() for file in (folder / "results").iterdir()}


def test_a_stopped_run_gives_the_same_files_as_an_unbroken_one(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    not_over = run_everything(tmp_path / "whole", AnsweringAI())

    def stop(*arguments: object) -> None:
        raise KeyboardInterrupt

    with monkeypatch.context() as patched, pytest.raises(KeyboardInterrupt):
        patched.setattr(rounds, "save_puzzle", stop)
        run_everything(tmp_path / "broken", AnsweringAI())
    with pytest.raises(KeyboardInterrupt):
        run_everything(tmp_path / "broken", AnsweringAI(stop_after=6))
    run_everything(tmp_path / "broken", AnsweringAI())

    assert files_in(tmp_path / "broken") == files_in(tmp_path / "whole")
    assert sorted(files_in(tmp_path / "whole")) == [
        "final-1.json",
        "improvement_log.md",
        "round-1.json",
        "round-2.json",
    ]
    assert not_over == [date(2027, 1, 1)]
    for name, content in files_in(tmp_path / "whole").items():
        if name.endswith(".json"):
            assert check(json.loads(content)) == []


def test_saved_rounds_load_in_date_order_and_answers_are_not_repeated(tmp_path: Path) -> None:
    run_everything(tmp_path, AnsweringAI())

    saved = load_results(tmp_path / "data" / "rounds")

    assert [result.puzzle.news_date for result in saved] == list(LEARNING)
    assert [score.score for score in saved[0].predicted_scores] == [4.0, 4.0, 4.0]


def test_a_damaged_saved_round_is_named(tmp_path: Path) -> None:
    (tmp_path / "2026-12-26.pickle").write_bytes(b"half")

    with pytest.raises(RoundsError, match="2026-12-26.pickle"):
        load_results(tmp_path)


def test_final_puzzles_need_every_learning_round(tmp_path: Path) -> None:
    with pytest.raises(RoundsError, match="learn"):
        run_final_puzzles(LEARNING, FINAL, TODAY, a_run(tmp_path, AnsweringAI()))


def test_a_saved_file_that_holds_no_round_is_named(tmp_path: Path) -> None:
    (tmp_path / "2026-12-26.pickle").write_bytes(pickle.dumps("something else"))

    with pytest.raises(RoundsError, match="holds no saved round"):
        load_results(tmp_path)
