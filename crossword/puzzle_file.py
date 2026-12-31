import json
from pathlib import Path
from typing import Any

from check_puzzle import check
from crossword.data_classes import PlacedWord, Play, PuzzleResult


class InvalidPuzzleError(Exception):
    pass


def save_puzzle(puzzle_id: str, result: PuzzleResult, folder: Path) -> Path:
    text = json.dumps(_describe_puzzle(puzzle_id, result), indent=2)
    problems = check(json.loads(text))
    if problems:
        raise InvalidPuzzleError(f"Puzzle {puzzle_id} was not saved: {'; '.join(problems)}")
    puzzle_file = folder / f"{puzzle_id}.json"
    write_whole_file(puzzle_file, text.encode("utf-8"))
    return puzzle_file


def write_whole_file(path: Path, content: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary_file = path.with_suffix(".tmp")
    temporary_file.write_bytes(content)
    temporary_file.replace(path)


def _describe_puzzle(puzzle_id: str, result: PuzzleResult) -> dict[str, Any]:
    return {
        "puzzle_id": puzzle_id,
        "news_date": result.puzzle.news_date.isoformat(),
        "grid": result.puzzle.rows,
        "words": [_describe_word(word) for word in result.puzzle.words],
        "plays": [_describe_play(play) for play in result.plays],
    }


def _describe_word(word: PlacedWord) -> dict[str, Any]:
    article = word.clue.article
    return {
        "id": word.id,
        "direction": word.direction,
        "row": word.row,
        "col": word.column,
        "answer": word.clue.answer,
        "clue": word.clue.text,
        "topic": word.clue.topic,
        "source": {
            "title": article.title,
            "url": article.url,
            "published_date": article.published_date.isoformat(),
        },
    }


def _describe_play(play: Play) -> dict[str, Any]:
    return {
        "persona": play.persona.name,
        "attempts": [
            {"word": attempt.word.id, "guess": attempt.guess} for attempt in play.attempts
        ],
        "gave_up": play.gave_up,
        "words_solved": play.words_solved,
    }
