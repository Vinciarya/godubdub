import json
import re
import time
from dataclasses import dataclass
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import httpx2

from crossword.data_classes import Article, DailyNews, Topic
from crossword.settings import (
    MAX_ARTICLE_WORDS,
    MAX_ARTICLES_PER_OUTLET,
    MIN_ARTICLE_WORDS,
    NEWS_SECTIONS,
    SAD_CHECK_WORDS,
    SAD_WORDS,
)

NEWS_URL = "https://eventregistry.org/api/v1/article/getArticles"
TIME_LIMIT_SECONDS = 60.0
MAX_TRIES = 3
RETRY_WAIT_SECONDS = 2


class NewsError(Exception):
    pass


@dataclass(frozen=True, slots=True, kw_only=True)
class _Story:
    title: str
    url: str
    outlet: str
    language: str
    published: datetime
    text: str


def load_daily_news(news_date: date, api_key: str, folder: Path) -> DailyNews:
    day_file = folder / f"{news_date.isoformat()}.json"
    if day_file.exists():
        return _read_day(day_file, news_date)
    daily_news = _request_daily_news(news_date, api_key)
    _save_day(daily_news, day_file)
    return daily_news


def _request_daily_news(news_date: date, api_key: str) -> DailyNews:
    if not api_key:
        raise NewsError("No key was given for the news service")
    stories: list[_Story] = []
    articles: list[Article] = []
    for topic, category, count in NEWS_SECTIONS:
        results = _request_results(news_date, category, api_key)
        found = _choose_stories(results, news_date, count, stories)
        if len(found) < count:
            raise NewsError(
                f"Not enough news for {news_date}: {category} needs {count} usable articles, "
                f"found {len(found)} of {len(results)}"
            )
        stories += found
        articles += [
            Article(
                title=story.title,
                url=story.url,
                published_date=news_date,
                topic=topic,
                text=story.text,
            )
            for story in found
        ]
    return DailyNews(news_date=news_date, articles=tuple(articles))


def _choose_stories(
    results: list[Any], news_date: date, count: int, chosen_before: list[_Story]
) -> list[_Story]:
    chosen: list[_Story] = []
    for result in results:
        if len(chosen) == count:
            break
        story = _read_story(result)
        if (
            story is not None
            and _is_suitable(story, news_date)
            and not _is_crowded_out(story, chosen_before + chosen)
        ):
            chosen.append(story)
    return chosen


def _read_story(result: Any) -> _Story | None:
    try:
        story = _Story(
            title=result["title"],
            url=result["url"],
            outlet=result["source"]["uri"],
            language=result["lang"],
            published=_utc_time(result["dateTimePub"]),
            text=result["body"],
        )
    except (KeyError, TypeError, ValueError, OverflowError):
        return None
    texts = (story.title, story.url, story.outlet, story.language, story.text)
    return story if all(isinstance(text, str) for text in texts) else None


def _utc_time(written: str) -> datetime:
    moment = datetime.fromisoformat(written)
    if moment.utcoffset() is None:
        raise ValueError(f"No time zone in {written}")
    return moment.astimezone(UTC)


def _is_suitable(story: _Story, news_date: date) -> bool:
    return (
        story.language == "eng"
        and story.url.startswith("http")
        and _headline_key(story.title) != ""
        and story.published.date() == news_date
        and MIN_ARTICLE_WORDS <= len(story.text.split()) <= MAX_ARTICLE_WORDS
        and not _is_sad(story)
    )


def _is_sad(story: _Story) -> bool:
    first_words = story.text.split()[:SAD_CHECK_WORDS]
    checked_text = " ".join([story.title, *first_words])
    return re.search(rf"\b({SAD_WORDS})\b", checked_text, flags=re.IGNORECASE) is not None


def _is_crowded_out(story: _Story, chosen: list[_Story]) -> bool:
    from_same_outlet = sum(other.outlet == story.outlet for other in chosen)
    return from_same_outlet >= MAX_ARTICLES_PER_OUTLET or any(
        _is_repeat(story, other) for other in chosen
    )


def _is_repeat(story: _Story, other: _Story) -> bool:
    key, other_key = _headline_key(story.title), _headline_key(other.title)
    return (
        story.url == other.url or f" {key} " in f" {other_key} " or f" {other_key} " in f" {key} "
    )


def _headline_key(title: str) -> str:
    return " ".join(re.findall(r"\w+", title.casefold()))


def _request_results(news_date: date, category: str, api_key: str) -> list[Any]:
    query = {
        "apiKey": api_key,
        "categoryUri": category,
        "lang": "eng",
        "dateStart": news_date.isoformat(),
        "dateEnd": news_date.isoformat(),
        "articlesCount": 100,
        "articlesPage": 1,
        "articlesSortBy": "socialScore",
        "isDuplicateFilter": "skipDuplicates",
        "dataType": ["news"],
        "resultType": "articles",
    }
    reply = _json_in(_send(query, category, api_key))
    if reply is None:
        raise _request_error(category, "the reply was not JSON", reply, api_key)
    articles = reply.get("articles") if isinstance(reply, dict) else None
    results = articles.get("results") if isinstance(articles, dict) else None
    if not isinstance(results, list):
        raise _request_error(category, "the reply had no articles", reply, api_key)
    return results


def _send(query: dict[str, Any], category: str, api_key: str) -> httpx2.Response:
    tries_made = 0
    while True:
        tries_made += 1
        try:
            response = _post(query)
        except httpx2.RequestError as error:
            timed_out = isinstance(error, httpx2.TimeoutException)
            silence = f"no reply within {TIME_LIMIT_SECONDS:g} seconds"
            reason = silence if timed_out else "the connection failed"
            reply, can_retry = None, True
        else:
            if response.status_code == 200:
                return response
            reason = f"HTTP {response.status_code}"
            reply = _json_in(response)
            can_retry = response.status_code in (408, 429) or response.status_code >= 500
        if not can_retry or tries_made == MAX_TRIES:
            raise _request_error(category, f"tries made: {tries_made}. {reason}", reply, api_key)
        time.sleep(RETRY_WAIT_SECONDS)


def _post(query: dict[str, Any]) -> httpx2.Response:
    deadline = time.monotonic() + TIME_LIMIT_SECONDS
    body = bytearray()
    with httpx2.stream("POST", NEWS_URL, json=query, timeout=TIME_LIMIT_SECONDS) as response:
        for chunk in response.iter_bytes():
            body += chunk
            if time.monotonic() > deadline:
                raise httpx2.ReadTimeout("The reply was still arriving at the time limit")
    return httpx2.Response(response.status_code, content=bytes(body))


def _json_in(response: httpx2.Response) -> object:
    try:
        return response.json()
    except (ValueError, RecursionError):
        return None


def _request_error(category: str, reason: str, reply: object, api_key: str) -> NewsError:
    message = f"No news from {category}: {reason}"
    match reply:
        case {"error": str(detail)}:
            message += f": {detail}"
    return NewsError(message.replace(api_key, "[key]"))


def _save_day(daily_news: DailyNews, day_file: Path) -> None:
    articles = [
        {"title": article.title, "url": article.url, "topic": article.topic, "text": article.text}
        for article in daily_news.articles
    ]
    content = {"news_date": daily_news.news_date.isoformat(), "articles": articles}
    day_file.parent.mkdir(parents=True, exist_ok=True)
    temporary_file = day_file.with_suffix(".tmp")
    temporary_file.write_text(json.dumps(content), encoding="utf-8")
    temporary_file.replace(day_file)


def _read_day(day_file: Path, news_date: date) -> DailyNews:
    try:
        content = json.loads(day_file.read_text(encoding="utf-8"))
        if content["news_date"] == news_date.isoformat():
            return DailyNews(
                news_date=news_date,
                articles=tuple(
                    Article(
                        title=article["title"],
                        url=article["url"],
                        published_date=news_date,
                        topic=Topic(article["topic"]),
                        text=article["text"],
                    )
                    for article in content["articles"]
                ),
            )
    except (KeyError, TypeError, ValueError):
        pass
    raise NewsError(f"The saved news in {day_file} is broken. Delete it and run again")
