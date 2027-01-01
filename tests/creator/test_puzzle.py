import pytest

from crossword.ai_client import AIRequestError
from crossword.creator.grid import GridNotFoundError
from crossword.creator.improve import improve_creator
from crossword.creator.puzzle import create_puzzle
from crossword.data_classes import Topic
from tests.examples import DAY_WORDS, NEWS_DATE, AnsweringAI, news_of

NEWS = news_of(NEWS_DATE, DAY_WORDS[0])


def test_one_puzzle_costs_three_clue_requests_one_check_and_one_try() -> None:
    ai = AnsweringAI()

    puzzle = create_puzzle(NEWS, improve_creator([]), ai.client)

    assert {word.clue.answer for word in puzzle.words} <= set(DAY_WORDS[0].split())
    assert puzzle.news_date == NEWS_DATE
    assert ai.fields == ["clues", "clues", "clues", "solutions", "guesses"]


def test_too_few_clues_are_asked_for_once_more_and_all_are_used() -> None:
    ai = AnsweringAI(first_batch=2)

    puzzle = create_puzzle(NEWS, improve_creator([]), ai.client)

    assert len(puzzle.words) == 8
    assert ai.fields == ["clues", "clues", "clues", "solutions", "guesses"] * 2


def test_no_grid_after_the_second_request_is_an_error() -> None:
    news = news_of(NEWS_DATE, "TRAILER WICKET ALBUM")
    ai = AnsweringAI()

    with pytest.raises(GridNotFoundError):
        create_puzzle(news, improve_creator([]), ai.client)


def test_a_topic_with_nothing_new_on_the_second_try_does_not_end_the_round() -> None:
    ai = AnsweringAI(first_batch=2, silent_on_retry=Topic.SPORTS)

    puzzle = create_puzzle(NEWS, improve_creator([]), ai.client)

    assert len(puzzle.words) == 8


def test_an_ai_failure_on_the_second_try_still_stops() -> None:
    ai = AnsweringAI(first_batch=2, stop_after=5, stop_with=AIRequestError("limit used up"))

    with pytest.raises(AIRequestError, match="limit used up"):
        create_puzzle(NEWS, improve_creator([]), ai.client)
