from dataclasses import FrozenInstanceError

import pytest

from crossword.creator.scoreboard import ClueKind, Scoreboard
from crossword.data_classes import Clue, Persona, Topic
from crossword.settings import CURRENT_AFFAIRS_FAN, ENTERTAINMENT_FAN, PERSONAS, SPORTS_FAN
from tests.examples import a_clue, a_play, a_round

SOLVED = a_clue(Topic.SPORTS, is_solved_from_headlines=True)
MISSED = a_clue(Topic.SPORTS, is_solved_from_headlines=False)


def test_with_no_plays_eight_clues_predict_four_words_for_each_persona() -> None:
    predictions = Scoreboard.from_rounds([]).predict_scores([SOLVED, MISSED] * 4)

    assert [prediction.persona_name for prediction in predictions] == [
        persona.name for persona in PERSONAS
    ]
    assert [prediction.score for prediction in predictions] == [4.0, 4.0, 4.0]


@pytest.mark.parametrize(
    ("clue", "persona", "kind"),
    [
        (SOLVED, SPORTS_FAN, ClueKind.OWN_TOPIC),
        (MISSED, SPORTS_FAN, ClueKind.OWN_TOPIC),
        (SOLVED, ENTERTAINMENT_FAN, ClueKind.TESTER_SOLVED),
        (MISSED, CURRENT_AFFAIRS_FAN, ClueKind.TESTER_MISSED),
    ],
)
def test_one_play_moves_only_the_rate_of_its_own_kind(
    clue: Clue, persona: Persona, kind: ClueKind
) -> None:
    for result, rate in (("solve", 5 / 9), ("wrong", 4 / 9)):
        scoreboard = Scoreboard.from_rounds([a_round(a_play(persona, clue, result))])

        assert scoreboard.solve_rates == dict.fromkeys(ClueKind, 1 / 2) | {kind: rate}


def test_a_predicted_score_adds_up_the_rates_of_the_clues() -> None:
    plays = [
        a_play(SPORTS_FAN, MISSED, "solve " * 8),
        a_play(ENTERTAINMENT_FAN, SOLVED, "solve " * 2),
        a_play(CURRENT_AFFAIRS_FAN, MISSED, "wrong " * 2),
    ]

    predictions = Scoreboard.from_rounds([a_round(*plays)]).predict_scores([SOLVED, MISSED])

    assert [prediction.score for prediction in predictions] == [3 / 4 + 3 / 4, 1.0, 1.0]


def test_every_round_counts_the_same_in_any_order() -> None:
    rounds = [a_round(a_play(SPORTS_FAN, MISSED, results)) for results in ("solve", "wrong " * 3)]

    assert Scoreboard.from_rounds(rounds) == Scoreboard.from_rounds(rounds[::-1])
    assert Scoreboard.from_rounds(rounds).solve_rates[ClueKind.OWN_TOPIC] == 5 / 12


def test_a_scoreboard_cannot_be_changed() -> None:
    scoreboard = Scoreboard.from_rounds([])

    with pytest.raises(FrozenInstanceError):
        scoreboard.__setattr__("solve_rates", {})
