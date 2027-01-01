from collections.abc import Sequence
from datetime import date

from crossword.ai_client import AIClient
from crossword.creator.clues import check_clues, try_clues, write_clues
from crossword.creator.grid import GridNotFoundError, build_grid
from crossword.creator.improve import CreatorMemory
from crossword.creator.scoreboard import Scoreboard
from crossword.data_classes import Clue, DailyNews, Puzzle


def create_puzzle(news: DailyNews, memory: CreatorMemory, ai: AIClient) -> Puzzle:
    clues = write_checked_clues(news, memory.used_answers, ai)
    try:
        return arrange_puzzle(news.news_date, clues, memory.scoreboard)
    except GridNotFoundError:
        taken = memory.used_answers | {clue.answer for clue in clues}
        clues += write_checked_clues(news, taken, ai, is_second_try=True)
        return arrange_puzzle(news.news_date, clues, memory.scoreboard)


def arrange_puzzle(news_date: date, clues: Sequence[Clue], scoreboard: Scoreboard) -> Puzzle:
    words = build_grid(clues, scoreboard, seed=news_date.toordinal())
    return Puzzle(news_date=news_date, words=words)


def write_checked_clues(
    news: DailyNews, taken: frozenset[str], ai: AIClient, is_second_try: bool = False
) -> list[Clue]:
    written = write_clues(news, taken, ai, can_skip_topics=is_second_try)
    return try_clues(check_clues(written, ai), news, ai)
