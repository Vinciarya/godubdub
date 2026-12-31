import json
import re
import time
from typing import Any

import httpx2
import openai

TIME_LIMIT_SECONDS = 120.0
_OUTERMOST_JSON = re.compile(r"[\[{].*[\]}]", re.DOTALL)


class AIRequestError(Exception):
    pass


class AIClient:
    def __init__(self, url: str, api_key: str, model: str, request_limit: int) -> None:
        if not api_key:
            raise AIRequestError(f"No key was given for {model}")
        self.requests_made = 0
        self.tokens_used = 0
        self.cached_tokens_used = 0
        self._api_key = api_key
        self._model = model
        self._request_limit = request_limit
        self._provider = openai.OpenAI(
            base_url=url, api_key=api_key, max_retries=0, timeout=TIME_LIMIT_SECONDS
        )

    def ask(self, prompt: str) -> dict[str, Any]:
        self.requests_made += 1
        outcome = self._try_once(prompt)
        if isinstance(outcome, str):
            raise self._error(outcome, tries_made=1)
        return outcome

    def _try_once(self, prompt: str) -> dict[str, Any] | str:
        try:
            body = self._send(prompt)
        except openai.APIStatusError as error:
            return f"HTTP {error.status_code} {_provider_message(error.body)}"
        except (openai.APITimeoutError, httpx2.TimeoutException):
            return f"no reply within {TIME_LIMIT_SECONDS:g} seconds"
        except (openai.APIConnectionError, httpx2.RequestError):
            return "the connection failed"
        completion = _json_object(body) or {}
        self._count_tokens(completion)
        return _reply_in(completion)

    def _send(self, prompt: str) -> bytes:
        deadline = time.monotonic() + TIME_LIMIT_SECONDS
        body = bytearray()
        with self._provider.chat.completions.with_streaming_response.create(
            model=self._model, messages=[{"role": "user", "content": prompt}]
        ) as response:
            for chunk in response.iter_bytes():
                body += chunk
                if time.monotonic() > deadline:
                    raise httpx2.ReadTimeout("The reply was still arriving at the time limit")
        return bytes(body)

    def _count_tokens(self, completion: dict[str, Any]) -> None:
        self.tokens_used += _count_at(completion, "usage", "total_tokens")
        self.cached_tokens_used += _count_at(
            completion, "usage", "prompt_tokens_details", "cached_tokens"
        )

    def _error(self, reason: str, tries_made: int) -> AIRequestError:
        message = f"No reply from {self._model}, tries made: {tries_made}. Reason: {reason}"
        return AIRequestError(message.replace(self._api_key, "[key]"))


def _reply_in(completion: dict[str, Any]) -> dict[str, Any] | str:
    try:
        text = completion["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        return f"the response had no reply {_provider_message(completion.get('error'))}"
    if not isinstance(text, str):
        return "the reply had no text"
    found = _OUTERMOST_JSON.search(text)
    reply = _json_object(found.group()) if found else None
    return reply or "the reply was not a JSON object with content"


def _json_object(text: str | bytes) -> dict[str, Any] | None:
    try:
        value = json.loads(text)
    except (ValueError, RecursionError):
        return None
    return value if isinstance(value, dict) else None


def _provider_message(error: object) -> str:
    message = error.get("message") if isinstance(error, dict) else None
    return message if isinstance(message, str) else ""


def _count_at(value: object, *keys: str) -> int:
    for key in keys:
        value = value.get(key) if isinstance(value, dict) else None
    return value if isinstance(value, int) else 0
