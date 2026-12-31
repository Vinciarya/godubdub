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
        solved: Counter[_Group] = Counter()
        tried: Counter[_Group] = Counter()
        solved_of_kind: Counter[bool] = Counter()
        tried_of_kind: Counter[bool] = Counter()
        for result in past_rounds:
            for play in result.plays:
                for attempt in play.attempts:
                    clue = attempt.word.clue
                    group = (play.persona.name, clue.topic, clue.is_headline_word)
                    solved[group] += attempt.is_correct
                    tried[group] += 1
                    solved_of_kind[clue.is_headline_word] += attempt.is_correct
                    tried_of_kind[clue.is_headline_word] += 1

        solve_rates: dict[_Group, float] = {}
        for persona_name, topic, is_headline_word in product(PersonaName, Topic, (True, False)):
            group = (persona_name, topic, is_headline_word)
            average = (solved_of_kind[is_headline_word] + IMAGINED_SOLVES_IN_AVERAGE) / (
                tried_of_kind[is_headline_word] + IMAGINED_TRIES_IN_AVERAGE
            )
            solve_rates[group] = (solved[group] + IMAGINED_TRIES_IN_SOLVE_RATE * average) / (
                tried[group] + IMAGINED_TRIES_IN_SOLVE_RATE
            )
        return cls(MappingProxyType(solve_rates))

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
