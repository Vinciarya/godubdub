from collections.abc import Mapping
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import Final

GRID_SIZE: Final = 9


class Topic(StrEnum):
    SPORTS = "sports"
    ENTERTAINMENT = "entertainment"
    CURRENT_AFFAIRS = "current_affairs"
    OTHER = "other"


class PersonaName(StrEnum):
    SPORTS_FAN = "sports_fan"
    ENTERTAINMENT_FAN = "entertainment_fan"
    CURRENT_AFFAIRS_FAN = "current_affairs_fan"

    @property
    def label(self) -> str:
        return self.replace("_", " ")


@dataclass(frozen=True, slots=True, kw_only=True)
class Persona:
    name: PersonaName
    topic: Topic
    miss_limit: int


class Direction(StrEnum):
    ACROSS = "across"
    DOWN = "down"


@dataclass(frozen=True, slots=True, kw_only=True)
class Article:
    title: str
    url: str
    published_date: date
    topic: Topic
    text: str


@dataclass(frozen=True, slots=True, kw_only=True)
class DailyNews:
    news_date: date
    articles: tuple[Article, ...]


@dataclass(frozen=True, slots=True, kw_only=True)
class Clue:
    article: Article
    answer: str
    text: str
    is_name: bool
    is_solved_from_headlines: bool = False
    hint: str

    @property
    def topic(self) -> Topic:
        return self.article.topic


@dataclass(frozen=True, slots=True, kw_only=True)
class PlacedWord:
    clue: Clue
    number: int
    direction: Direction
    row: int
    column: int

    @property
    def id(self) -> str:
        return f"{self.number}{self.direction[0].upper()}"

    @property
    def cells(self) -> tuple[tuple[int, int], ...]:
        steps = range(len(self.clue.answer))
        match self.direction:
            case Direction.ACROSS:
                return tuple((self.row, self.column + step) for step in steps)
            case Direction.DOWN:
                return tuple((self.row + step, self.column) for step in steps)

    @property
    def letters(self) -> Mapping[tuple[int, int], str]:
        return dict(zip(self.cells, self.clue.answer, strict=True))


@dataclass(frozen=True, slots=True, kw_only=True)
class Puzzle:
    news_date: date
    words: tuple[PlacedWord, ...]

    @property
    def rows(self) -> tuple[str, ...]:
        letters = {cell: letter for word in self.words for cell, letter in word.letters.items()}
        positions = range(1, GRID_SIZE + 1)
        return tuple(
            "".join(letters.get((row, column), "#") for column in positions) for row in positions
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class Attempt:
    word: PlacedWord
    guess: str

    @property
    def is_correct(self) -> bool:
        return self.guess == self.word.clue.answer


@dataclass(frozen=True, slots=True, kw_only=True)
class Play:
    persona: Persona
    attempts: tuple[Attempt, ...]

    @property
    def words_solved(self) -> int:
        return len({attempt.word for attempt in self.attempts if attempt.is_correct})

    @property
    def gave_up(self) -> bool:
        latest = self.attempts[-self.persona.miss_limit :]
        return len(latest) == self.persona.miss_limit and not any(
            attempt.is_correct for attempt in latest
        )


@dataclass(frozen=True, slots=True, kw_only=True)
class PredictedScore:
    persona_name: PersonaName
    score: float


@dataclass(frozen=True, slots=True, kw_only=True)
class PuzzleResult:
    puzzle: Puzzle
    predicted_scores: tuple[PredictedScore, ...]
    plays: tuple[Play, ...]
