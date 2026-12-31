from datetime import date
from pathlib import Path
from typing import Final

from crossword.data_classes import (
    Article,
    Attempt,
    Clue,
    Direction,
    Persona,
    PlacedWord,
    Play,
    Topic,
)

PROJECT: Final = Path(__file__).parent.parent
NEWS_DATE: Final = date(2026, 12, 30)


def a_clue(
    topic: Topic = Topic.SPORTS,
    is_headline_word: bool = False,
    answer: str = "PARK",
    is_name: bool = False,
) -> Clue:
    article = Article(
        title="Town opens a park",
        url="https://example.com/news/park",
        published_date=NEWS_DATE,
        topic=topic,
        text="",
    )
    return Clue(
        article=article,
        answer=answer,
        text="Green space",
        supporting_sentence="",
        is_name=is_name,
        is_headline_word=is_headline_word,
    )


def a_word(clue: Clue, direction: Direction = Direction.ACROSS, number: int = 1) -> PlacedWord:
    return PlacedWord(clue=clue, number=number, direction=direction, row=1, column=1)


def a_play(persona: Persona, clue: Clue, results: str) -> Play:
    guesses = {"solve": clue.answer, "wrong": "DARK", "miss": ""}
    attempts = tuple(
        Attempt(word=a_word(clue), guess=guesses[result]) for result in results.split()
    )
    return Play(persona=persona, attempts=attempts)
