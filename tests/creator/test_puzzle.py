import pytest

from crossword.creator.grid import GridNotFoundError
from crossword.creator.improve import improve_creator
from crossword.creator.puzzle import create_puzzle
from tests.examples import DAY_WORDS, NEWS_DATE, AnsweringAI, news_of

NEWS = news_of(NEWS_DATE, DAY_WORDS[0])


def test_one_puzzle_costs_three_clue_requests_and_one_check() -> None:
    ai = AnsweringAI()

    puzzle = create_puzzle(NEWS, improve_creator([]), ai.client)

    assert {word.clue.answer for word in puzzle.words} <= set(DAY_WORDS[0].split())
    assert puzzle.news_date == NEWS_DATE
    assert ai.fields == ["clues", "clues", "clues", "solutions"]


def test_too_few_clues_are_asked_for_once_more_and_all_are_used() -> None:
    ai = AnsweringAI(first_batch=2)

    puzzle = create_puzzle(NEWS, improve_creator([]), ai.client)

    assert len(puzzle.words) == 8
    assert ai.fields == ["clues", "clues", "clues", "solutions"] * 2


def test_no_grid_after_the_second_request_is_an_error() -> None:
    news = news_of(NEWS_DATE, "TRAILER WICKET ALBUM")
    ai = AnsweringAI()

    with pytest.raises(GridNotFoundError):
        create_puzzle(news, improve_creator([]), ai.client)
