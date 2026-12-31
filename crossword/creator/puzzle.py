from crossword.ai_client import AIClient
from crossword.creator.clues import check_clues, write_clues
from crossword.creator.grid import GridNotFoundError, build_grid
from crossword.creator.improve import CreatorMemory
from crossword.data_classes import Clue, DailyNews, Puzzle


def create_puzzle(news: DailyNews, memory: CreatorMemory, ai: AIClient) -> Puzzle:
    seed = news.news_date.toordinal()
    clues = _write_checked_clues(news, memory.used_answers, ai)
    try:
        words = build_grid(clues, memory.scoreboard, seed)
    except GridNotFoundError:
        taken = memory.used_answers | {clue.answer for clue in clues}
        clues += _write_checked_clues(news, taken, ai, is_second_try=True)
        words = build_grid(clues, memory.scoreboard, seed)
    return Puzzle(news_date=news.news_date, words=words)


def _write_checked_clues(
    news: DailyNews, taken: frozenset[str], ai: AIClient, is_second_try: bool = False
) -> list[Clue]:
    return check_clues(write_clues(news, taken, ai, can_skip_topics=is_second_try), ai)
