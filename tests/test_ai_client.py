import json
import socket
import struct
import time
from typing import Any

import pytest

from crossword import ai_client
from crossword.ai_client import AIClient, AIRequestError, AIService
from tests import local_server
from tests.local_server import (
    ANSWER,
    SHORT_TIME_LIMIT,
    Connection,
    Provider,
    Reply,
    answers,
    hangs_up_halfway,
    sends,
    sends_one_space_at_a_time,
    stays_silent,
)

KEY = "sk-fake-secret-key"
TOO_LATE_SECONDS = 2.5


def resets_halfway(connection: Connection) -> None:
    connection.send_response(200)
    connection.send_header("Content-Length", "500")
    connection.end_headers()
    connection.wfile.write(b'{"choi')
    connection.server.closing.wait(0.1)
    drop_without_waiting = struct.pack("ii", 1, 0)
    connection.connection.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, drop_without_waiting)
    socket.close(connection.connection.detach())


provider = local_server.provider
no_proxy = local_server.no_proxy
waits = local_server.waits


@pytest.mark.parametrize(
    "text",
    [
        '{"guesses": ["MARS"]}',
        '```json\n{"guesses": ["MARS"]}\n```\n',
        'Here you go:\n{"guesses": ["MARS"]}',
        'Solving [1A]: {"guesses": ["MARS"]}',
        '[1A: 12" record] is LP. {"guesses": ["MARS"]}',
        '<think>use {braces} here</think>{"guesses": ["MARS"]}',
    ],
)
def test_the_reply_comes_back_as_a_dictionary(provider: "Provider", text: str) -> None:
    provider.replies = [answers(text)]

    assert client_for(provider).ask("Solve 1A", "guesses") == ANSWER


@pytest.mark.parametrize(
    ("reasoning_effort", "also_sent"),
    [
        (None, {}),
        ("", {}),
        ("low", {"reasoning_effort": "low"}),
        ("high", {"reasoning_effort": "high"}),
    ],
)
def test_the_provider_gets_the_prompt_the_model_and_any_reasoning_effort(
    provider: "Provider", reasoning_effort: str | None, also_sent: dict[str, str]
) -> None:
    service = AIService(provider.url, KEY, "some-model", reasoning_effort)

    AIClient(service, request_limit=10).ask("Solve 1A", "guesses")

    sent = {"model": "some-model", "messages": [{"role": "user", "content": "Solve 1A"}]}
    assert provider.requests == [sent | also_sent]


@pytest.mark.parametrize(
    "text",
    [
        None,
        [{"type": "text", "text": '{"guesses": ["MARS"]}'}],
        "I cannot help with that",
        '{"guesses": ["MARS"], "more": {}',
        '{"guesses": ["MARS"]}\nGood luck!',
        '<think>Maybe {"guesses": ["PLUTO"]}? No, wrong.</think> I cannot solve this.',
        'The 12" record: {"guesses": [{"word": "LP"}, {"word": "MARS"}',
        '{"guesses": {"1A": "MARS"}}, "sure": {"1A": 0.9}',
        '{"draft": {"guesses": ["PLUTO"]}}',
        '[{"guesses": ["MARS"]}]',
        "{}",
        '{"a": ' + "[" * 100_000 + "]" * 100_000 + "}",
    ],
)
def test_an_unusable_reply_is_an_error_and_never_an_answer(
    provider: "Provider", text: object
) -> None:
    provider.replies = [answers(text)]

    with pytest.raises(AIRequestError, match="tries made: 3"):
        client_for(provider).ask("Solve 1A", "guesses")


@pytest.mark.parametrize(
    ("in_the_choice", "beside_the_choices"),
    [
        ({"finish_reason": "length"}, {}),
        ({"finish_reason": "error"}, {}),
        ({"finish_reason": "content_filter"}, {}),
        ({"finish_reason": None}, {}),
        ({"error": {"message": "died", "code": 502}}, {}),
        ({}, {"error": {"message": "died", "code": 502}}),
    ],
)
def test_an_unfinished_reply_is_never_an_answer(
    provider: "Provider",
    in_the_choice: dict[str, Any],
    beside_the_choices: dict[str, Any],
) -> None:
    provider.replies = [answers(json.dumps(ANSWER), None, in_the_choice, beside_the_choices)]

    with pytest.raises(AIRequestError, match="tries made: 3.*not finished"):
        client_for(provider).ask("Solve 1A", "guesses")


@pytest.mark.parametrize(
    ("body", "reason"),
    [
        ({"error": {"message": "upstream is down", "code": 502}}, "no reply: upstream is down"),
        ({"choices": []}, "no reply"),
        ("<html>oops</html>", "no reply"),
    ],
)
def test_a_response_without_a_reply_is_an_error(
    provider: "Provider", body: object, reason: str
) -> None:
    provider.replies = [sends(200, body)]

    with pytest.raises(AIRequestError, match=f"tries made: 3.*{reason}"):
        client_for(provider).ask("Solve 1A", "guesses")


@pytest.mark.parametrize(
    "broken_reply",
    [
        hangs_up_halfway(),
        sends(200, "not zipped", {"content-encoding": "gzip"}),
        lambda connection: None,
        resets_halfway,
    ],
)
def test_a_broken_response_is_a_connection_failure(
    provider: "Provider", broken_reply: Reply
) -> None:
    provider.replies = [broken_reply]

    with pytest.raises(AIRequestError, match="tries made: 3.*connection failed"):
        client_for(provider).ask("Solve 1A", "guesses")


def test_a_silent_provider_is_dropped_at_the_time_limit(
    provider: "Provider", short_time_limit: None
) -> None:
    provider.replies = [stays_silent()]

    assert_dropped_at_the_time_limit(client_for(provider))


def test_a_trickling_reply_is_dropped_at_the_time_limit(
    provider: "Provider", short_time_limit: None
) -> None:
    provider.replies = [sends_one_space_at_a_time()]

    assert_dropped_at_the_time_limit(client_for(provider))


@pytest.mark.parametrize("seconds", [119, 120])
def test_each_reply_that_finishes_within_two_minutes_is_kept(
    provider: "Provider", clock: list[float], seconds: int
) -> None:
    good_reply = answers(json.dumps(ANSWER))
    provider.replies = [later(clock, seconds, sends(500, {})), later(clock, seconds, good_reply)]
    client = client_for(provider)

    assert client.ask("Solve 1A", "guesses") == ANSWER
    assert client.ask("Solve 2D", "guesses") == ANSWER


def test_a_reply_that_finishes_after_two_minutes_is_dropped(
    provider: "Provider", clock: list[float]
) -> None:
    provider.replies = [later(clock, 121, answers(json.dumps(ANSWER)))]

    with pytest.raises(AIRequestError, match="tries made: 3.*no reply within 120 seconds"):
        client_for(provider).ask("Solve 1A", "guesses")


@pytest.mark.parametrize("status", [408, 409, 429, 500, 502, 503, 504, 529])
def test_a_busy_provider_is_asked_again(provider: "Provider", status: int) -> None:
    provider.replies = [sends(status, {}), answers(json.dumps(ANSWER))]

    assert client_for(provider).ask("Solve 1A", "guesses") == ANSWER
    assert len(provider.requests) == 2


@pytest.mark.parametrize("status", [307, 400, 401, 402, 403, 404, 422])
def test_a_refusal_that_will_not_change_fails_at_once(
    provider: "Provider", waits: list[float], status: int
) -> None:
    provider.replies = [sends(status, {}, {"location": "/v1/elsewhere"})]

    with pytest.raises(AIRequestError, match="tries made: 1"):
        client_for(provider).ask("Solve 1A", "guesses")

    assert (len(provider.requests), waits) == (1, [])


def test_an_unusable_reply_is_asked_for_again(provider: "Provider") -> None:
    provider.replies = [answers(None), answers(json.dumps(ANSWER))]

    assert client_for(provider).ask("Solve 1A", "guesses") == ANSWER


def test_it_gives_up_after_three_tries_with_longer_waits(
    provider: "Provider", waits: list[float]
) -> None:
    provider.replies = [sends(429, {})]

    with pytest.raises(AIRequestError, match="tries made: 3"):
        client_for(provider).ask("Solve 1A", "guesses")

    assert (len(provider.requests), waits) == (3, [2, 4])


@pytest.mark.parametrize("status", [429, 503])
@pytest.mark.parametrize("seconds", [0, 59, 60])
def test_a_short_wait_that_the_provider_asks_for_is_taken(
    provider: "Provider", waits: list[float], status: int, seconds: int
) -> None:
    provider.replies = [
        sends(status, {}, {"retry-after": str(seconds)}),
        answers(json.dumps(ANSWER)),
    ]

    assert client_for(provider).ask("Solve 1A", "guesses") == ANSWER
    assert waits == [seconds]


@pytest.mark.parametrize("seconds", ["61", "864", "inf"])
def test_a_long_wait_stops_with_a_clear_message(
    provider: "Provider", waits: list[float], seconds: str
) -> None:
    provider.replies = [sends(429, {}, {"retry-after": seconds})]

    with pytest.raises(AIRequestError, match=f"wait of {seconds} seconds.*run again later"):
        client_for(provider).ask("Solve 1A", "guesses")

    assert (len(provider.requests), waits) == (1, [])


@pytest.mark.parametrize("header", ["soon", "-5", "nan"])
def test_a_wait_that_makes_no_sense_is_ignored(
    provider: "Provider", waits: list[float], header: str
) -> None:
    provider.replies = [sends(429, {}, {"retry-after": header}), answers(json.dumps(ANSWER))]

    client_for(provider).ask("Solve 1A", "guesses")

    assert waits == [2]


def test_every_try_counts_towards_the_request_limit(
    provider: "Provider", waits: list[float]
) -> None:
    provider.replies = [sends(429, {})]
    client = client_for(provider, request_limit=2)

    with pytest.raises(AIRequestError, match="tries made: 2.*request limit of 2"):
        client.ask("Solve 1A", "guesses")

    assert (client.requests_made, len(provider.requests), waits) == (2, 2, [2])


def test_no_request_is_sent_once_the_limit_is_used_up(provider: "Provider") -> None:
    client = client_for(provider, request_limit=1)
    client.ask("Solve 1A", "guesses")

    with pytest.raises(AIRequestError, match="tries made: 0.*request limit of 1"):
        client.ask("Solve 2D", "guesses")

    assert len(provider.requests) == 1


def test_an_error_says_what_failed_and_which_model(provider: "Provider") -> None:
    provider.replies = [sends(401, {"error": {"message": "wrong key"}})]

    with pytest.raises(AIRequestError, match="some-model.*tries made: 1.*401.*wrong key"):
        client_for(provider).ask("Solve 1A", "guesses")


@pytest.mark.parametrize("status", [200, 401])
def test_the_key_is_never_shown(provider: "Provider", status: int) -> None:
    provider.replies = [sends(status, {"error": {"message": f"Incorrect key: {KEY}"}})]
    client = client_for(provider)

    with pytest.raises(AIRequestError) as raised:
        client.ask("Solve 1A", "guesses")

    assert KEY not in everything_shown_by(raised.value, client)


def test_a_provider_that_repeats_the_prompt_is_not_quoted(provider: "Provider") -> None:
    article = "The town opened a new park on Monday and its pond holds orange fish."
    echo = f"Bad input: {article[9:50]}"
    provider.replies = [sends(400, {"error": {"message": echo}})]

    with pytest.raises(AIRequestError) as raised:
        client_for(provider).ask(f"Write clues.\n{article}", "clues")

    assert "HTTP 400" in str(raised.value)
    assert "new park" not in str(raised.value)


@pytest.mark.parametrize("url", ["http://localhost:80a/v1", "http://[::1/v1"])
def test_a_mistyped_address_is_an_error_that_names_the_model(url: str) -> None:
    with pytest.raises(AIRequestError, match="address for some-model"):
        AIClient(AIService(url, KEY, "some-model"), request_limit=1)


def test_printing_a_service_does_not_show_its_key() -> None:
    assert KEY not in repr(AIService("https://example.com/v1", KEY, "some-model"))


@pytest.mark.parametrize(
    ("key", "prompt"), [("sk-secret\u2026", "Solve 1A"), (KEY, "Solve \ud800")]
)
def test_text_that_cannot_be_sent_fails_at_once_without_showing_the_key(
    provider: "Provider", key: str, prompt: str
) -> None:
    client = AIClient(AIService(provider.url, key, "some-model"), request_limit=10)

    with pytest.raises(AIRequestError, match="tries made: 1.*cannot be sent") as raised:
        client.ask(prompt, "guesses")

    assert key not in everything_shown_by(raised.value, client)
    assert (raised.value.__context__, raised.value.__cause__) == (None, None)


def test_an_empty_key_is_refused_at_once(provider: "Provider") -> None:
    with pytest.raises(AIRequestError, match="No key"):
        AIClient(AIService(provider.url, "", "some-model"), request_limit=10)


def test_tokens_are_added_up_including_cached_ones(provider: "Provider") -> None:
    usage = {"total_tokens": 120, "prompt_tokens_details": {"cached_tokens": 80}}
    provider.replies = [answers(None, usage), answers(json.dumps(ANSWER), usage)]
    client = client_for(provider)

    client.ask("Solve 1A", "guesses")
    client.ask("Solve 2D", "guesses")

    assert (client.tokens_used, client.cached_tokens_used) == (360, 240)


def test_the_provider_is_told_that_a_request_may_take_two_minutes(
    provider: "Provider",
) -> None:
    told: list[float] = []

    def reply(connection: Connection) -> None:
        told.append(float(connection.headers["x-stainless-read-timeout"]))
        answers(json.dumps(ANSWER))(connection)

    provider.replies = [reply]

    client_for(provider).ask("Solve 1A", "guesses")

    assert told == [120]


def everything_shown_by(error: AIRequestError, client: AIClient) -> str:
    return f"{error} {error!r} {error.__context__!r} {error.__cause__!r} {client!r}"


def assert_dropped_at_the_time_limit(client: AIClient) -> None:
    started = time.monotonic()
    with pytest.raises(AIRequestError, match="tries made: 3.*no reply within"):
        client.ask("Solve 1A", "guesses")
    assert time.monotonic() - started < TOO_LATE_SECONDS


@pytest.fixture
def short_time_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ai_client, "TIME_LIMIT_SECONDS", SHORT_TIME_LIMIT)


@pytest.fixture
def clock(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    seconds_passed = [0.0]
    monkeypatch.setattr(time, "monotonic", lambda: seconds_passed[0])
    return seconds_passed


def later(clock: list[float], seconds: int, then: Reply) -> Reply:
    def reply(connection: Connection) -> None:
        clock[0] += seconds
        then(connection)

    return reply


def client_for(provider: "Provider", request_limit: int = 10) -> AIClient:
    return AIClient(AIService(provider.url, KEY, "some-model"), request_limit=request_limit)
