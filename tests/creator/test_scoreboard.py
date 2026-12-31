from collections.abc import Sequence
from dataclasses import FrozenInstanceError, fields
from itertools import product

import pytest

from crossword.creator.scoreboard import Scoreboard
from crossword.data_classes import (
    Attempt,
    PersonaName,
    PlacedWord,
    Play,
    PredictedScore,
    Puzzle,
    PuzzleResult,
    Topic,
)
from crossword.settings import CURRENT_AFFAIRS_FAN, ENTERTAINMENT_FAN, PERSONAS, SPORTS_FAN
from tests.examples import NEWS_DATE, a_clue, a_play, a_word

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


@pytest.mark.parametrize("order", [1, -1], ids=["oldest first", "newest first"])
def test_three_rounds_of_the_sports_fan_give_these_rates(order: int) -> None:
    goal = a_word(a_clue(Topic.SPORTS, HEADLINE, answer="GOAL"), number=1)
    nadal = a_word(a_clue(Topic.OTHER, ARTICLE_ONLY, answer="NADAL", is_name=True), number=2)
    film = a_word(a_clue(Topic.ENTERTAINMENT, HEADLINE, answer="FILM"), number=3)
    tax = a_word(a_clue(Topic.OTHER, ARTICLE_ONLY, answer="TAX"), number=4)
    vote = a_word(a_clue(Topic.CURRENT_AFFAIRS, ARTICLE_ONLY, answer="VOTE"), number=5)
    match = a_word(a_clue(Topic.SPORTS, HEADLINE, answer="MATCH"), number=1)
    coach = a_word(a_clue(Topic.SPORTS, HEADLINE, answer="COACH"), number=2)
    medal = a_word(a_clue(Topic.SPORTS, HEADLINE, answer="MEDAL"), number=1)
    gives_up = (
        Attempt(word=goal, guess="GOAL"),
        Attempt(word=nadal, guess=""),
        Attempt(word=film, guess="SONG"),
        Attempt(word=tax, guess=""),
    )
    one_of_two = (Attempt(word=match, guess="MATCH"), Attempt(word=coach, guess="REFEREE"))
    one_of_one = (Attempt(word=medal, guess="MEDAL"),)
    rounds = [
        a_round(Play(persona=SPORTS_FAN, attempts=gives_up), words=[goal, nadal, film, tax, vote]),
        a_round(Play(persona=SPORTS_FAN, attempts=one_of_two), words=[match, coach]),
        a_round(Play(persona=SPORTS_FAN, attempts=one_of_one), words=[medal]),
    ]

    scoreboard = Scoreboard.from_rounds(rounds[::order])

    assert [
        scoreboard.solve_rate(SPORTS, Topic.SPORTS, HEADLINE),
        scoreboard.solve_rate(SPORTS, Topic.ENTERTAINMENT, HEADLINE),
        scoreboard.solve_rate(SPORTS, Topic.OTHER, ARTICLE_ONLY),
        scoreboard.solve_rate(SPORTS, Topic.CURRENT_AFFAIRS, ARTICLE_ONLY),
    ] == pytest.approx([29 / 42, 8 / 21, 1 / 8, 1 / 4])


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
    puzzle = Puzzle(news_date=NEWS_DATE, words=tuple(words))
    return PuzzleResult(puzzle=puzzle, predicted_scores=(), plays=plays)
