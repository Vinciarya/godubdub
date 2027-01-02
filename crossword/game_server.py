import webbrowser
from contextlib import suppress
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any

GAME_FOLDER = "game"
SHARED_FOLDERS = (GAME_FOLDER, "results")


def play_game(project: Path) -> None:
    with make_server(project) as server, suppress(KeyboardInterrupt):
        url = f"http://127.0.0.1:{server.server_port}/{GAME_FOLDER}/"
        print(f"The game is open at {url} Press Ctrl+C to stop it")
        webbrowser.open(url)
        server.serve_forever()


def make_server(project: Path) -> ThreadingHTTPServer:
    any_free_port = 0
    handler = partial(_SharedFiles, directory=str(project))
    return ThreadingHTTPServer(("127.0.0.1", any_free_port), handler)


class _SharedFiles(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".js": "text/javascript"}

    def send_head(self) -> Any:
        file = Path(self.translate_path(self.path))
        if not any(file.is_relative_to(Path(self.directory, name)) for name in SHARED_FOLDERS):
            self.send_error(404)
            return None
        return super().send_head()

    def end_headers(self) -> None:
        self.send_header("Cache-Control", "no-cache")
        super().end_headers()
