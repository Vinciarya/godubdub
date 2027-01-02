import threading
import webbrowser
from collections.abc import Iterator
from http.client import HTTPConnection, HTTPResponse
from http.server import ThreadingHTTPServer
from pathlib import Path

import pytest

from crossword.game_server import make_server
from run import main


@pytest.fixture
def port(tmp_path: Path) -> Iterator[int]:
    for name in ("game/index.html", "game/game.js", "results/final-1.json", ".env", "run.py"):
        file = tmp_path / name
        file.parent.mkdir(exist_ok=True)
        file.write_text(name, encoding="utf-8")
    with make_server(tmp_path) as server:
        threading.Thread(target=server.serve_forever, daemon=True).start()
        yield server.server_port
        server.shutdown()


@pytest.mark.parametrize("path", ["/game/", "/game/game.js", "/results/final-1.json"])
def test_the_game_and_the_results_are_served(path: str, port: int) -> None:
    assert ask(port, path).status == 200


@pytest.mark.parametrize(
    "path", ["/", "/.env", "/run.py", "/game/../.env", "/game/%2e%2e/.env", "/game/..%5c.env"]
)
def test_no_other_file_is_served(path: str, port: int) -> None:
    assert ask(port, path).status != 200


def test_scripts_are_sent_as_javascript(port: int) -> None:
    assert ask(port, "/game/game.js").headers["Content-Type"] == "text/javascript"


def test_play_opens_the_game_without_any_keys_until_it_is_stopped(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    opened: list[str] = []

    def stop(_: ThreadingHTTPServer) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr(webbrowser, "open", opened.append)
    monkeypatch.setattr(ThreadingHTTPServer, "serve_forever", stop)

    assert main(["play"], {}, tmp_path) == 0
    assert [url.endswith("/game/") for url in opened] == [True]


def ask(port: int, path: str) -> HTTPResponse:
    connection = HTTPConnection("127.0.0.1", port, timeout=20)
    connection.request("GET", path)
    return connection.getresponse()
