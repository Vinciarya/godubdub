from collections.abc import Sequence
from datetime import UTC, date, datetime
from pathlib import Path

import pytest

import run
from crossword.loop.rounds import Run
from crossword.settings import FINAL_DATES, LEARNING_DATES
from run import main

SETTINGS = {
    "NEWS_API_KEY": " secret-news ",
    "CREATOR_AI_URL": "http://127.0.0.1:9",
    "CREATOR_AI_KEY": "secret-creator",
    "CREATOR_AI_MODEL": "maker",
    "PLAYER_AI_URL": "http://127.0.0.1:9",
    "PLAYER_AI_KEY": "secret-player",
    "PLAYER_AI_MODEL": "solver",
}


@pytest.mark.parametrize("missing", sorted(SETTINGS))
def test_a_missing_setting_is_one_line_and_no_key(
    missing: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(["learn"], SETTINGS | {missing: "  "}, tmp_path)

    error = capsys.readouterr().err
    assert (code, error) == (1, f"Set {missing} in .env\n")


def test_one_of_our_errors_is_one_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["final"], SETTINGS, tmp_path)

    assert code == 1
    assert capsys.readouterr().err == "Finish the learning rounds first: run.py learn\n"


def test_evaluate_needs_the_learning_rounds(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["evaluate"], SETTINGS, tmp_path) == 1

    assert capsys.readouterr().err == "Finish the learning rounds first: run.py learn\n"


def test_final_names_each_day_that_is_not_over(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def make_all_but_the_last(
        learning_dates: Sequence[date], final_dates: Sequence[date], today: date, _: Run
    ) -> list[date]:
        assert (learning_dates, final_dates) == (LEARNING_DATES, FINAL_DATES)
        assert today == datetime.now(UTC).date()
        return [final_dates[-1]]

    monkeypatch.setattr(run, "run_final_puzzles", make_all_but_the_last)

    assert main(["final"], SETTINGS, tmp_path) == 0

    shown = capsys.readouterr().out
    assert shown == f"{FINAL_DATES[-1]} is not over yet. Run final again later to make its puzzle\n"


def test_a_stop_by_the_user_is_one_line(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    make_learning_fail(monkeypatch, KeyboardInterrupt())

    assert main(["learn"], SETTINGS, tmp_path) == 130

    shown = capsys.readouterr().err
    assert shown == "Stopped. Progress is saved. The same command continues\n"


def test_a_locked_file_is_one_line_that_names_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    make_learning_fail(monkeypatch, PermissionError(13, "Access is denied", "improvement_log.md"))

    assert main(["learn"], SETTINGS, tmp_path) == 1

    shown = capsys.readouterr().err
    assert "improvement_log.md" in shown
    assert shown.count("\n") == 1


def make_learning_fail(monkeypatch: pytest.MonkeyPatch, error: BaseException) -> None:
    def fail(*arguments: object) -> None:
        raise error

    monkeypatch.setattr(run, "run_learning_rounds", fail)
