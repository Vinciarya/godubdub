import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import date
from pathlib import Path
from typing import Any, Final, cast

from crossword.ai_client import AIClient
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
from crossword.loop.rounds import Run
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
    is_solved_from_headlines: bool = False,
    answer: str = "PARK",
    is_name: bool = False,
) -> Clue:
    return Clue(
        article=an_article(topic),
        answer=answer,
        text="Green space",
        hint="Where children play",
        is_name=is_name,
        is_solved_from_headlines=is_solved_from_headlines,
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
    clue = a_clue(Topic(entry["topic"]), is_solved_from_headlines=True, answer=entry["answer"])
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


DAY_WORDS: Final = (
    "TRAILER WICKET ALBUM BUDGET MEDAL MERGER ACTOR SINGER TEAM ARENA COACH RECORD TOUR VOTE",
    "TRAIN STONE RIVER NIGHT EARTH HORSE TIGER PLANE HEART NORTH SNAKE OCEAN TRADE PAINT",
    "LEMON APPLE MELON OLIVE MANGO GRAPE PEACH BEAN PEAR PLUM DATE LIME ONION PASTA",
)
_TOPICS_WITH_CLUES: Final = (Topic.SPORTS, Topic.ENTERTAINMENT, Topic.CURRENT_AFFAIRS)


def news_of(news_date: date, words: str) -> DailyNews:
    answers = words.split()
    articles = tuple(
        an_article(topic, f"News {topic}", " ".join(answers[start::3]).lower())
        for start, topic in enumerate(_TOPICS_WITH_CLUES)
    )
    return DailyNews(
        news_date=news_date,
        articles=tuple(replace(article, published_date=news_date) for article in articles),
    )


def a_run(folder: Path, ai: "AnsweringAI", words: Mapping[date, str]) -> Run:
    return Run(
        load_news=lambda news_date: news_of(news_date, words[news_date]),
        creator_ai=ai.client,
        player_ai=ai.client,
        data_folder=folder / "data",
        results_folder=folder / "results",
    )


class AnsweringAI:
    def __init__(
        self,
        first_batch: int = 9,
        stop_after: int | None = None,
        stop_with: BaseException | None = None,
        silent_on_retry: Topic | None = None,
    ) -> None:
        self.prompts: list[str] = []
        self.fields: list[str] = []
        self.first_batch = first_batch
        self.stop_after = stop_after
        self.stop_with = stop_with or KeyboardInterrupt()
        self.silent_on_retry = silent_on_retry

    @property
    def client(self) -> AIClient:
        return cast(AIClient, self)

    def ask(self, prompt: str, field: str) -> dict[str, Any]:
        if len(self.prompts) == self.stop_after:
            raise self.stop_with
        self.prompts.append(prompt)
        self.fields.append(field)
        match field:
            case "clues":
                return {"clues": self._clues(prompt)}
            case "solutions":
                return {"solutions": _solutions(prompt)}
            case _ if "<headlines>" in prompt:
                return {"guesses": _headline_guesses(prompt)}
            case _:
                return {"guesses": _guesses(prompt)}

    def _clues(self, prompt: str) -> list[dict[str, Any]]:
        known = {word for words in DAY_WORDS for word in words.split()}
        entries = []
        for line in prompt.splitlines():
            words = line.upper().split()
            if words and set(words) <= known:
                if not re.search(rf"\b{words[0]},|, {words[0]}\b", prompt):
                    words = words[: self.first_batch]
                elif f"News {self.silent_on_retry}" in prompt:
                    return []
                entries += [
                    {
                        "article": 1,
                        "answer": word,
                        "clue": _riddle(word),
                        "hint": "An easier clue",
                        "is_name": False,
                    }
                    for word in words
                ]
        return entries


def _riddle(word: str) -> str:
    return "Riddle " + " ".join(str(ord(letter)) for letter in word)


def _solved(riddle: str) -> str:
    return "".join(chr(int(code)) for code in riddle.split()[1:])


def _solutions(prompt: str) -> list[dict[str, Any]]:
    return [
        {
            "number": int(number),
            "answer": _solved(riddle),
            "other_answers": [],
            "is_supported": True,
        }
        for number, riddle in re.findall(r"^(\d+)\. .*: (Riddle.*)$", prompt, re.MULTILINE)
    ]


def _headline_guesses(prompt: str) -> list[dict[str, Any]]:
    numbers = re.findall(r"^(\d+)\. .*: Riddle", prompt, re.MULTILINE)
    return [{"number": int(number), "answer": ""} for number in numbers]


def _guesses(prompt: str) -> list[dict[str, Any]]:
    clues = re.findall(r"^(\w+), \d+ letters, \w+: (Riddle.*)$", prompt, re.MULTILINE)
    return [
        {
            "word": word_id,
            "guess": _solved(riddle)
            if _solved(riddle) in prompt or len(_solved(riddle)) % 2
            else "WRONG",
        }
        for word_id, riddle in clues
    ]
