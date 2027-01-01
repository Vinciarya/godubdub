import pickle
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import date
from functools import partial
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


def create_round(news: DailyNews, memory: CreatorMemory, creator_ai: AIClient) -> PuzzleResult:
    puzzle = create_puzzle(news, memory, creator_ai)
    predicted_scores = memory.predict_scores(puzzle)
    return PuzzleResult(puzzle=puzzle, predicted_scores=predicted_scores, plays=())


def finish_plays(
    result: PuzzleResult,
    news: DailyNews,
    player_ai: AIClient,
    save: Callable[[PuzzleResult], None] = lambda _: None,
) -> PuzzleResult:
    played = {play.persona.name for play in result.plays}
    for persona in PERSONAS:
        if persona.name not in played:
            play = play_puzzle(result.puzzle, persona, news, player_ai)
            result = replace(result, plays=(*result.plays, play))
            save(result)
    return result


def load_results(folder: Path) -> list[PuzzleResult]:
    saved = [_load_result(file) for file in sorted(folder.glob("*.pickle"))]
    return [result for result in saved if _is_finished(result)]


def run_learning_rounds(dates: Sequence[date], run: Run) -> None:
    folder = run.data_folder / LEARNING_FOLDER
    for news_date in dates:
        _finish_round(news_date, _memory_before(news_date, folder), folder, run)
        _write_results(run)


def run_final_puzzles(
    learning_dates: Sequence[date], final_dates: Sequence[date], today: date, run: Run
) -> list[date]:
    memory = improve_creator(load_learning_rounds(learning_dates, run))
    folder = run.data_folder / FINAL_FOLDER
    for news_date in final_dates:
        if news_date < today:
            used_in_finals = _memory_before(news_date, folder).used_answers
            fresh = replace(memory, used_answers=memory.used_answers | used_in_finals)
            _finish_round(news_date, fresh, folder, run)
        _write_results(run)
    return [news_date for news_date in final_dates if news_date >= today]


def load_learning_rounds(dates: Sequence[date], run: Run) -> list[PuzzleResult]:
    learning_rounds = load_results(run.data_folder / LEARNING_FOLDER)
    if not set(dates) <= {result.puzzle.news_date for result in learning_rounds}:
        raise RoundsError("Finish the learning rounds first: run.py learn")
    return learning_rounds


def _memory_before(news_date: date, folder: Path) -> CreatorMemory:
    earlier = [result for result in load_results(folder) if result.puzzle.news_date < news_date]
    return improve_creator(earlier)


def _finish_round(news_date: date, memory: CreatorMemory, folder: Path, run: Run) -> None:
    file = _result_file(folder, news_date)
    result = _load_result(file) if file.exists() else None
    if result is not None and _is_finished(result):
        return
    news = run.load_news(news_date)
    save = partial(_save_result, file)
    if result is None:
        result = create_round(news, memory, run.creator_ai)
        save(result)
    finish_plays(result, news, run.player_ai, save)


def _is_finished(result: PuzzleResult) -> bool:
    return len(result.plays) == len(PERSONAS)


def _save_result(file: Path, result: PuzzleResult) -> None:
    write_whole_file(file, pickle.dumps(result))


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
    repair = "Delete it and every saved round and final puzzle of a later day, then run again"
    try:
        result = pickle.loads(file.read_bytes())
    except Exception as error:
        raise RoundsError(f"The saved round in {file} is broken. {repair}") from error
    if not isinstance(result, PuzzleResult):
        raise RoundsError(f"{file} holds no saved round. {repair}")
    return result
