from dataclasses import replace
from pathlib import Path

from crossword.data_classes import PredictedScore
from crossword.loop.log import write_log
from crossword.settings import SPORTS_FAN
from tests.examples import a_clue, a_play, a_round


def test_each_entry_shows_scores_predictions_giving_up_and_what_changed(tmp_path: Path) -> None:
    play = a_play(SPORTS_FAN, a_clue(), "solve miss miss miss")
    predicted = (PredictedScore(persona_name=SPORTS_FAN.name, score=4.0),)
    result = replace(a_round(play), predicted_scores=predicted)
    log_file = tmp_path / "improvement_log.md"

    write_log([result], [result], log_file)

    round_entry, final_entry = log_file.read_text(encoding="utf-8").split("## Final puzzle 1")
    assert "## Round 1, news of 2026-12-30" in round_entry
    assert "| sports fan | 4.0 | 1 | yes |" in round_entry
    assert (
        "What changed: Estimated solve rates: clues from the fan's own topic went from 50% to 42%"
        in round_entry
    )
    assert "| sports fan | 4.0 | 1 | yes |" in final_entry
    assert "What changed" not in final_entry
