import json
import threading
import time
from collections.abc import Callable, Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import pytest

ANSWER = {"guesses": ["MARS"]}
SHORT_TIME_LIMIT = 0.3
GENEROUS_SECONDS = 20

Reply = Callable[["Connection"], None]


@pytest.fixture(autouse=True)
def waits(monkeypatch: pytest.MonkeyPatch) -> list[float]:
    asked: list[float] = []
    monkeypatch.setattr(time, "sleep", asked.append)
    return asked


@pytest.fixture(autouse=True)
def no_proxy(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NO_PROXY", "127.0.0.1")
    monkeypatch.setenv("no_proxy", "127.0.0.1")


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
