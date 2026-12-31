from pathlib import Path

import pytest

from run import main

SETTINGS = {
    "NEWS_API_KEY": " secret-news ",
    "CREATOR_AI_URL": "http://127.0.0.1:9",
    "CREATOR_AI_KEY": "secret-creator",
    "CREATOR_AI_MODEL": "maker",
    "PLAYER_AI_URL": "http://127.0.0.1:9",
    "PLAYER_AI_KEY": "secret-player",
    "PLAYER_AI_MODEL": "solver",
}


@pytest.mark.parametrize("missing", sorted(SETTINGS))
def test_a_missing_setting_is_one_line_and_no_key(
    missing: str, tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    code = main(["learn"], SETTINGS | {missing: "  "}, tmp_path)

    error = capsys.readouterr().err
    assert (code, error) == (1, f"Set {missing} in .env\n")


def test_one_of_our_errors_is_one_line(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    code = main(["final"], SETTINGS, tmp_path)

    assert code == 1
    assert capsys.readouterr().err == "Finish the learning rounds first: run.py learn\n"
