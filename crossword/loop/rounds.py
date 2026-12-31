import pickle
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import date
from pathlib import Path

from crossword.ai_client import AIClient
from crossword.creator.improve import CreatorMemory, improve_creator
from crossword.creator.puzzle import create_puzzle
from crossword.data_classes import DailyNews, PuzzleResult
from crossword.loop.log import write_log
from crossword.player.game import play_puzzle
from crossword.puzzle_file import save_puzzle, write_whole_file
from crossword.settings import PERSONAS

LEARNING_FOLDER = "rounds"
FINAL_FOLDER = "final"


class RoundsError(Exception):
    pass


@dataclass(frozen=True, slots=True, kw_only=True)
class Run:
    load_news: Callable[[date], DailyNews]
    creator_ai: AIClient
    player_ai: AIClient
    data_folder: Path
    results_folder: Path


def play_round(
    news: DailyNews, memory: CreatorMemory, creator_ai: AIClient, player_ai: AIClient
) -> PuzzleResult:
    puzzle = create_puzzle(news, memory, creator_ai)
    predicted_scores = memory.scoreboard.predict_scores([word.clue for word in puzzle.words])
    plays = tuple(play_puzzle(puzzle, persona, news, player_ai) for persona in PERSONAS)
    return PuzzleResult(puzzle=puzzle, predicted_scores=predicted_scores, plays=plays)


def load_results(folder: Path) -> list[PuzzleResult]:
    return [_load_result(file) for file in sorted(folder.glob("*.pickle"))]


def run_learning_rounds(dates: Sequence[date], run: Run) -> None:
    folder = run.data_folder / LEARNING_FOLDER
    for news_date in dates:
        if not _result_file(folder, news_date).exists():
            _play_and_save(news_date, improve_creator(load_results(folder)), folder, run)
        _write_results(run)


def run_final_puzzles(
    learning_dates: Sequence[date], final_dates: Sequence[date], today: date, run: Run
) -> list[date]:
    learning_folder = run.data_folder / LEARNING_FOLDER
    if not all(_result_file(learning_folder, day).exists() for day in learning_dates):
        raise RoundsError("Finish the learning rounds first: run.py learn")
    memory = improve_creator(load_results(learning_folder))
    folder = run.data_folder / FINAL_FOLDER
    for news_date in final_dates:
        if news_date < today and not _result_file(folder, news_date).exists():
            used_in_finals = improve_creator(load_results(folder)).used_answers
            fresh = replace(memory, used_answers=memory.used_answers | used_in_finals)
            _play_and_save(news_date, fresh, folder, run)
        _write_results(run)
    return [news_date for news_date in final_dates if news_date >= today]


def _play_and_save(news_date: date, memory: CreatorMemory, folder: Path, run: Run) -> None:
    result = play_round(run.load_news(news_date), memory, run.creator_ai, run.player_ai)
    write_whole_file(_result_file(folder, news_date), pickle.dumps(result))


def _write_results(run: Run) -> None:
    learning_rounds = load_results(run.data_folder / LEARNING_FOLDER)
    final_rounds = load_results(run.data_folder / FINAL_FOLDER)
    for label, results in (("round", learning_rounds), ("final", final_rounds)):
        for number, result in enumerate(results, start=1):
            save_puzzle(f"{label}-{number}", result, run.results_folder)
    write_log(learning_rounds, final_rounds, run.results_folder / "improvement_log.md")


def _result_file(folder: Path, news_date: date) -> Path:
    return folder / f"{news_date.isoformat()}.pickle"


def _load_result(file: Path) -> PuzzleResult:
    try:
        result = pickle.loads(file.read_bytes())
    except Exception as error:
        raise RoundsError(
            f"The saved round in {file} is broken. Delete it and run again"
        ) from error
    if not isinstance(result, PuzzleResult):
        raise RoundsError(f"{file} holds no saved round. Delete it and run again")
    return result
