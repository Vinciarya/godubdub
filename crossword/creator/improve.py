from collections.abc import Sequence
from dataclasses import dataclass

from crossword.creator.scoreboard import ClueKind, Scoreboard
from crossword.data_classes import PredictedScore, Puzzle, PuzzleResult


@dataclass(frozen=True, slots=True)
class CreatorMemory:
    scoreboard: Scoreboard
    used_answers: frozenset[str]

    def predict_scores(self, puzzle: Puzzle) -> tuple[PredictedScore, ...]:
        return self.scoreboard.predict_scores([word.clue for word in puzzle.words])


def improve_creator(past_rounds: Sequence[PuzzleResult]) -> CreatorMemory:
    used_answers = frozenset(
        word.clue.answer for result in past_rounds for word in result.puzzle.words
    )
    return CreatorMemory(Scoreboard.from_rounds(past_rounds), used_answers)


def describe_change(old_memory: CreatorMemory, new_memory: CreatorMemory) -> str:
    old_rates = old_memory.scoreboard.solve_rates
    new_rates = new_memory.scoreboard.solve_rates
    changes = [
        f"{kind} went from {old_rates[kind]:.0%} to {new_rates[kind]:.0%}" for kind in ClueKind
    ]
    return f"Estimated solve rates: {'; '.join(changes)}."
