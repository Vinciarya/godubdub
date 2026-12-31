from collections.abc import Sequence
from pathlib import Path

from crossword.creator.improve import describe_change, improve_creator
from crossword.data_classes import PuzzleResult
from crossword.puzzle_file import write_whole_file


def write_log(
    learning_rounds: Sequence[PuzzleResult],
    final_rounds: Sequence[PuzzleResult],
    log_file: Path,
) -> None:
    entries = ["# Improvement log"]
    for number, result in enumerate(learning_rounds, start=1):
        old_memory = improve_creator(learning_rounds[: number - 1])
        new_memory = improve_creator(learning_rounds[:number])
        change = describe_change(old_memory, new_memory)
        entries.append(f"{_describe_scores(f'Round {number}', result)}\n\nWhat changed: {change}")
    entries += [
        _describe_scores(f"Final puzzle {number}", result)
        for number, result in enumerate(final_rounds, start=1)
    ]
    write_whole_file(log_file, ("\n\n".join(entries) + "\n").encode("utf-8"))


def _describe_scores(title: str, result: PuzzleResult) -> str:
    lines = [
        f"## {title}, news of {result.puzzle.news_date.isoformat()}",
        "",
        "| Persona | Predicted | Solved | Gave up |",
        "|---|---|---|---|",
    ]
    for predicted, play in zip(result.predicted_scores, result.plays, strict=True):
        persona = play.persona.name.replace("_", " ")
        gave_up = "yes" if play.gave_up else "no"
        lines.append(f"| {persona} | {predicted.score:.1f} | {play.words_solved} | {gave_up} |")
    return "\n".join(lines)
