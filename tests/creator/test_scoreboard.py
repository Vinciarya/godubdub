from collections.abc import Sequence
from dataclasses import FrozenInstanceError, fields
from datetime import date
from itertools import product

import pytest

from crossword.creator.scoreboard import Scoreboard
from crossword.data_classes import (
    Article,
    Attempt,
    Clue,
    Direction,
    Persona,
    PersonaName,
    PlacedWord,
    Play,
    PredictedScore,
    Puzzle,
    PuzzleResult,
    Topic,
)
from crossword.settings import CURRENT_AFFAIRS_FAN, ENTERTAINMENT_FAN, PERSONAS, SPORTS_FAN

SPORTS = PersonaName.SPORTS_FAN
ENTERTAINMENT = PersonaName.ENTERTAINMENT_FAN
CURRENT_AFFAIRS = PersonaName.CURRENT_AFFAIRS_FAN
HEADLINE = True
ARTICLE_ONLY = False


def test_with_no_plays_every_solve_rate_is_one_half() -> None:
    scoreboard = Scoreboard.from_rounds([])

    for persona, topic, kind in product(PersonaName, Topic, (HEADLINE, ARTICLE_ONLY)):
        assert scoreboard.solve_rate(persona, topic, kind) == 1 / 2


def test_with_no_plays_eight_clues_predict_four_words_for_each_persona() -> None:
    clues = [a_clue(Topic.SPORTS, HEADLINE)] * 4 + [a_clue(Topic.OTHER, ARTICLE_ONLY)] * 4

    assert Scoreboard.from_rounds([]).predict_scores(clues) == tuple(
        PredictedScore(persona_name=persona.name, score=4.0) for persona in PERSONAS
    )


@pytest.mark.parametrize("topic", Topic)
@pytest.mark.parametrize(
    ("result", "own_rate", "other_headline_rate"),
    [("solve", 7 / 9, 2 / 3), ("wrong", 2 / 9, 1 / 3)],
)
def test_one_headline_word_moves_the_headline_rates_only(
    topic: Topic, result: str, own_rate: float, other_headline_rate: float
) -> None:
    play = a_play(SPORTS_FAN, a_clue(topic, HEADLINE), result)

    scoreboard = Scoreboard.from_rounds([a_round(play)])

    another_topic = next(other for other in Topic if other != topic)
    assert scoreboard.solve_rate(SPORTS, topic, HEADLINE) == pytest.approx(own_rate)
    assert scoreboard.solve_rate(SPORTS, another_topic, HEADLINE) == pytest.approx(
        other_headline_rate
    )
    assert scoreboard.solve_rate(ENTERTAINMENT, topic, HEADLINE) == pytest.approx(
        other_headline_rate
    )
    assert scoreboard.solve_rate(SPORTS, topic, ARTICLE_ONLY) == 1 / 2


def test_each_persona_gets_its_own_rate_pulled_towards_the_average_of_all() -> None:
    scoreboard = Scoreboard.from_rounds([a_hard_round()])

    rates = [scoreboard.solve_rate(name, Topic.SPORTS, ARTICLE_ONLY) for name in PersonaName]
    assert rates == pytest.approx([94 / 105, 41 / 147, 5 / 42])


def test_a_predicted_score_adds_up_the_rates_of_the_clues() -> None:
    clues = [a_clue(Topic.SPORTS, ARTICLE_ONLY)] * 8

    predictions = Scoreboard.from_rounds([a_hard_round()]).predict_scores(clues)

    assert [prediction.score for prediction in predictions] == pytest.approx(
        [7.16, 2.23, 0.95], abs=0.005
    )


def test_a_predicted_score_uses_the_topic_and_kind_of_each_clue() -> None:
    play = a_play(SPORTS_FAN, a_clue(Topic.SPORTS, HEADLINE), "solve")
    clues = [
        a_clue(Topic.SPORTS, HEADLINE),
        a_clue(Topic.OTHER, HEADLINE),
        a_clue(Topic.SPORTS, ARTICLE_ONLY),
    ]

    predictions = Scoreboard.from_rounds([a_round(play)]).predict_scores(clues)

    assert [prediction.score for prediction in predictions] == pytest.approx(
        [7 / 9 + 2 / 3 + 1 / 2, 2 / 3 + 2 / 3 + 1 / 2, 2 / 3 + 2 / 3 + 1 / 2]
    )


def test_a_word_nobody_tried_changes_nothing() -> None:
    play = a_play(SPORTS_FAN, a_clue(Topic.SPORTS, HEADLINE), "solve")
    untried = a_word(a_clue(Topic.OTHER, ARTICLE_ONLY))

    with_untried = Scoreboard.from_rounds([a_round(play, words=[untried])])

    assert with_untried == Scoreboard.from_rounds([a_round(play)])


@pytest.mark.parametrize("order", [1, -1], ids=["oldest first", "newest first"])
def test_every_round_counts_in_any_order(order: int) -> None:
    solved = a_round(a_play(SPORTS_FAN, a_clue(Topic.SPORTS, HEADLINE), "solve"))
    missed = a_round(a_play(ENTERTAINMENT_FAN, a_clue(Topic.SPORTS, HEADLINE), "wrong"))

    scoreboard = Scoreboard.from_rounds([solved, missed][::order])

    assert scoreboard.solve_rate(SPORTS, Topic.SPORTS, HEADLINE) == pytest.approx(2 / 3)
    assert scoreboard.solve_rate(ENTERTAINMENT, Topic.SPORTS, HEADLINE) == pytest.approx(1 / 3)


def test_a_scoreboard_cannot_be_changed() -> None:
    scoreboard = Scoreboard.from_rounds([])
    [part] = fields(scoreboard)

    with pytest.raises(TypeError):
        getattr(scoreboard, part.name)[SPORTS, Topic.SPORTS, HEADLINE] = 1.0
    with pytest.raises(FrozenInstanceError):
        setattr(scoreboard, part.name, {})


def a_hard_round() -> PuzzleResult:
    clue = a_clue(Topic.SPORTS, ARTICLE_ONLY)
    return a_round(
        a_play(SPORTS_FAN, clue, "solve " * 8),
        a_play(ENTERTAINMENT_FAN, clue, "solve" + " wrong" * 4),
        a_play(CURRENT_AFFAIRS_FAN, clue, "wrong " * 6),
    )


def a_round(*plays: Play, words: Sequence[PlacedWord] = ()) -> PuzzleResult:
    puzzle = Puzzle(news_date=date(2026, 12, 30), words=tuple(words))
    return PuzzleResult(puzzle=puzzle, predicted_scores=(), plays=plays)


def a_play(persona: Persona, clue: Clue, results: str) -> Play:
    guesses = {"solve": clue.answer, "wrong": "DARK"}
    attempts = tuple(
        Attempt(word=a_word(clue), guess=guesses[result]) for result in results.split()
    )
    return Play(persona=persona, attempts=attempts)


def a_word(clue: Clue) -> PlacedWord:
    return PlacedWord(clue=clue, number=1, direction=Direction.ACROSS, row=1, column=1)


def a_clue(topic: Topic, is_headline_word: bool) -> Clue:
    article = Article(
        title="Town opens a park",
        url="https://example.com/news/park",
        published_date=date(2026, 12, 30),
        topic=topic,
        text="",
    )
    return Clue(
        article=article,
        answer="PARK",
        text="Green space",
        supporting_sentence="",
        is_name=False,
        is_headline_word=is_headline_word,
    )
