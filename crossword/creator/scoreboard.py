from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from types import MappingProxyType
from typing import Final, Self

from crossword.data_classes import Clue, Persona, PredictedScore, PuzzleResult
from crossword.settings import PERSONAS

STARTING_RATE: Final = 0.5
IMAGINED_TRIES: Final = 8


class ClueKind(StrEnum):
    OWN_TOPIC = "clues from the fan's own topic"
    TESTER_SOLVED = "other clues that the headline tester solved"
    TESTER_MISSED = "other clues that the headline tester missed"


@dataclass(frozen=True, slots=True)
class Scoreboard:
    solve_rates: Mapping[ClueKind, float]

    @classmethod
    def from_rounds(cls, past_rounds: Iterable[PuzzleResult]) -> Self:
        solved: Counter[ClueKind] = Counter()
        tried: Counter[ClueKind] = Counter()
        for result in past_rounds:
            for play in result.plays:
                for attempt in play.attempts:
                    kind = _kind_of(attempt.word.clue, play.persona)
                    solved[kind] += attempt.is_correct
                    tried[kind] += 1
        rates = {
            kind: (solved[kind] + IMAGINED_TRIES * STARTING_RATE) / (tried[kind] + IMAGINED_TRIES)
            for kind in ClueKind
        }
        return cls(MappingProxyType(rates))

    def solve_rate(self, clue: Clue, persona: Persona) -> float:
        return self.solve_rates[_kind_of(clue, persona)]

    def predict_scores(self, clues: Sequence[Clue]) -> tuple[PredictedScore, ...]:
        return tuple(
            PredictedScore(
                persona_name=persona.name,
                score=sum(self.solve_rate(clue, persona) for clue in clues),
            )
            for persona in PERSONAS
        )


def _kind_of(clue: Clue, persona: Persona) -> ClueKind:
    if clue.topic == persona.topic:
        return ClueKind.OWN_TOPIC
    return ClueKind.TESTER_SOLVED if clue.is_solved_from_headlines else ClueKind.TESTER_MISSED
