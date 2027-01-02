import argparse
import os
import sys
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from enum import StrEnum
from functools import partial
from pathlib import Path
from typing import Literal, assert_never

from crossword.ai_client import AIClient, AIRequestError, AIService
from crossword.creator.grid import GridNotFoundError
from crossword.game_server import play_game
from crossword.loop.evaluation import evaluate_learning
from crossword.loop.rounds import RoundsError, Run, run_final_puzzles, run_learning_rounds
from crossword.news import NewsError, load_daily_news
from crossword.puzzle_file import InvalidPuzzleError
from crossword.settings import (
    CREATOR_REQUEST_LIMIT,
    FINAL_DATES,
    LEARNING_DATES,
    PLAYER_REQUEST_LIMIT,
    TEST_DATES,
)


class Command(StrEnum):
    LEARN = "learn"
    FINAL = "final"
    EVALUATE = "evaluate"
    PLAY = "play"


class SettingsError(Exception):
    pass


def main(arguments: Sequence[str], environment: Mapping[str, str], project: Path) -> int:
    parser = argparse.ArgumentParser(description="Run the crossword engine.")
    parser.add_argument("command", type=Command, choices=list(Command))
    command = parser.parse_args(arguments).command
    try:
        if command is Command.PLAY:
            play_game(project)
        else:
            _run_command(command, _set_up(environment, project))
    except (
        SettingsError,
        NewsError,
        AIRequestError,
        GridNotFoundError,
        InvalidPuzzleError,
        RoundsError,
    ) as error:
        return _end_with(str(error), code=1)
    except OSError as error:
        return _end_with(f"{error}. Close the file if it is open, then run again", code=1)
    except KeyboardInterrupt:
        return _end_with("Stopped. Progress is saved. The same command continues", code=130)
    return 0


def _end_with(message: str, code: int) -> int:
    print(" ".join(message.split()), file=sys.stderr)
    return code


def _run_command(
    command: Literal[Command.LEARN, Command.FINAL, Command.EVALUATE], run: Run
) -> None:
    match command:
        case Command.LEARN:
            run_learning_rounds(LEARNING_DATES, run)
        case Command.FINAL:
            today = datetime.now(UTC).date()
            for news_date in run_final_puzzles(LEARNING_DATES, FINAL_DATES, today, run):
                print(f"{news_date} is not over yet. Run final again later to make its puzzle")
        case Command.EVALUATE:
            evaluate_learning(LEARNING_DATES, TEST_DATES, run)
        case _:
            assert_never(command)


def _set_up(environment: Mapping[str, str], project: Path) -> Run:
    news_key = _required(environment, "NEWS_API_KEY")
    data_folder = project / "data"
    return Run(
        load_news=partial(load_daily_news, api_key=news_key, folder=data_folder / "news"),
        creator_ai=_client(environment, "CREATOR", CREATOR_REQUEST_LIMIT),
        player_ai=_client(environment, "PLAYER", PLAYER_REQUEST_LIMIT),
        data_folder=data_folder,
        results_folder=project / "results",
    )


def _client(environment: Mapping[str, str], agent: str, request_limit: int) -> AIClient:
    service = AIService(
        url=_required(environment, f"{agent}_AI_URL"),
        api_key=_required(environment, f"{agent}_AI_KEY"),
        model=_required(environment, f"{agent}_AI_MODEL"),
        reasoning_effort=environment.get(f"{agent}_AI_REASONING_EFFORT", "").strip() or None,
    )
    return AIClient(service, request_limit)


def _required(environment: Mapping[str, str], name: str) -> str:
    value = environment.get(name, "").strip()
    if not value:
        raise SettingsError(f"Set {name} in .env")
    return value


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:], os.environ, Path(__file__).parent))
