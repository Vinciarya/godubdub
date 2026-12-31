from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from itertools import product
from types import MappingProxyType
from typing import Final, Self

from crossword.data_classes import Clue, PersonaName, PredictedScore, PuzzleResult, Topic
from crossword.settings import PERSONAS

IMAGINED_SOLVES_IN_AVERAGE: Final = 1
IMAGINED_TRIES_IN_AVERAGE: Final = 2
IMAGINED_TRIES_IN_SOLVE_RATE: Final = 2

_Group = tuple[PersonaName, Topic, bool]


@dataclass(frozen=True, slots=True)
class Scoreboard:
    _solve_rates: Mapping[_Group, float]

    @classmethod
    def from_rounds(cls, past_rounds: Iterable[PuzzleResult]) -> Self:
        solved, tried = _count_words(past_rounds)
        return cls(MappingProxyType(_calculate_solve_rates(solved, tried)))

    def solve_rate(self, persona_name: PersonaName, topic: Topic, is_headline_word: bool) -> float:
        return self._solve_rates[persona_name, topic, is_headline_word]

    def predict_scores(self, clues: Sequence[Clue]) -> tuple[PredictedScore, ...]:
        return tuple(
            PredictedScore(
                persona_name=persona.name,
                score=sum(
                    self.solve_rate(persona.name, clue.topic, clue.is_headline_word)
                    for clue in clues
                ),
            )
            for persona in PERSONAS
        )


def _count_words(past_rounds: Iterable[PuzzleResult]) -> tuple[Counter[_Group], Counter[_Group]]:
    solved: Counter[_Group] = Counter()
    tried: Counter[_Group] = Counter()
    for result in past_rounds:
        for play in result.plays:
            for attempt in play.attempts:
                clue = attempt.word.clue
                group = (play.persona.name, clue.topic, clue.is_headline_word)
                solved[group] += attempt.is_correct
                tried[group] += 1
    return solved, tried


def _calculate_solve_rates(solved: Counter[_Group], tried: Counter[_Group]) -> dict[_Group, float]:
    solve_rates: dict[_Group, float] = {}
    for is_headline_word in (True, False):
        groups = list(product(PersonaName, Topic, (is_headline_word,)))
        average = (sum(solved[group] for group in groups) + IMAGINED_SOLVES_IN_AVERAGE) / (
            sum(tried[group] for group in groups) + IMAGINED_TRIES_IN_AVERAGE
        )
        for group in groups:
            solve_rates[group] = (solved[group] + IMAGINED_TRIES_IN_SOLVE_RATE * average) / (
                tried[group] + IMAGINED_TRIES_IN_SOLVE_RATE
            )
    return solve_rates
