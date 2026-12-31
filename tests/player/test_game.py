import re
from collections.abc import Callable
from dataclasses import replace
from datetime import date
from typing import Any, cast

import pytest

from check_puzzle import check
from crossword.ai_client import AIClient, AIRequestError
from crossword.data_classes import DailyNews, Direction, Persona, Play, Puzzle, Topic
from crossword.player.game import Guess, OpenClue, ask_for_guesses, play_puzzle
from crossword.settings import ENTERTAINMENT_FAN, PERSONAS, SPORTS_FAN
from tests.examples import (
    NEWS_DATE,
    SAMPLE,
    a_clue,
    a_word,
    body_of,
    headline_of,
    news_on_every_topic,
    sample_plays,
    sample_puzzle,
)

OPEN_CLUES = [
    OpenClue(word_id="1D", text="Film preview", letters="_______"),
    OpenClue(word_id="3A", text="Set of songs", letters="A____"),
]
READING = "Headline zorvak"
MOST_REQUESTS = 24


def test_guesses_come_back_in_order_without_spaces_and_in_capitals() -> None:
    ai = FakeAI(reply_with(("3A", " album "), ("1D", "")))

    guesses = ask_for_guesses(OPEN_CLUES, READING, ai.client)

    assert guesses == [Guess(word_id="3A", text="ALBUM"), Guess(word_id="1D", text="")]


def test_the_prompt_starts_with_the_reading_and_lists_the_open_clues() -> None:
    ai = FakeAI(reply_with(("1D", "")))

    ask_for_guesses(OPEN_CLUES, READING, ai.client)

    assert ai.prompts[0].startswith(READING)
    assert "1D, 7 letters, _______: Film preview" in ai.prompts[0]
    assert "3A, 5 letters, A____: Set of songs" in ai.prompts[0]


@pytest.mark.parametrize(
    "reply",
    [
        {"guesses": []},
        {"guesses": "ALBUM"},
        {"guesses": ["ALBUM"]},
        {"guesses": [{"word": "1D", "guess": "TRAILER"}, {"word": "3A"}]},
        {"guesses": [{"word": "3A"}]},
        {"guesses": [{"guess": "ALBUM"}]},
        {"guesses": [{"word": "3A", "guess": None}]},
        {"guesses": [{"word": ["3A"], "guess": "ALBUM"}]},
        {"guesses": [{"word": "3A", "guess": "ALBUM", "why": "news"}]},
        {"guesses": [{"word": "3A", "guess": "ALBUM"}], "note": "done"},
        {"guesses": [{"word": "9A", "guess": "ALBUM"}]},
        {"guesses": [{"word": "3A", "guess": "ALBUM"}, {"word": "3A", "guess": "ALOUD"}]},
    ],
)
def test_a_bad_reply_is_asked_for_three_times_and_then_is_an_error(
    reply: dict[str, Any],
) -> None:
    ai = FakeAI(lambda prompt: reply)

    with pytest.raises(AIRequestError, match="1D, 3A"):
        ask_for_guesses(OPEN_CLUES, READING, ai.client)

    assert len(ai.prompts) == 3


def test_a_good_reply_after_a_bad_one_is_used() -> None:
    ai = FakeAI(script(reply_with(), reply_with(("1D", "TRAILER"))))

    assert ask_for_guesses(OPEN_CLUES, READING, ai.client) == [Guess(word_id="1D", text="TRAILER")]


def test_dubdubs_sample_plays_can_be_played_again() -> None:
    plays = [
        play_puzzle(
            sample_puzzle(), sample.persona, news_on_every_topic(), FakeAI(replays(sample)).client
        )
        for sample in sample_plays()
    ]
    entries = [as_entry(play) for play in plays]

    assert entries == SAMPLE["plays"]
    assert check(SAMPLE | {"plays": entries}) == []


def test_after_a_miss_the_rest_of_the_reply_is_dropped() -> None:
    ai = FakeAI(
        script(
            reply_with(("2D", "WICKED"), ("5D", "MEDAL")),
            reply_with(("3A", "")),
        )
    )

    play = play_puzzle(sample_puzzle(), SPORTS_FAN, news_on_every_topic(), ai.client)

    assert attempted(play)[:2] == [("2D", "WICKED"), ("3A", "")]


def test_a_later_guess_that_no_longer_fits_is_dropped() -> None:
    ai = FakeAI(script(reply_with(("1D", "TRAILER"), ("3A", "OLIVE")), reply_with(("2D", ""))))

    play = play_puzzle(sample_puzzle(), SPORTS_FAN, news_on_every_topic(), ai.client)

    assert attempted(play)[:2] == [("1D", "TRAILER"), ("2D", "")]


@pytest.mark.parametrize("too_long_or_short", ["ALBUMS", "ALBU"])
def test_a_later_guess_of_the_wrong_length_is_dropped(too_long_or_short: str) -> None:
    ai = FakeAI(
        script(reply_with(("2D", "WICKET"), ("3A", too_long_or_short)), reply_with(("4D", "")))
    )

    play = play_puzzle(sample_puzzle(), SPORTS_FAN, news_on_every_topic(), ai.client)

    assert attempted(play)[:2] == [("2D", "WICKET"), ("4D", "")]


def test_the_first_guess_of_a_reply_is_played_even_if_it_does_not_fit() -> None:
    ai = FakeAI(script(reply_with(("1D", "TRAILER")), reply_with(("3A", "OLIVE"))))

    play = play_puzzle(sample_puzzle(), SPORTS_FAN, news_on_every_topic(), ai.client)

    assert attempted(play)[:2] == [("1D", "TRAILER"), ("3A", "OLIVE")]


@pytest.mark.parametrize("miss", ["TRAINER", ""], ids=["wrong", "blank"])
def test_only_a_correct_word_shows_its_letters_in_the_words_that_cross_it(miss: str) -> None:
    ai = FakeAI(
        script(
            reply_with(("1D", miss)),
            reply_with(("3A", "ALBUM")),
            reply_with(("2D", "")),
        )
    )

    play_puzzle(sample_puzzle(), SPORTS_FAN, news_on_every_topic(), ai.client)

    assert "3A, 5 letters, _____:" in ai.prompts[1]
    assert "4D, 6 letters, ______:" in ai.prompts[1]
    assert "4D, 6 letters, B_____:" in ai.prompts[2]


def test_a_blank_guess_after_a_correct_one_is_asked_again_and_a_blank_first_is_a_miss() -> None:
    ai = FakeAI(
        script(reply_with(("1D", "TRAILER"), ("3A", ""), ("2D", "WICKET")), reply_with(("3A", "")))
    )

    play = play_puzzle(sample_puzzle(), SPORTS_FAN, news_on_every_topic(), ai.client)

    assert "3A, 5 letters, A____:" in ai.prompts[1]
    assert attempted(play)[:2] == [("1D", "TRAILER"), ("3A", "")]


@pytest.mark.parametrize("persona", PERSONAS, ids=lambda persona: persona.name)
def test_every_prompt_of_a_play_holds_what_the_persona_reads(persona: Persona) -> None:
    for prompt in prompts_for(sample_puzzle(), persona, news_on_every_topic()):
        assert [topic for topic in Topic if headline_of(topic) not in prompt] == []
        assert body_of(persona.topic) in prompt


@pytest.mark.parametrize("persona", PERSONAS, ids=lambda persona: persona.name)
def test_a_persona_stops_at_its_miss_limit(persona: Persona) -> None:
    ai = FakeAI(guesses_nothing)

    play = play_puzzle(sample_puzzle(), persona, news_on_every_topic(), ai.client)

    assert (len(play.attempts), play.gave_up) == (persona.miss_limit, True)
    assert len(ai.prompts) == persona.miss_limit


def test_a_solved_word_starts_the_count_of_misses_again() -> None:
    ai = FakeAI(
        script(
            reply_with(("1D", "")),
            reply_with(("2D", "")),
            reply_with(("3A", "ALBUM")),
            guesses_nothing,
        )
    )

    play = play_puzzle(sample_puzzle(), SPORTS_FAN, news_on_every_topic(), ai.client)

    assert len(play.attempts) == 6


def test_the_play_ends_when_every_word_has_been_tried() -> None:
    every_answer = [(word.id, word.clue.answer) for word in sample_puzzle().words]
    ai = FakeAI(reply_with(*every_answer))

    play = play_puzzle(sample_puzzle(), SPORTS_FAN, news_on_every_topic(), ai.client)

    assert (play.words_solved, len(play.attempts), len(ai.prompts)) == (8, 8, 1)


@pytest.mark.parametrize(
    "replies_before_the_failure", [[], [("1D", "TRAILER")]], ids=["at once", "during the play"]
)
def test_an_ai_failure_stops_the_play(replies_before_the_failure: list[tuple[str, str]]) -> None:
    good = [reply_with(guess) for guess in replies_before_the_failure]
    ai = FakeAI(script(*good, fails))

    with pytest.raises(AIRequestError, match="provider is down"):
        play_puzzle(sample_puzzle(), SPORTS_FAN, news_on_every_topic(), ai.client)

    assert len(ai.prompts) == len(good) + 1


def test_nothing_is_remembered_between_plays() -> None:
    first, second = FakeAI(guesses_nothing), FakeAI(guesses_nothing)

    play_puzzle(sample_puzzle(), SPORTS_FAN, news_on_every_topic(), first.client)
    play_puzzle(sample_puzzle(), SPORTS_FAN, news_on_every_topic(), second.client)

    assert first.prompts == second.prompts


def test_letters_of_unsolved_words_never_change_what_the_player_sees() -> None:
    other_letters = with_answers(sample_puzzle(), {"4D": "BONNET", "6D": "AARAAR"})

    assert prompts_for(other_letters) == prompts_for(sample_puzzle())


def test_the_order_of_the_words_never_changes_what_the_player_sees() -> None:
    reordered = replace(sample_puzzle(), words=sample_puzzle().words[::-1])

    assert prompts_for(reordered) == prompts_for(sample_puzzle())


def test_words_that_share_a_number_are_listed_across_first() -> None:
    down_then_across = (a_word(a_clue(), Direction.DOWN), a_word(a_clue(), Direction.ACROSS))
    puzzle = Puzzle(news_date=NEWS_DATE, words=down_then_across)
    ai = FakeAI(reply_with(("1A", "PARK"), ("1D", "PARK")))

    play_puzzle(puzzle, SPORTS_FAN, news_on_every_topic(), ai.client)

    assert ai.prompts[0].index("1A, 4 letters") < ai.prompts[0].index("1D, 4 letters")


def test_what_the_creator_knows_about_a_clue_never_changes_what_the_player_sees() -> None:
    puzzle = sample_puzzle()
    words = tuple(
        replace(
            word,
            clue=replace(
                word.clue,
                article=replace(
                    word.clue.article,
                    title="Plimsor",
                    url="https://example.com/plimsor",
                    published_date=date(2000, 1, 1),
                    topic=Topic.OTHER,
                    text="Plimsor",
                ),
                supporting_sentence="Plimsor",
                is_name=True,
                is_headline_word=True,
            ),
        )
        for word in puzzle.words
    )

    assert prompts_for(replace(puzzle, words=words)) == prompts_for(puzzle)


@pytest.mark.parametrize("persona", PERSONAS, ids=lambda persona: persona.name)
def test_text_a_persona_may_not_read_never_changes_what_it_sees(persona: Persona) -> None:
    news = news_on_every_topic()
    other_text = replace(
        news,
        articles=tuple(
            article if article.topic == persona.topic else replace(article, text="Plimsor " * 40)
            for article in news.articles
        ),
    )

    assert prompts_for(sample_puzzle(), persona, other_text) == prompts_for(
        sample_puzzle(), persona, news
    )


class FakeAI:
    def __init__(self, answer: Callable[[str], dict[str, Any]]) -> None:
        self.answer = answer
        self.prompts: list[str] = []
        self.client = cast(AIClient, self)

    def ask(self, prompt: str, field: str) -> dict[str, Any]:
        assert field == "guesses"
        self.prompts.append(prompt)
        assert len(self.prompts) <= MOST_REQUESTS, "the play is not moving forward"
        return self.answer(prompt)


def reply_with(*guesses: tuple[str, str]) -> Callable[[str], dict[str, Any]]:
    entries = [{"word": word_id, "guess": text} for word_id, text in guesses]
    return lambda prompt: {"guesses": entries}


def script(*answers: Callable[[str], dict[str, Any]]) -> Callable[[str], dict[str, Any]]:
    waiting = list(answers)

    def answer(prompt: str) -> dict[str, Any]:
        return waiting.pop(0)(prompt) if waiting else guesses_nothing(prompt)

    return answer


def guesses_nothing(prompt: str) -> dict[str, Any]:
    first_open = re.findall(r"^(\w+), \d+ letters", prompt, re.MULTILINE)[0]
    return {"guesses": [{"word": first_open, "guess": ""}]}


def fails(prompt: str) -> dict[str, Any]:
    raise AIRequestError("the provider is down")


def replays(play: Play) -> Callable[[str], dict[str, Any]]:
    def answer(prompt: str) -> dict[str, Any]:
        return {
            "guesses": [
                {"word": attempt.word.id, "guess": attempt.guess}
                for attempt in play.attempts
                if f"\n{attempt.word.id}, " in prompt
            ]
        }

    return answer


def prompts_for(
    puzzle: Puzzle, persona: Persona = ENTERTAINMENT_FAN, news: DailyNews | None = None
) -> list[str]:
    sample = sample_plays()[PERSONAS.index(persona)]
    ai = FakeAI(replays(sample))
    play_puzzle(puzzle, persona, news or news_on_every_topic(), ai.client)
    return ai.prompts


def with_answers(puzzle: Puzzle, answers: dict[str, str]) -> Puzzle:
    words = tuple(
        replace(word, clue=replace(word.clue, answer=answers.get(word.id, word.clue.answer)))
        for word in puzzle.words
    )
    return replace(puzzle, words=words)


def attempted(play: Play) -> list[tuple[str, str]]:
    return [(attempt.word.id, attempt.guess) for attempt in play.attempts]


def as_entry(play: Play) -> dict[str, Any]:
    return {
        "persona": play.persona.name,
        "attempts": [{"word": word_id, "guess": text} for word_id, text in attempted(play)],
        "gave_up": play.gave_up,
        "words_solved": play.words_solved,
    }
