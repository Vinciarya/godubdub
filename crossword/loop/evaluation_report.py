from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from statistics import fmean, stdev

from crossword.creator.grid import distance_from_target


@dataclass(frozen=True, slots=True)
class Stage:
    predicted: Sequence[float]
    scores: Sequence[Sequence[int]]

    @property
    def distances(self) -> list[float]:
        return [distance_from_target(score) for scores in self.scores for score in scores]

    @property
    def prediction_error(self) -> float:
        pairs = zip(self.predicted, self.scores, strict=True)
        return fmean([abs(predicted - fmean(scores)) for predicted, scores in pairs])


def write_report(stages_by_day: Mapping[date, Sequence[Stage]]) -> str:
    days_by_stage = list(zip(*stages_by_day.values(), strict=True))
    by_rounds = [_describe_stage(count, days) for count, days in enumerate(days_by_stage)]
    by_day = [
        f"| {day.isoformat()} | {' | '.join(f'{fmean(stage.distances):.2f}' for stage in stages)} |"
        for day, stages in stages_by_day.items()
    ]
    counts = range(len(days_by_stage))
    lines = [
        "# Does the creator improve?",
        "",
        "The creator's memory is frozen after each round. Every memory then makes a puzzle from "
        "the same clues, on days it never learned from. Each persona plays each puzzle several "
        "times.",
        "",
        "Words from target is how far a score is from 5 or 6, on average. Lower is better.",
        "",
        "| Rounds learned | Words from target | Scores on target | Prediction off by |",
        "|---|---|---|---|",
        *by_rounds,
        "",
        "## Words from target on each day, by rounds learned",
        "",
        f"| Day | {' | '.join(map(str, counts))} |",
        f"|---|{'---|' * len(counts)}",
        *by_day,
        "",
        _compare(days_by_stage[0], days_by_stage[-1]),
    ]
    return "\n".join(lines) + "\n"


def _describe_stage(rounds_learned: int, days: Sequence[Stage]) -> str:
    distances = [distance for stage in days for distance in stage.distances]
    on_target = fmean([distance == 0 for distance in distances])
    error = fmean([stage.prediction_error for stage in days])
    return f"| {rounds_learned} | {fmean(distances):.2f} | {on_target:.0%} | {error:.2f} |"


def _compare(no_memory: Sequence[Stage], full_memory: Sequence[Stage]) -> str:
    gains = [
        fmean(before.distances) - fmean(after.distances)
        for before, after in zip(no_memory, full_memory, strict=True)
    ]
    closer = sum(gain > 0 for gain in gains)
    further = sum(gain < 0 for gain in gains)
    standard_error = stdev(gains) / len(gains) ** 0.5
    return (
        f"With the full memory, puzzles were closer to the target than with no memory on {closer} "
        f"of {len(gains)} days, further on {further} and equal on {len(gains) - closer - further}. "
        f"The average gain is {fmean(gains):.2f} words, with a standard error of "
        f"{standard_error:.2f}."
    )
