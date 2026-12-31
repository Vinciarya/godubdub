import json
from collections.abc import Sequence
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Any, Final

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
    Puzzle,
    PuzzleResult,
    Topic,
)
from crossword.settings import PERSONAS

PROJECT: Final = Path(__file__).parent.parent
NEWS_DATE: Final = date(2026, 12, 30)
SAMPLE: Final[dict[str, Any]] = json.loads(
    (PROJECT / "sample_puzzle.json").read_text(encoding="utf-8")
)


def an_article(
    topic: Topic = Topic.SPORTS, title: str = "Town opens a park", text: str = ""
) -> Article:
    return Article(
        title=title,
        url="https://example.com/news/park",
        published_date=NEWS_DATE,
        topic=topic,
        text=text,
    )


def headline_of(topic: Topic) -> str:
    return f"Headline zorvak {topic}"


def body_of(topic: Topic) -> str:
    return f"Body quimbly {topic}"


def news_on_every_topic() -> DailyNews:
    articles = tuple(an_article(topic, headline_of(topic), body_of(topic)) for topic in Topic)
    return DailyNews(news_date=NEWS_DATE, articles=articles)


def a_clue(
    topic: Topic = Topic.SPORTS,
    is_headline_word: bool = False,
    answer: str = "PARK",
    is_name: bool = False,
) -> Clue:
    return Clue(
        article=an_article(topic),
        answer=answer,
        text="Green space",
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


def a_round(*plays: Play, words: Sequence[PlacedWord] = ()) -> PuzzleResult:
    puzzle = Puzzle(news_date=NEWS_DATE, words=tuple(words))
    return PuzzleResult(puzzle=puzzle, predicted_scores=(), plays=plays)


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


def sample_puzzle() -> Puzzle:
    return Puzzle(
        news_date=date.fromisoformat(SAMPLE["news_date"]),
        words=tuple(sample_word(entry) for entry in SAMPLE["words"]),
    )


def sample_word(entry: dict[str, Any]) -> PlacedWord:
    source = entry["source"]
    clue = a_clue(Topic(entry["topic"]), is_headline_word=True, answer=entry["answer"])
    article = replace(
        clue.article,
        title=source["title"],
        url=source["url"],
        published_date=date.fromisoformat(source["published_date"]),
    )
    return PlacedWord(
        clue=replace(clue, text=entry["clue"], article=article),
        number=int(entry["id"][:-1]),
        direction=Direction(entry["direction"]),
        row=entry["row"],
        column=entry["col"],
    )
