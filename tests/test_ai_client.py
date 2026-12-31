import json
import threading
import time
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest

from crossword import ai_client
from crossword.ai_client import AIClient, AIRequestError, AIService

KEY = "sk-fake-secret-key"
ANSWER = {"guesses": ["MARS"]}
SHORT_TIME_LIMIT = 0.3
GENEROUS_SECONDS = 20

Reply = Callable[["Connection"], None]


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


def test_a_connection_closed_halfway_is_an_error(provider: "Provider") -> None:
    provider.replies = [hangs_up_halfway()]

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


@pytest.mark.parametrize("status", [408, 409, 429, 500, 502, 503, 504])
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


@pytest.mark.parametrize("seconds", [0, 59, 60])
def test_a_short_wait_that_the_provider_asks_for_is_taken(
    provider: "Provider", waits: list[float], seconds: int
) -> None:
    provider.replies = [
        sends(429, {}, {"retry-after": str(seconds)}),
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


def test_a_request_may_take_two_minutes() -> None:
    assert ai_client.TIME_LIMIT_SECONDS == 120


def everything_shown_by(error: AIRequestError, client: AIClient) -> str:
    return f"{error} {error!r} {error.__context__!r} {error.__cause__!r} {client!r}"


def assert_dropped_at_the_time_limit(client: AIClient) -> None:
    started = time.monotonic()
    with pytest.raises(AIRequestError, match="tries made: 3.*no reply within"):
        client.ask("Solve 1A", "guesses")
    assert time.monotonic() - started < GENEROUS_SECONDS


@pytest.fixture(autouse=True)
def waits(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    asked: list[float] = []
    monkeypatch.setattr(time, "sleep", asked.append)
    return asked


@pytest.fixture(autouse=True)
def no_proxy(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setenv("no_proxy", "127.0.0.1")


@pytest.fixture
def short_time_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ai_client, "TIME_LIMIT_SECONDS", SHORT_TIME_LIMIT)


def client_for(provider: "Provider", request_limit: int = 10) -> AIClient:
    return AIClient(AIService(provider.url, KEY, "some-model"), request_limit=request_limit)


class Connection(BaseHTTPRequestHandler):
    server: "Provider"

    def do_POST(self) -> None:
        sent = self.rfile.read(int(self.headers["Content-Length"]))
        self.server.requests.append(json.loads(sent))
        replies = self.server.replies
        reply = replies.pop(0) if len(replies) > 1 else replies[0]
        reply(self)

    def log_message(self, format: str, *args: Any) -> None:
        pass


class Provider(ThreadingHTTPServer):
    def __init__(self) -> None:
        super().__init__(("127.0.0.1", 0), Connection)
        self.url = f"http://127.0.0.1:{self.server_port}/v1"
        self.requests: list[dict[str, Any]] = []
        self.replies: list[Reply] = [answers(json.dumps(ANSWER))]
        self.closing = threading.Event()


def sends(status: int, body: object, headers: dict[str, str] | None = None) -> Reply:
    def reply(connection: Connection) -> None:
        payload = (body if isinstance(body, str) else json.dumps(body)).encode()
        connection.send_response(status)
        connection.send_header("Content-Type", "application/json")
        connection.send_header("Content-Length", str(len(payload)))
        for header, value in (headers or {}).items():
            connection.send_header(header, value)
        connection.end_headers()
        connection.wfile.write(payload)

    return reply


def answers(
    text: object,
    usage: dict[str, Any] | None = None,
    in_the_choice: dict[str, Any] | None = None,
    beside_the_choices: dict[str, Any] | None = None,
) -> Reply:
    message = {"role": "assistant", "content": text}
    choice = {"index": 0, "message": message, "finish_reason": "stop", **(in_the_choice or {})}
    return sends(200, {"choices": [choice], "usage": usage, **(beside_the_choices or {})})


def stays_silent() -> Reply:
    def reply(connection: Connection) -> None:
        connection.server.closing.wait(30)

    return reply


def sends_one_space_at_a_time() -> Reply:
    def reply(connection: Connection) -> None:
        connection.send_response(200)
        connection.end_headers()
        for _ in range(30):
            if connection.server.closing.wait(SHORT_TIME_LIMIT / 3):
                return
            try:
                connection.wfile.write(b" ")
            except OSError:
                return

    return reply


def hangs_up_halfway() -> Reply:
    def reply(connection: Connection) -> None:
        connection.send_response(200)
        connection.send_header("Content-Length", "500")
        connection.end_headers()
        connection.wfile.write(b'{"choi')

    return reply


@pytest.fixture
def provider() -> Iterator[Provider]:
    server = Provider()
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    yield server
    server.closing.set()
    server.shutdown()
    server.server_close()
