import json
import threading
import time
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest

from crossword import ai_client
from crossword.ai_client import AIClient, AIRequestError

KEY = "sk-fake-secret-key"
ANSWER = {"guesses": ["MARS"]}
SHORT_TIME_LIMIT = 0.3

Reply = Callable[["Connection"], None]


def test_the_reply_comes_back_as_a_dictionary(provider: "Provider") -> None:
    provider.replies = [answers(json.dumps(ANSWER))]

    assert client_for(provider).ask("Solve 1A") == ANSWER


def test_the_prompt_and_model_reach_the_provider(provider: "Provider") -> None:
    client_for(provider).ask("Solve 1A")

    assert provider.requests == [
        {"model": "some-model", "messages": [{"role": "user", "content": "Solve 1A"}]}
    ]


@pytest.mark.parametrize(
    "text",
    [
        '```json\n{"guesses": ["MARS"]}\n```',
        'Here you go:\n{"guesses": ["MARS"]}\nGood luck!',
    ],
)
def test_json_is_found_inside_fences_and_other_text(provider: "Provider", text: str) -> None:
    provider.replies = [answers(text)]

    assert client_for(provider).ask("Solve 1A") == ANSWER


@pytest.mark.parametrize(
    "text",
    [
        None,
        "I cannot help with that",
        '{"guesses": ["MARS"], "more": {}',
        '{"guesses": []} or {"guesses": ["MARS"]}',
        '[{"guesses": ["MARS"]}]',
        "{}",
        "[" * 100_000 + "]" * 100_000,
    ],
)
def test_an_unusable_reply_is_an_error_and_never_an_answer(
    provider: "Provider", text: str | None
) -> None:
    provider.replies = [answers(text)]

    with pytest.raises(AIRequestError):
        client_for(provider).ask("Solve 1A")


@pytest.mark.parametrize(
    ("status", "body"),
    [
        (200, {"error": {"message": "upstream is down", "code": 502}}),
        (200, {"choices": []}),
        (200, "<html>oops</html>"),
        (401, {"error": {"message": "wrong key"}}),
    ],
)
def test_a_refused_or_broken_response_is_an_error(
    provider: "Provider", status: int, body: object
) -> None:
    provider.replies = [sends(status, body)]

    with pytest.raises(AIRequestError):
        client_for(provider).ask("Solve 1A")


def test_a_connection_closed_halfway_is_an_error(provider: "Provider") -> None:
    provider.replies = [hangs_up_halfway()]

    with pytest.raises(AIRequestError, match="connection failed"):
        client_for(provider).ask("Solve 1A")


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


def test_an_error_says_what_failed_and_which_model(provider: "Provider") -> None:
    provider.replies = [sends(401, {"error": {"message": "wrong key"}})]

    with pytest.raises(AIRequestError, match="some-model.*tries made: 1.*401.*wrong key"):
        client_for(provider).ask("Solve 1A")


def test_the_key_is_never_shown(provider: "Provider") -> None:
    provider.replies = [sends(401, {"error": {"message": f"Incorrect key: {KEY}"}})]
    client = client_for(provider)

    with pytest.raises(AIRequestError) as raised:
        client.ask("Solve 1A")

    error = raised.value
    assert KEY not in f"{error} {error!r} {error.__context__!r} {error.__cause__!r} {client!r}"


def test_an_empty_key_is_refused_at_once(provider: "Provider") -> None:
    with pytest.raises(AIRequestError, match="No key"):
        AIClient(provider.url, "", "some-model", request_limit=10)


def test_tokens_are_added_up_including_cached_ones(provider: "Provider") -> None:
    usage = {"total_tokens": 120, "prompt_tokens_details": {"cached_tokens": 80}}
    provider.replies = [answers(json.dumps(ANSWER), usage)]
    client = client_for(provider)

    client.ask("Solve 1A")
    client.ask("Solve 2D")

    assert (client.tokens_used, client.cached_tokens_used) == (240, 160)


def assert_dropped_at_the_time_limit(client: AIClient) -> None:
    started = time.monotonic()
    with pytest.raises(AIRequestError, match="no reply within"):
        client.ask("Solve 1A")
    assert time.monotonic() - started < 6 * SHORT_TIME_LIMIT


@pytest.fixture
def short_time_limit(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(ai_client, "TIME_LIMIT_SECONDS", SHORT_TIME_LIMIT)


def client_for(provider: "Provider", request_limit: int = 10) -> AIClient:
    return AIClient(provider.url, KEY, "some-model", request_limit=request_limit)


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


def answers(text: str | None, usage: dict[str, Any] | None = None) -> Reply:
    choice = {"index": 0, "message": {"role": "assistant", "content": text}}
    return sends(200, {"choices": [choice], "usage": usage})


def stays_silent() -> Reply:
    def reply(connection: Connection) -> None:
        connection.server.closing.wait(30)

    return reply


def sends_one_space_at_a_time() -> Reply:
    def reply(connection: Connection) -> None:
        connection.send_response(200)
        connection.end_headers()
        while not connection.server.closing.wait(SHORT_TIME_LIMIT / 3):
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
    threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True).start()
    yield server
    server.closing.set()
    server.shutdown()
    server.server_close()
