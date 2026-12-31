import re
from collections.abc import Callable, Collection, Sequence
from dataclasses import dataclass
from string import Template
from typing import Any, TypeVar

from crossword.ai_client import AIClient, AIRequestError
from crossword.data_classes import Article, Clue, DailyNews, Topic
from crossword.settings import MAX_ANSWER_LENGTH, MIN_ANSWER_LENGTH, PROMPTS_FOLDER

REPLY_TRIES = 3
_ONE_QUOTE_MARK = str.maketrans(dict.fromkeys('\u2018\u2019\u201c\u201d"', "'"))
_Read = TypeVar("_Read")


@dataclass(frozen=True, slots=True, kw_only=True)
class _Solution:
    number: int
    answer: str
    other_answers: frozenset[str]
    is_supported: bool


def write_clues(news: DailyNews, used_answers: Collection[str], ai: AIClient) -> list[Clue]:
    clues: dict[str, Clue] = {}
    for topic in (topic for topic in Topic if topic is not Topic.OTHER):
        articles = [article for article in news.articles if article.topic == topic]
        if not articles:
            continue
        for clue in _ask_for_clues(articles, news, used_answers, ai):
            if clue.answer not in used_answers and not find_clue_problems(clue):
                clues.setdefault(clue.answer, clue)
    return list(clues.values())


def find_clue_problems(clue: Clue) -> list[str]:
    article = f"{clue.article.title}\n{clue.article.text}"
    sentence = _flatten(clue.supporting_sentence)
    letters_of_the_text = re.sub(r"[^a-z]", "", clue.text.lower())
    checks = (
        (
            re.fullmatch(f"[A-Z]{{{MIN_ANSWER_LENGTH},{MAX_ANSWER_LENGTH}}}", clue.answer),
            "the answer is not 3 to 9 letters from A to Z",
        ),
        (_has_word(article, clue.answer), "the answer is not a word in its article"),
        (clue.text, "the clue is empty"),
        (clue.answer.lower() not in letters_of_the_text, "the clue contains the answer"),
        (
            sentence and sentence in _flatten(article),
            "the supporting sentence is not in the article",
        ),
    )
    return [problem for passed, problem in checks if not passed]


def check_clues(clues: list[Clue], ai: AIClient) -> list[Clue]:
    if not clues:
        return []
    articles = list(dict.fromkeys(clue.article for clue in clues))
    questions = "\n".join(
        f"{number}. Article {articles.index(clue.article) + 1}, "
        f"{len(clue.answer)} letters: {clue.text}"
        for number, clue in enumerate(clues, start=1)
    )
    prompt = _fill_prompt("check_clues.txt", articles=_list_articles(articles), clues=questions)
    solutions = _ask_until_usable(
        prompt, "solutions", lambda reply: _read_solutions(reply, len(clues)), ai
    )
    return [
        clue for clue, solution in zip(clues, solutions, strict=True) if _is_fair(clue, solution)
    ]


def _ask_for_clues(
    articles: list[Article], news: DailyNews, used_answers: Collection[str], ai: AIClient
) -> list[Clue]:
    prompt = _fill_prompt(
        "write_clues.txt",
        articles=_list_articles(articles),
        used_answers=", ".join(sorted(used_answers)) or "none",
    )
    return _ask_until_usable(prompt, "clues", lambda reply: _read_clues(reply, articles, news), ai)


def _ask_until_usable(
    prompt: str, field: str, read: Callable[[dict[str, Any]], list[_Read]], ai: AIClient
) -> list[_Read]:
    for _ in range(REPLY_TRIES):
        found = read(ai.ask(prompt, field))
        if found:
            return found
    raise AIRequestError(f"No usable {field} in {REPLY_TRIES} replies")


def _fill_prompt(file_name: str, **parts: str) -> str:
    return Template((PROMPTS_FOLDER / file_name).read_text(encoding="utf-8")).substitute(parts)


def _list_articles(articles: Sequence[Article]) -> str:
    return "\n\n".join(
        f"Article {number}\n{article.title}\n{article.text}"
        for number, article in enumerate(articles, start=1)
    )


def _read_clues(reply: dict[str, Any], articles: list[Article], news: DailyNews) -> list[Clue]:
    match reply:
        case {"clues": [*entries]} if len(reply) == 1:
            clues = [_read_clue(entry, articles, news) for entry in entries]
            return [clue for clue in clues if clue is not None]
        case _:
            return []


def _read_clue(entry: object, articles: list[Article], news: DailyNews) -> Clue | None:
    match entry:
        case {
            "article": int(number),
            "answer": str(answer),
            "clue": str(text),
            "sentence": str(sentence),
            "is_name": bool(is_name),
            **others,
        } if not others and type(number) is int and 1 <= number <= len(articles):
            answer = answer.strip().upper()
            return Clue(
                article=articles[number - 1],
                answer=answer,
                text=text.strip(),
                supporting_sentence=sentence.strip(),
                is_name=is_name,
                is_headline_word=any(_has_word(article.title, answer) for article in news.articles),
            )
        case _:
            return None


def _read_solutions(reply: dict[str, Any], count: int) -> list[_Solution]:
    match reply:
        case {"solutions": [*entries]} if len(reply) == 1:
            read = [_read_solution(entry) for entry in entries]
            solutions = sorted(
                (solution for solution in read if solution is not None),
                key=lambda solution: solution.number,
            )
            numbers = [solution.number for solution in solutions]
            is_complete = len(entries) == count and numbers == list(range(1, count + 1))
            return solutions if is_complete else []
        case _:
            return []


def _read_solution(entry: object) -> _Solution | None:
    match entry:
        case {
            "number": int(number),
            "answer": str(answer),
            "other_answers": [*others],
            "is_supported": bool(is_supported),
            **unknown,
        } if not unknown and set(map(type, others)) <= {str}:
            return _Solution(
                number=number,
                answer=answer.strip().upper(),
                other_answers=frozenset(other.strip().upper() for other in others),
                is_supported=is_supported,
            )
        case _:
            return None


def _is_fair(clue: Clue, solution: _Solution) -> bool:
    return (
        solution.is_supported
        and solution.answer == clue.answer
        and solution.other_answers <= {clue.answer}
    )


def _has_word(text: str, word: str) -> bool:
    return re.search(rf"\b{re.escape(word)}\b", text, flags=re.IGNORECASE) is not None


def _flatten(text: str) -> str:
    return " ".join(text.translate(_ONE_QUOTE_MARK).split()).casefold()
