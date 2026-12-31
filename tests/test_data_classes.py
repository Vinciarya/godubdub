import json
from dataclasses import FrozenInstanceError, fields, replace
from datetime import date
from pathlib import Path
from typing import Any, Final

import pytest

from check_puzzle import SIZE
from crossword.data_classes import (
    Article,
    Attempt,
    Clue,
    DailyNews,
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
from crossword.settings import PERSONAS, SPORTS_FAN

PROJECT: Final = Path(__file__).parent.parent
SAMPLE: Final[dict[str, Any]] = json.loads(
    (PROJECT / "sample_puzzle.json").read_text(encoding="utf-8")
)


def test_the_sample_grid_is_built_from_its_words() -> None:
    assert list(sample_puzzle().rows) == SAMPLE["grid"]


def test_the_grid_is_as_large_as_dubdubs_checker_expects() -> None:
    rows = Puzzle(news_date=date(2026, 12, 30), words=()).rows

    assert [len(row) for row in rows] == [SIZE] * SIZE


def test_a_word_id_is_its_number_and_the_first_letter_of_its_direction() -> None:
    assert [word.id for word in sample_puzzle().words] == [word["id"] for word in SAMPLE["words"]]


def test_a_clue_has_the_topic_of_its_article() -> None:
    assert [word.clue.topic for word in sample_puzzle().words] == [
        word["topic"] for word in SAMPLE["words"]
    ]


def test_the_sample_plays_solve_as_many_words_as_the_file_says() -> None:
    assert [play.words_solved for play in sample_plays()] == [
        play["words_solved"] for play in SAMPLE["plays"]
    ]


def test_the_sample_plays_give_up_when_the_file_says() -> None:
    assert [play.gave_up for play in sample_plays()] == [
        play["gave_up"] for play in SAMPLE["plays"]
    ]


@pytest.mark.parametrize(
    "guess", ["", "MEDAL", "wicket", "WICK", "WICKETS", "CKET", " WICKET ", "TICKEW"]
)
def test_a_guess_that_is_not_exactly_the_answer_is_a_miss(guess: str) -> None:
    assert not Attempt(word=the_word_wicket(), guess=guess).is_correct


@pytest.mark.parametrize("persona", PERSONAS, ids=lambda persona: persona.name)
def test_a_persona_gives_up_at_its_miss_limit(persona: Persona) -> None:
    assert a_play(persona, "miss " * persona.miss_limit).gave_up


@pytest.mark.parametrize("persona", PERSONAS, ids=lambda persona: persona.name)
def test_a_persona_plays_on_one_miss_short_of_its_limit(persona: Persona) -> None:
    assert not a_play(persona, "miss " * (persona.miss_limit - 1)).gave_up


def test_a_persona_has_still_given_up_one_miss_past_its_limit() -> None:
    assert a_play(SPORTS_FAN, "miss " * (SPORTS_FAN.miss_limit + 1)).gave_up


def test_wrong_guesses_count_as_misses() -> None:
    assert a_play(SPORTS_FAN, "wrong wrong wrong").gave_up


@pytest.mark.parametrize("results", ["miss solve miss", "miss miss solve miss miss"])
def test_a_solved_word_starts_the_count_of_misses_again(results: str) -> None:
    assert not a_play(SPORTS_FAN, results).gave_up


def test_a_word_solved_twice_counts_once() -> None:
    assert a_play(SPORTS_FAN, "solve solve").words_solved == 1


def test_words_that_share_a_number_count_as_two() -> None:
    across = a_first_word("PARK", Direction.ACROSS)
    down = a_first_word("POLL", Direction.DOWN)
    attempts = (Attempt(word=across, guess="PARK"), Attempt(word=down, guess="POLL"))

    assert Play(persona=SPORTS_FAN, attempts=attempts).words_solved == 2


def test_predicted_scores_stay_the_same_when_the_callers_estimates_change() -> None:
    estimates = {PersonaName.SPORTS_FAN: 5.5}
    result = PuzzleResult(
        puzzle=sample_puzzle(),
        predicted_scores=tuple(
            PredictedScore(persona_name=name, score=score) for name, score in estimates.items()
        ),
        plays=(),
    )

    estimates.clear()

    assert result.predicted_scores == (
        PredictedScore(persona_name=PersonaName.SPORTS_FAN, score=5.5),
    )


def test_no_data_class_can_be_changed() -> None:
    assert [type_name(value) for value in one_of_each_data_class() if can_be_changed(value)] == []


def test_no_data_class_accepts_new_attributes() -> None:
    assert [
        type_name(value) for value in one_of_each_data_class() if hasattr(value, "__dict__")
    ] == []


def one_of_each_data_class() -> list[object]:
    puzzle = sample_puzzle()
    word = puzzle.words[0]
    play = sample_plays()[0]
    score = PredictedScore(persona_name=PersonaName.SPORTS_FAN, score=5.5)
    return [
        word.clue.article,
        DailyNews(news_date=puzzle.news_date, articles=(word.clue.article,)),
        word.clue,
        word,
        puzzle,
        play.persona,
        play.attempts[0],
        play,
        score,
        PuzzleResult(puzzle=puzzle, predicted_scores=(score,), plays=(play,)),
    ]


def can_be_changed(value: Any) -> bool:
    try:
        setattr(value, fields(value)[0].name, None)
    except FrozenInstanceError:
        return False
    return True


def type_name(value: object) -> str:
    return type(value).__name__


def a_play(persona: Persona, results: str) -> Play:
    guesses = {"solve": "WICKET", "wrong": "MEDAL", "miss": ""}
    attempts = tuple(
        Attempt(word=the_word_wicket(), guess=guesses[result]) for result in results.split()
    )
    return Play(persona=persona, attempts=attempts)


def sample_plays() -> list[Play]:
    words = {word.id: word for word in sample_puzzle().words}
    personas = {persona.name: persona for persona in PERSONAS}
    return [
        Play(
            persona=personas[PersonaName(play["persona"])],
            attempts=tuple(
                Attempt(word=words[attempt["word"]], guess=attempt["guess"])
                for attempt in play["attempts"]
            ),
        )
        for play in SAMPLE["plays"]
    ]


def the_word_wicket() -> PlacedWord:
    return sample_puzzle().words[1]


def a_first_word(answer: str, direction: Direction) -> PlacedWord:
    word = the_word_wicket()
    clue = replace(word.clue, answer=answer)
    return replace(word, clue=clue, number=1, direction=direction, row=1, column=1)


def sample_puzzle() -> Puzzle:
    return Puzzle(
        news_date=date.fromisoformat(SAMPLE["news_date"]),
        words=tuple(sample_word(entry) for entry in SAMPLE["words"]),
    )


def sample_word(entry: dict[str, Any]) -> PlacedWord:
    article = Article(
        title=entry["source"]["title"],
        url=entry["source"]["url"],
        published_date=date.fromisoformat(entry["source"]["published_date"]),
        topic=Topic(entry["topic"]),
        text="",
    )
    clue = Clue(
        article=article,
        answer=entry["answer"],
        text=entry["clue"],
        supporting_sentence="",
        is_name=False,
        is_headline_word=False,
    )
    return PlacedWord(
        clue=clue,
        number=int(entry["id"][:-1]),
        direction=Direction(entry["direction"]),
        row=entry["row"],
        column=entry["col"],
    )
