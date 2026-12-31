import pytest

from crossword.creator import grid
from crossword.creator.improve import CreatorMemory, describe_change, improve_creator
from crossword.data_classes import Clue, PersonaName, PuzzleResult, Topic
from crossword.settings import PERSONAS, SPORTS_FAN
from tests.creator.test_scoreboard import a_round
from tests.examples import a_clue, a_play, a_word, sample_plays, sample_puzzle

SPORTS = PersonaName.SPORTS_FAN
ENTERTAINMENT = PersonaName.ENTERTAINMENT_FAN
CURRENT_AFFAIRS = PersonaName.CURRENT_AFFAIRS_FAN
HEADLINE = True
ARTICLE_ONLY = False


@pytest.mark.parametrize(
    ("persona", "topic", "rate"),
    [
        (SPORTS, Topic.SPORTS, 43 / 52),
        (SPORTS, Topic.ENTERTAINMENT, 28 / 39),
        (SPORTS, Topic.CURRENT_AFFAIRS, 17 / 52),
        (ENTERTAINMENT, Topic.SPORTS, 43 / 52),
        (ENTERTAINMENT, Topic.ENTERTAINMENT, 23 / 26),
        (ENTERTAINMENT, Topic.CURRENT_AFFAIRS, 17 / 52),
        (CURRENT_AFFAIRS, Topic.SPORTS, 43 / 52),
        (CURRENT_AFFAIRS, Topic.ENTERTAINMENT, 5 / 13),
        (CURRENT_AFFAIRS, Topic.CURRENT_AFFAIRS, 43 / 52),
        (SPORTS, Topic.OTHER, 17 / 26),
    ],
)
def test_the_sample_plays_teach_these_headline_word_rates(
    persona: PersonaName, topic: Topic, rate: float
) -> None:
    memory = improve_creator([sample_round()])

    assert memory.scoreboard.solve_rate(persona, topic, HEADLINE) == pytest.approx(rate)
    assert memory.scoreboard.solve_rate(persona, topic, ARTICLE_ONLY) == 1 / 2


def test_every_round_is_counted_once_however_often_the_creator_rebuilds() -> None:
    rounds = [sample_round(), sample_round()]

    improve_creator(rounds)
    memory = improve_creator(rounds)

    assert memory.scoreboard.solve_rate(SPORTS, Topic.CURRENT_AFFAIRS, HEADLINE) == pytest.approx(
        11 / 50
    )


def test_every_printed_answer_is_used_once_even_if_nobody_tried_it() -> None:
    park, goal, film = (a_word(a_clue(answer=answer)) for answer in ("PARK", "GOAL", "FILM"))
    first = a_round(a_play(SPORTS_FAN, park.clue, "solve"), words=[park, goal])
    second = a_round(words=[goal, film])

    memory = improve_creator([first, second])

    assert memory.used_answers == {"PARK", "GOAL", "FILM"}


def test_after_a_round_that_was_too_hard_the_next_grid_is_all_headline_words(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    memory = improve_creator([a_round_of(ARTICLE_ONLY, "miss " * 8)])

    assert headline_words_in_the_next_grid(memory, monkeypatch) == 8


def test_after_a_round_that_was_too_easy_the_next_grid_has_fewer_headline_words(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    memory = improve_creator([a_round_of(HEADLINE, "solve " * 8)])

    assert headline_words_in_the_next_grid(memory, monkeypatch) in (3, 4)


def test_the_first_change_names_the_three_rates_that_moved_most() -> None:
    sentence = describe_change(improve_creator([]), improve_creator([sample_round()]))

    assert sentence == (
        "Estimated solve rates that changed most: "
        "the entertainment fan on headline words from entertainment news rose from 50% to 88%; "
        "the sports fan on headline words from sports news rose from 50% to 83%; "
        "the entertainment fan on headline words from sports news rose from 50% to 83%."
    )


@pytest.mark.parametrize(
    ("is_headline_word", "kind"), [(HEADLINE, "headline"), (ARTICLE_ONLY, "article-only")]
)
def test_a_rate_that_falls_is_said_to_fall(is_headline_word: bool, kind: str) -> None:
    clue = a_clue(Topic.CURRENT_AFFAIRS, is_headline_word)
    missed = a_round(a_play(SPORTS_FAN, clue, "miss"))

    sentence = describe_change(improve_creator([]), improve_creator([missed]))

    assert sentence.startswith(
        "Estimated solve rates that changed most: "
        f"the sports fan on {kind} words from current affairs news fell from 50% to 22%; "
    )


@pytest.mark.parametrize("extra_solves", [0, 1])
def test_a_change_too_small_to_show_is_not_named(extra_solves: int) -> None:
    clue = a_clue(Topic.SPORTS, HEADLINE)
    before = a_round(a_play(SPORTS_FAN, clue, "solve " * 200))
    after = a_round(a_play(SPORTS_FAN, clue, "solve " * extra_solves))

    sentence = describe_change(improve_creator([before]), improve_creator([before, after]))

    assert sentence == "No estimated solve rate changed, to the nearest percent."


def sample_round() -> PuzzleResult:
    return a_round(*sample_plays(), words=sample_puzzle().words)


def a_round_of(is_headline_word: bool, results: str) -> PuzzleResult:
    clue = a_clue(Topic.SPORTS, is_headline_word)
    return a_round(*(a_play(persona, clue, results) for persona in PERSONAS))


def headline_words_in_the_next_grid(memory: CreatorMemory, monkeypatch: pytest.MonkeyPatch) -> int:
    monkeypatch.setattr(grid, "TRIES", 100)
    headline = "TRAILER WICKET ALBUM BUDGET MEDAL MERGER ACTOR SINGER CAT CATTLE ELECTION STADIUM"
    headline += " FILM MARKET COACH SENATE CONCERT GOAL TAX ORBIT"
    article_only = "PILOT ROBOT CINEMA HARBOR TROPHY LEAGUE REFORM SUMMIT"
    clues: list[Clue] = [a_clue(Topic.SPORTS, HEADLINE, answer) for answer in headline.split()]
    clues += [a_clue(Topic.SPORTS, ARTICLE_ONLY, answer) for answer in article_only.split()]
    words = grid.build_grid(clues, memory.scoreboard, seed=1)
    return sum(word.clue.is_headline_word for word in words)
