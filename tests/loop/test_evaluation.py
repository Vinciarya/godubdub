from datetime import date
from pathlib import Path

import pytest

from crossword.loop.evaluation import evaluate_learning
from crossword.loop.evaluation_report import Stage, write_report
from crossword.loop.rounds import RoundsError, run_learning_rounds
from tests.examples import DAY_WORDS, AnsweringAI, a_run

LEARNING = (date(2026, 12, 26), date(2026, 12, 27))
TEST_DAYS = (date(2026, 12, 24), date(2026, 12, 25))
WORDS = dict(zip(LEARNING, DAY_WORDS, strict=False)) | dict.fromkeys(TEST_DAYS, DAY_WORDS[2])


def evaluate(folder: Path, ai: AnsweringAI) -> str:
    evaluate_learning(LEARNING, TEST_DAYS, a_run(folder, ai, WORDS))
    return (folder / "results" / "evaluation.md").read_text(encoding="utf-8")


def test_a_stopped_evaluation_continues_to_the_same_report(tmp_path: Path) -> None:
    for name in ("whole", "broken"):
        run_learning_rounds(LEARNING, a_run(tmp_path / name, AnsweringAI(), WORDS))
    whole, first_part, second_part = AnsweringAI(), AnsweringAI(stop_after=20), AnsweringAI()

    report = evaluate(tmp_path / "whole", whole)
    with pytest.raises(KeyboardInterrupt):
        evaluate(tmp_path / "broken", first_part)

    assert evaluate(tmp_path / "broken", second_part) == report
    assert second_part.fields.count("clues") == 3
    assert len(second_part.prompts) < len(whole.prompts)


def test_every_memory_gets_the_same_clues(tmp_path: Path) -> None:
    run_learning_rounds(LEARNING, a_run(tmp_path, AnsweringAI(), WORDS))
    ai = AnsweringAI()

    evaluate(tmp_path, ai)

    assert ai.fields.count("clues") == 3 * len(TEST_DAYS)
    assert ai.fields.count("solutions") == len(TEST_DAYS)


def test_the_evaluation_needs_the_learning_rounds(tmp_path: Path) -> None:
    with pytest.raises(RoundsError, match="learn"):
        evaluate(tmp_path, AnsweringAI())


def test_the_report_shows_each_memory_each_day_and_the_gain() -> None:
    no_memory = Stage([4.0, 4.0, 4.0], [[8, 8], [3, 5], [6, 6]])
    full_memory = Stage([5.0, 5.0, 5.0], [[7, 5], [5, 5], [6, 6]])
    days = {TEST_DAYS[0]: [no_memory, full_memory], TEST_DAYS[1]: [no_memory, no_memory]}

    report = write_report(days)

    assert "| 0 | 1.00 | 50% | 2.00 |" in report
    assert "| 1 | 0.58 | 67% | 1.33 |" in report
    assert "| Day | 0 | 1 |\n|---|---|---|\n| 2026-12-24 | 1.00 | 0.17 |" in report
    assert "on 1 of 2 days, further on 0 and equal on 1." in report
    assert "The average gain is 0.42 words, with a standard error of 0.42." in report
