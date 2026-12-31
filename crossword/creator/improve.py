from collections.abc import Sequence
from dataclasses import dataclass
from itertools import product
from typing import Final

from crossword.creator.scoreboard import Scoreboard
from crossword.data_classes import PersonaName, PuzzleResult, Topic

_RATES_TO_NAME: Final = 3


@dataclass(frozen=True, slots=True)
class CreatorMemory:
    scoreboard: Scoreboard
    used_answers: frozenset[str]


def improve_creator(past_rounds: Sequence[PuzzleResult]) -> CreatorMemory:
    used_answers = frozenset(
        word.clue.answer for result in past_rounds for word in result.puzzle.words
    )
    return CreatorMemory(Scoreboard.from_rounds(past_rounds), used_answers)


def describe_change(old_memory: CreatorMemory, new_memory: CreatorMemory) -> str:
    changes: list[tuple[float, str]] = []
    for persona_name, topic, is_headline_word in product(PersonaName, Topic, (True, False)):
        before = old_memory.scoreboard.solve_rate(persona_name, topic, is_headline_word)
        after = new_memory.scoreboard.solve_rate(persona_name, topic, is_headline_word)
        if f"{before:.0%}" != f"{after:.0%}":
            kind = "headline" if is_headline_word else "article-only"
            news = "the other topics" if topic == Topic.OTHER else f"{topic.replace('_', ' ')} news"
            sentence = (
                f"the {persona_name.replace('_', ' ')} on {kind} words "
                f"from {news} "
                f"{'rose' if after > before else 'fell'} from {before:.0%} to {after:.0%}"
            )
            changes.append((abs(after - before), sentence))
    if not changes:
        return "No estimated solve rate changed, to the nearest percent."
    largest = sorted(changes, key=lambda change: change[0], reverse=True)[:_RATES_TO_NAME]
    named = "; ".join(sentence for _, sentence in largest)
    return f"Among the estimated solve rates that changed most: {named}."
