import pytest

from crossword.creator import grid
from crossword.creator.improve import CreatorMemory, describe_change, improve_creator
from crossword.data_classes import PuzzleResult, Topic
from crossword.settings import CURRENT_AFFAIRS_FAN, ENTERTAINMENT_FAN, SPORTS_FAN
from tests.examples import a_clue, a_play, a_round, a_word


def test_every_printed_answer_is_used_once_even_if_nobody_tried_it() -> None:
    park, goal, film, song = (
        a_word(a_clue(answer=answer)) for answer in ("PARK", "GOAL", "FILM", "SONG")
    )
    first = a_round(a_play(SPORTS_FAN, park.clue, "solve"), words=[park, goal])
    second = a_round(words=[goal, film])
    third = a_round(words=[song])

    memory = improve_creator([first, second, third])

    assert memory.used_answers == {"PARK", "GOAL", "FILM", "SONG"}


def test_after_hard_rounds_the_next_grid_has_more_clues_the_tester_solved(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    learned = improve_creator([a_round_where_the_tester_was_right()])

    before = solved_clues_in_the_next_grids(improve_creator([]), monkeypatch)
    after = solved_clues_in_the_next_grids(learned, monkeypatch)

    assert after > before


def test_a_change_names_every_rate() -> None:
    learned = improve_creator([a_round_where_the_tester_was_right()])

    assert describe_change(improve_creator([]), learned) == (
        "Estimated solve rates: clues from the fan's own topic went from 50% to 75%; "
        "other clues that the headline tester solved went from 50% to 75%; "
        "other clues that the headline tester missed went from 50% to 25%."
    )


def a_round_where_the_tester_was_right() -> PuzzleResult:
    solved, missed = (a_clue(Topic.SPORTS, is_solved) for is_solved in (True, False))
    return a_round(
        a_play(SPORTS_FAN, missed, "solve " * 8),
        a_play(ENTERTAINMENT_FAN, solved, "solve " * 8),
        a_play(CURRENT_AFFAIRS_FAN, missed, "miss " * 8),
    )


def solved_clues_in_the_next_grids(memory: CreatorMemory, monkeypatch: pytest.MonkeyPatch) -> int:
    monkeypatch.setattr(grid, "TRIES", 30)
    solved = "TRAILER WICKET ALBUM BUDGET MEDAL MERGER ACTOR SINGER CAT CATTLE ELECTION STADIUM"
    missed = "PILOT ROBOT CINEMA HARBOR TROPHY LEAGUE REFORM SUMMIT"
    clues = [a_clue(Topic.OTHER, True, answer) for answer in solved.split()]
    clues += [a_clue(Topic.OTHER, False, answer) for answer in missed.split()]
    grids = [grid.build_grid(clues, memory.scoreboard, seed) for seed in range(6)]
    return sum(word.clue.is_solved_from_headlines for words in grids for word in words)
