import pickle
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from crossword.creator.improve import CreatorMemory, improve_creator
from crossword.creator.puzzle import arrange_puzzle, write_checked_clues
from crossword.data_classes import Clue, DailyNews, PersonaName, Puzzle
from crossword.loop.evaluation_report import Stage, write_report
from crossword.loop.rounds import Run, load_learning_rounds
from crossword.player.game import play_puzzle
from crossword.puzzle_file import write_whole_file
from crossword.settings import PERSONAS, PLAYS_PER_PUZZLE

EVALUATION_FOLDER = "evaluation"


@dataclass(frozen=True, slots=True)
class SavedDay:
    news: DailyNews
    clues: list[Clue]
    scores: dict[tuple[Puzzle, PersonaName], list[int]] = field(default_factory=dict)


def evaluate_learning(learning_dates: Sequence[date], test_dates: Sequence[date], run: Run) -> None:
    rounds = load_learning_rounds(learning_dates, run)
    memories = [improve_creator(rounds[:count]) for count in range(len(rounds) + 1)]
    stages_by_day = {
        day: _test_each_memory(run.load_news(day), memories, run) for day in test_dates
    }
    report = write_report(stages_by_day)
    write_whole_file(run.results_folder / "evaluation.md", report.encode("utf-8"))


def _test_each_memory(news: DailyNews, memories: Sequence[CreatorMemory], run: Run) -> list[Stage]:
    file = run.data_folder / EVALUATION_FOLDER / f"{news.news_date.isoformat()}.pickle"
    if file.exists():
        day: SavedDay = pickle.loads(file.read_bytes())
    else:
        day = SavedDay(news, write_checked_clues(news, memories[-1].used_answers, run.creator_ai))
        _save(day, file)
    stages = []
    for memory in memories:
        puzzle = arrange_puzzle(news.news_date, day.clues, memory.scoreboard)
        _finish_plays(puzzle, day, file, run)
        predictions = memory.predict_scores(puzzle)
        scores = [day.scores[puzzle, persona.name] for persona in PERSONAS]
        stages.append(Stage([prediction.score for prediction in predictions], scores))
    return stages


def _finish_plays(puzzle: Puzzle, day: SavedDay, file: Path, run: Run) -> None:
    for persona in PERSONAS:
        scores = day.scores.setdefault((puzzle, persona.name), [])
        while len(scores) < PLAYS_PER_PUZZLE:
            scores.append(play_puzzle(puzzle, persona, day.news, run.player_ai).words_solved)
            _save(day, file)


def _save(day: SavedDay, file: Path) -> None:
    write_whole_file(file, pickle.dumps(day))
