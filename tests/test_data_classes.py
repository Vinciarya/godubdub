import json
import runpy
from datetime import date
from pathlib import Path
from typing import Any, Final

from crossword.data_classes import Article, Clue, Direction, PlacedWord, Puzzle, Topic

PROJECT: Final = Path(__file__).parent.parent
CHECKER: Final = runpy.run_path(str(PROJECT / "check_puzzle.py"))
SAMPLE: Final[dict[str, Any]] = json.loads(
    (PROJECT / "sample_puzzle.json").read_text(encoding="utf-8")
)


def test_the_sample_grid_is_built_from_its_words() -> None:
    assert list(sample_puzzle().rows) == SAMPLE["grid"]


def test_the_grid_is_as_large_as_dubdubs_checker_expects() -> None:
    rows = Puzzle(news_date=date(2026, 12, 30), words=()).rows

    assert [len(row) for row in rows] == [CHECKER["SIZE"]] * CHECKER["SIZE"]


def test_a_word_id_is_its_number_and_the_first_letter_of_its_direction() -> None:
    assert [word.id for word in sample_puzzle().words] == [word["id"] for word in SAMPLE["words"]]


def test_a_clue_has_the_topic_of_its_article() -> None:
    assert [word.clue.topic for word in sample_puzzle().words] == [
        word["topic"] for word in SAMPLE["words"]
    ]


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
