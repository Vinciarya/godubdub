import gzip
import json
import socket
import time
from collections import Counter
from itertools import count
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import httpx2
import pytest

from crossword import news
from crossword.data_classes import DailyNews, Topic
from crossword.news import NewsError, load_daily_news
from tests import local_server
from tests.examples import NEWS_DATE

KEY = "news-fake-secret-key"

SPORTS = "news/Sports"
ENTERTAINMENT = "news/Arts_and_Entertainment"
POLITICS = "news/Politics"
BUSINESS = "news/Business"
TECHNOLOGY = "news/Technology"
HEALTH = "news/Health"
NEEDED = {SPORTS: 6, ENTERTAINMENT: 6, POLITICS: 2, BUSINESS: 2, TECHNOLOGY: 2, HEALTH: 3}

Result = dict[str, Any]
Results = dict[str, list[Result]]

provider = local_server.provider
no_proxy = local_server.no_proxy
waits = local_server.waits


def test_a_day_has_six_articles_for_each_persona_and_three_more(
    service: "local_server.Provider", tmp_path: Path
) -> None:
    daily_news = load_daily_news(NEWS_DATE, KEY, tmp_path)

    assert daily_news.news_date == NEWS_DATE
    assert Counter(article.topic for article in daily_news.articles) == {
        Topic.SPORTS: 6,
        Topic.ENTERTAINMENT: 6,
        Topic.CURRENT_AFFAIRS: 6,
        Topic.OTHER: 3,
    }


def test_an_article_keeps_its_title_link_date_and_full_text(
    service: "local_server.Provider", tmp_path: Path
) -> None:
    first = an_article("first", title="Town opens a park", body="green " * 120)
    serve(service, plenty_with(SPORTS, first))

    article = load_daily_news(NEWS_DATE, KEY, tmp_path).articles[0]

    assert (article.title, article.url, article.published_date, article.topic, article.text) == (
        "Town opens a park",
        "https://example.com/news/first",
        NEWS_DATE,
        Topic.SPORTS,
        "green " * 120,
    )


def test_current_affairs_takes_two_each_from_politics_business_and_technology(
    service: "local_server.Provider", tmp_path: Path
) -> None:
    daily_news = load_daily_news(NEWS_DATE, KEY, tmp_path)

    sections = Counter(
        article.url.split("/")[-1].split("-")[0]
        for article in daily_news.articles
        if article.topic is Topic.CURRENT_AFFAIRS
    )
    assert sections == {"Politics": 2, "Business": 2, "Technology": 2}


def test_one_request_is_made_for_each_category_and_day(
    service: "local_server.Provider", tmp_path: Path
) -> None:
    load_daily_news(NEWS_DATE, KEY, tmp_path)

    assert [sent["categoryUri"] for sent in service.requests] == list(NEEDED)
    assert service.requests[0] == {
        "apiKey": KEY,
        "categoryUri": SPORTS,
        "lang": "eng",
        "dateStart": "2026-12-30",
        "dateEnd": "2026-12-30",
        "articlesCount": 100,
        "articlesPage": 1,
        "articlesSortBy": "socialScore",
        "isDuplicateFilter": "skipDuplicates",
        "dataType": ["news"],
        "resultType": "articles",
    }


@pytest.fixture
def service(
    provider: "local_server.Provider", monkeypatch: pytest.MonkeyPatch
) -> "local_server.Provider":
    monkeypatch.setattr(news, "NEWS_URL", provider.url)
    serve(provider, plenty())
    return provider


def serve(service: "local_server.Provider", results: Results) -> None:
    def reply(connection: local_server.Connection) -> None:
        category = connection.server.requests[-1]["categoryUri"]
        found = {"results": results[category]}
        local_server.sends(200, {"articles": found})(connection)

    service.replies = [reply]


def an_article(name: str, **changes: Any) -> Result:
    return {
        "title": f"Headline {name}",
        "body": "word " * 200,
        "url": f"https://example.com/news/{name}",
        "date": "2026-12-30",
        "dateTimePub": "2026-12-30T09:15:00Z",
        "lang": "eng",
        "source": {"uri": f"{name}.example.com"},
        **changes,
    }


def plenty() -> Results:
    return {
        category: [an_article(f"{category.removeprefix('news/')}-{n}") for n in range(count + 1)]
        for category, count in NEEDED.items()
    }


def plenty_with(category: str, *first: Result) -> Results:
    results = plenty()
    results[category] = [*first, *results[category]]
    return results


@pytest.mark.parametrize(
    ("words", "kept"),
    [(99, False), (100, True), (101, True), (499, True), (500, True), (501, False)],
)
def test_an_article_has_100_to_500_words(
    service: "local_server.Provider", tmp_path: Path, words: int, kept: bool
) -> None:
    probe = an_article("probe", body="word\n" * words)

    assert is_chosen(service, tmp_path, probe) == kept


@pytest.mark.parametrize(
    ("published", "kept"),
    [
        ("2026-12-29T23:59:00Z", False),
        ("2026-12-30T00:00:00Z", True),
        ("2026-12-30T00:01:00Z", True),
        ("2026-12-30T23:59:00Z", True),
        ("2026-12-31T00:00:00Z", False),
        ("2026-12-31T04:00:00+05:30", True),
        ("2026-12-30T04:00:00+05:30", False),
        ("2026-12-30T09:15:00", False),
        ("2018-12-30T09:15:00Z", False),
        ("yesterday", False),
        ("0001-01-01T00:00:00+05:00", False),
    ],
)
def test_an_article_was_published_on_the_utc_day_asked_for(
    service: "local_server.Provider", tmp_path: Path, published: str, kept: bool
) -> None:
    probe = an_article("probe", date="2026-12-30", dateTimePub=published)

    assert is_chosen(service, tmp_path, probe) == kept


def test_the_services_own_date_field_is_not_used(
    service: "local_server.Provider", tmp_path: Path
) -> None:
    probe = an_article("probe", date="2021-03-04")

    assert is_chosen(service, tmp_path, probe)


@pytest.mark.parametrize(
    "changes",
    [
        {"lang": "deu"},
        {"title": ""},
        {"title": " ?! "},
        {"title": None},
        {"body": None},
        {"url": "ftp://example.com/news/probe"},
        {"url": 7},
        {"source": {}},
        {"source": None},
        {"source": {"uri": None}},
        {"dateTimePub": None},
        {"lang": None},
    ],
)
def test_an_unusable_article_is_skipped(
    service: "local_server.Provider", tmp_path: Path, changes: Result
) -> None:
    assert not is_chosen(service, tmp_path, an_article("probe", **changes))


@pytest.mark.parametrize("result", ["not an article", 7, None, [], {}])
def test_a_result_that_is_not_an_article_is_skipped(
    service: "local_server.Provider", tmp_path: Path, result: Any
) -> None:
    serve(service, plenty_with(SPORTS, result))

    assert len(load_daily_news(NEWS_DATE, KEY, tmp_path).articles) == 21


def test_a_headline_inside_part_of_a_word_is_not_a_repeat(
    service: "local_server.Provider", tmp_path: Path
) -> None:
    short = an_article("short", title="Town opens a park")
    longer = an_article("longer", title="Town opens a parking garage")
    serve(service, plenty_with(SPORTS, short, longer))

    assert {"short", "longer"} <= names(load_daily_news(NEWS_DATE, KEY, tmp_path))


def test_one_outlet_gives_at_most_two_articles_in_the_whole_day(
    service: "local_server.Provider", tmp_path: Path
) -> None:
    one_outlet = {"source": {"uri": "busy.example.com"}}
    results = plenty_with(SPORTS, an_article("first", **one_outlet))
    results[ENTERTAINMENT].insert(0, an_article("second", **one_outlet))
    results[HEALTH].insert(0, an_article("third", **one_outlet))
    serve(service, results)

    assert names(load_daily_news(NEWS_DATE, KEY, tmp_path)) & {"first", "second", "third"} == {
        "first",
        "second",
    }


def test_the_third_article_from_an_outlet_is_skipped_within_one_category(
    service: "local_server.Provider", tmp_path: Path
) -> None:
    same = [an_article(name, source={"uri": "busy.example.com"}) for name in ("a", "b", "c")]
    serve(service, plenty_with(SPORTS, *same))

    assert names(load_daily_news(NEWS_DATE, KEY, tmp_path)) & {"a", "b", "c"} == {"a", "b"}


@pytest.mark.parametrize(
    "repeat",
    [
        {"url": "https://example.com/news/original", "title": "Other words"},
        {"title": "HEADLINE ORIGINAL!"},
        {"title": "Newtown Inc.: Headline original"},
        {"title": "Headline original - Two News"},
        {"title": "Original"},
    ],
)
@pytest.mark.parametrize("category", [SPORTS, HEALTH])
def test_a_story_is_used_only_once(
    service: "local_server.Provider", tmp_path: Path, repeat: Result, category: str
) -> None:
    results = plenty_with(SPORTS, an_article("original"))
    results[category].insert(1, an_article("repeat", **repeat))
    serve(service, results)

    daily_news = load_daily_news(NEWS_DATE, KEY, tmp_path)

    urls = [article.url for article in daily_news.articles]
    assert len(urls) == len(set(urls))
    assert "repeat" not in names(daily_news)
    assert "Other words" not in [article.title for article in daily_news.articles]


@pytest.mark.parametrize(
    "title",
    [
        "Three dead after ferry capsizes",
        "Man ARRESTED over city centre row",
        "Teenager shot dead near school gates",
        "War enters a second winter",
        "Cyber attack hits the port",
        "Hacker takes customer records",
        "Tributes paid to youth coach",
        "Factory blast leaves dozens hurt",
        "Earthquake flattens villages",
        "Drummer passes away at 70",
        "Climber loses life on north face",
        "Former minister jailed for fraud",
    ],
)
def test_a_headline_about_death_crime_or_disaster_is_skipped(
    service: "local_server.Provider", tmp_path: Path, title: str
) -> None:
    assert not is_chosen(service, tmp_path, an_article("probe", title=title))


@pytest.mark.parametrize(
    "title",
    [
        "Arsenal shot down Chelsea in derby",
        "Killer goal seals the title",
        "Late shot wins the derby",
        "New deadline for the stadium",
        "Skill and courage win the day",
    ],
)
def test_a_headline_that_only_sounds_violent_is_kept(
    service: "local_server.Provider", tmp_path: Path, title: str
) -> None:
    assert is_chosen(service, tmp_path, an_article("probe", title=title))


@pytest.mark.parametrize(
    ("body", "kept"),
    [
        ("word " * 49 + "stabbed " + "word " * 100, False),
        ("word " * 50 + "stabbed " + "word " * 100, True),
        ("He was Killed. " + "word " * 100, False),
        ("The shot from range flew in. " + "word " * 100, True),
        ("Police closed the road. " + "word " * 100, False),
        ("The crash happened at dawn. " + "word " * 100, False),
    ],
)
def test_the_first_50_words_are_checked_too(
    service: "local_server.Provider", tmp_path: Path, body: str, kept: bool
) -> None:
    assert is_chosen(service, tmp_path, an_article("probe", body=body)) == kept


def test_the_same_reply_gives_the_same_articles(
    service: "local_server.Provider", tmp_path: Path
) -> None:
    first = load_daily_news(NEWS_DATE, KEY, tmp_path / "first")

    assert load_daily_news(NEWS_DATE, KEY, tmp_path / "second") == first
    assert [article.title for article in first.articles][:3] == [
        "Headline Sports-0",
        "Headline Sports-1",
        "Headline Sports-2",
    ]


def names(daily_news: DailyNews) -> set[str]:
    return {
        article.url.removeprefix("https://example.com/news/") for article in daily_news.articles
    }


def is_chosen(service: "local_server.Provider", folder: Path, probe: Result) -> bool:
    serve(service, plenty_with(SPORTS, probe))
    daily_news = load_daily_news(NEWS_DATE, KEY, folder)
    return probe["title"] in [article.title for article in daily_news.articles]


def test_a_saved_day_is_read_without_a_request_or_a_key(
    service: "local_server.Provider", tmp_path: Path
) -> None:
    first = load_daily_news(NEWS_DATE, KEY, tmp_path)
    service.requests.clear()

    assert load_daily_news(NEWS_DATE, "", tmp_path) == first
    assert service.requests == []


def test_each_day_is_saved_as_one_file_in_the_folder(
    service: "local_server.Provider", tmp_path: Path
) -> None:
    folder = tmp_path / "data" / "news"

    load_daily_news(NEWS_DATE, KEY, folder)

    assert [file.name for file in folder.iterdir()] == ["2026-12-30.json"]
    saved = json.loads((folder / "2026-12-30.json").read_text(encoding="utf-8"))
    assert (saved["news_date"], len(saved["articles"])) == ("2026-12-30", 21)


def test_a_half_written_temporary_file_is_not_read_as_a_day(
    service: "local_server.Provider", tmp_path: Path
) -> None:
    (tmp_path / "2026-12-30.tmp").write_text('{"news_date": "2026-', encoding="utf-8")

    assert len(load_daily_news(NEWS_DATE, KEY, tmp_path).articles) == 21
    assert [file.name for file in tmp_path.iterdir()] == ["2026-12-30.json"]


def test_a_crash_while_saving_leaves_no_day_file(
    service: "local_server.Provider", tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def crash(*_: object) -> None:
        raise OSError("the disk is gone")

    monkeypatch.setattr(Path, "replace", crash)

    with pytest.raises(OSError, match="disk is gone"):
        load_daily_news(NEWS_DATE, KEY, tmp_path)

    assert not (tmp_path / "2026-12-30.json").exists()


@pytest.mark.parametrize(
    "content",
    [
        "",
        '{"news_date": "2026-12-30", "articles": [',
        "[]",
        '{"news_date": "2026-12-30"}',
        '{"news_date": "2026-12-30", "articles": [{"title": "Town opens a park"}]}',
        '{"news_date": "2026-12-29", "articles": []}',
    ],
)
def test_a_broken_saved_day_is_an_error_that_names_the_file(
    service: "local_server.Provider", tmp_path: Path, content: str
) -> None:
    (tmp_path / "2026-12-30.json").write_text(content, encoding="utf-8")

    with pytest.raises(NewsError, match="2026-12-30.json.*Delete"):
        load_daily_news(NEWS_DATE, KEY, tmp_path)


@pytest.mark.parametrize("category", list(NEEDED))
def test_exactly_enough_articles_is_enough_and_one_fewer_is_an_error(
    service: "local_server.Provider", tmp_path: Path, category: str
) -> None:
    results = plenty()
    results[category] = results[category][: NEEDED[category]]
    serve(service, results)
    assert len(load_daily_news(NEWS_DATE, KEY, tmp_path / "enough").articles) == 21

    results[category] = results[category][1:]
    needed = NEEDED[category]
    found = f"{category} needs {needed} usable articles, found {needed - 1} of {needed - 1}"
    assert_fails(tmp_path / "short", found)


def test_no_results_is_an_error(service: "local_server.Provider", tmp_path: Path) -> None:
    serve(service, {SPORTS: []})

    assert_fails(tmp_path, "news/Sports needs 6 usable articles, found 0 of 0")


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        ("<html>oops</html>", "not JSON"),
        ("", "not JSON"),
        ('{"articles": {"results": [', "not JSON"),
        ("[" * 100_000, "not JSON"),
        ({"error": "You have used all tokens"}, "no articles: You have used all tokens"),
        ({"articles": {}}, "no articles"),
        ({"articles": {"results": "many"}}, "no articles"),
        ([], "no articles"),
    ],
)
def test_a_reply_without_articles_is_an_error_and_is_not_asked_again(
    service: "local_server.Provider", tmp_path: Path, body: object, reason: str
) -> None:
    service.replies = [local_server.sends(200, body)]

    assert_fails(tmp_path, f"news/Sports.*{reason}")
    assert len(service.requests) == 1


@pytest.mark.parametrize("status", [301, 400, 401, 403, 404])
def test_a_refusal_fails_at_once(
    service: "local_server.Provider", tmp_path: Path, waits: list[float], status: int
) -> None:
    body = {"error": "Invalid API key"}
    service.replies = [local_server.sends(status, body, {"location": "/elsewhere"})]

    assert_fails(tmp_path, f"tries made: 1.*HTTP {status}: Invalid API key")
    assert (len(service.requests), waits) == (1, [])


@pytest.mark.parametrize("status", [408, 429, 500, 502, 503, 504])
def test_a_busy_service_is_tried_three_times(
    service: "local_server.Provider", tmp_path: Path, waits: list[float], status: int
) -> None:
    service.replies = [local_server.sends(status, {})]

    assert_fails(tmp_path, f"tries made: 3.*HTTP {status}")
    assert (len(service.requests), waits) == (3, [2, 2])


def test_a_busy_service_can_answer_on_the_third_try(
    service: "local_server.Provider", tmp_path: Path
) -> None:
    serve(service, plenty())
    busy = local_server.sends(503, {})
    service.replies = [busy, busy, *service.replies]

    assert len(load_daily_news(NEWS_DATE, KEY, tmp_path).articles) == 21


def test_a_slow_service_is_dropped_at_the_time_limit(
    service: "local_server.Provider", tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(news, "TIME_LIMIT_SECONDS", 0.3)
    service.replies = [local_server.stays_silent()]
    started = time.monotonic()

    assert_fails(tmp_path, "tries made: 3.*no reply within 0.3 seconds")
    assert time.monotonic() - started < local_server.GENEROUS_SECONDS


def test_a_compressed_reply_is_read(service: "local_server.Provider", tmp_path: Path) -> None:
    def compressed(connection: local_server.Connection) -> None:
        category = connection.server.requests[-1]["categoryUri"]
        found = {"articles": {"results": plenty()[category]}}
        payload = gzip.compress(json.dumps(found).encode())
        connection.send_response(200)
        connection.send_header("Content-Encoding", "gzip")
        connection.send_header("Content-Length", str(len(payload)))
        connection.end_headers()
        connection.wfile.write(payload)

    service.replies = [compressed]

    assert len(load_daily_news(NEWS_DATE, KEY, tmp_path).articles) == 21


def test_a_trickling_reply_is_dropped_at_the_time_limit(
    service: "local_server.Provider", tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(news, "TIME_LIMIT_SECONDS", local_server.SHORT_TIME_LIMIT)
    service.replies = [local_server.sends_one_space_at_a_time()]

    assert_fails(tmp_path, "tries made: 3.*no reply within 0.3 seconds")


def test_a_connection_closed_halfway_is_tried_three_times(
    service: "local_server.Provider", tmp_path: Path
) -> None:
    service.replies = [local_server.hangs_up_halfway()]

    assert_fails(tmp_path, "tries made: 3.*connection failed")
    assert len(service.requests) == 3


def test_each_request_is_sent_with_a_time_limit_of_one_minute(
    service: "local_server.Provider", tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    send = httpx2.HTTPTransport.handle_request
    limits: list[object] = []

    def note_the_limit(transport: httpx2.HTTPTransport, request: httpx2.Request) -> object:
        limits.append(request.extensions["timeout"])
        return send(transport, request)

    monkeypatch.setattr(httpx2.HTTPTransport, "handle_request", note_the_limit)

    load_daily_news(NEWS_DATE, KEY, tmp_path)

    assert limits == [{"connect": 60, "read": 60, "write": 60, "pool": 60}] * 6


def test_a_reply_read_inside_one_minute_is_accepted(
    service: "local_server.Provider", tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    serve(service, {SPORTS: []})
    pass_seconds_at_each_clock_reading(monkeypatch, 59)

    assert_fails(tmp_path, "found 0 of 0")


def test_a_reply_still_arriving_after_one_minute_is_dropped(
    service: "local_server.Provider", tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    serve(service, {SPORTS: []})
    pass_seconds_at_each_clock_reading(monkeypatch, 61)

    assert_fails(tmp_path, "tries made: 3. no reply within 60 seconds")


def test_a_refused_connection_is_tried_three_times(
    service: "local_server.Provider",
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    waits: list[float],
) -> None:
    with socket.socket() as closed_door:
        closed_door.bind(("127.0.0.1", 0))
        monkeypatch.setattr(news, "NEWS_URL", f"http://127.0.0.1:{closed_door.getsockname()[1]}")

        assert_fails(tmp_path, "tries made: 3. the connection failed")

    assert waits == [2, 2]


def test_an_empty_key_is_refused_before_any_request(
    service: "local_server.Provider", tmp_path: Path
) -> None:
    with pytest.raises(NewsError, match="No key"):
        load_daily_news(NEWS_DATE, "", tmp_path)

    assert service.requests == []


@pytest.mark.parametrize("status", [200, 401, 500])
def test_the_key_is_never_shown_even_when_the_service_repeats_it(
    service: "local_server.Provider", tmp_path: Path, status: int
) -> None:
    service.replies = [local_server.sends(status, {"error": f"Bad key {KEY}"})]

    error = assert_fails(tmp_path, r"Bad key \[key\]")

    assert KEY not in f"{error} {error!r}"
    assert (error.__context__, error.__cause__) == (None, None)


@pytest.mark.parametrize("reply", [local_server.hangs_up_halfway(), local_server.sends(200, "<")])
def test_an_error_does_not_carry_the_request_that_holds_the_key(
    service: "local_server.Provider", tmp_path: Path, reply: "local_server.Reply"
) -> None:
    service.replies = [reply]

    error = assert_fails(tmp_path, "news/Sports")

    assert (error.__context__, error.__cause__) == (None, None)


def pass_seconds_at_each_clock_reading(monkeypatch: pytest.MonkeyPatch, seconds: int) -> None:
    readings = count(step=seconds)
    clock = SimpleNamespace(monotonic=lambda: next(readings), sleep=time.sleep)
    monkeypatch.setattr(news, "time", clock)


def assert_fails(folder: Path, reason: str) -> NewsError:
    with pytest.raises(NewsError, match=reason) as raised:
        load_daily_news(NEWS_DATE, KEY, folder)
    assert not (folder / "2026-12-30.json").exists()
    return raised.value
