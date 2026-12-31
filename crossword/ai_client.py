import json
import re
import time
from dataclasses import dataclass, field
from typing import Any

import httpx2
import openai

TIME_LIMIT_SECONDS = 120.0
MAX_TRIES = 3
LONGEST_WAIT_SECONDS = 60
FIRST_WAIT_SECONDS = 2
QUOTE_LENGTH = 20
_BUSY_STATUSES = (408, 409, 429)


class AIRequestError(Exception):
    pass


@dataclass(frozen=True, slots=True)
class AIService:
    url: str
    api_key: str = field(repr=False)
    model: str
    reasoning_effort: str | None = None


@dataclass(frozen=True, slots=True)
class _Failure:
    reason: str
    can_retry: bool = True
    asked_wait_seconds: float | None = None


class AIClient:
    def __init__(self, service: AIService, request_limit: int) -> None:
        if not service.api_key:
            raise AIRequestError(f"No key was given for {service.model}")
        self.requests_made = 0
        self.tokens_used = 0
        self.cached_tokens_used = 0
        self._service = service
        self._request_limit = request_limit
        self._limit_used_up = f"the request limit of {request_limit} is used up"
        try:
            self._provider = openai.OpenAI(
                base_url=service.url,
                api_key=service.api_key,
                max_retries=0,
                timeout=TIME_LIMIT_SECONDS,
                http_client=openai.DefaultHttpx2Client(follow_redirects=False),
            )
        except httpx2.InvalidURL as error:
            raise AIRequestError(
                f"The address for {service.model} is not a valid URL: {error}"
            ) from error

    def ask(self, prompt: str, field: str) -> dict[str, Any]:
        if self._is_request_limit_reached():
            raise self._error(self._limit_used_up, tries_made=0)
        tries_made = 0
        while True:
            self.requests_made += 1
            tries_made += 1
            outcome = self._try_once(prompt, field)
            if not isinstance(outcome, _Failure):
                return outcome
            self._stop_if_another_try_is_pointless(outcome, tries_made)
            time.sleep(_wait_after(outcome, tries_made))

    def _stop_if_another_try_is_pointless(self, failure: _Failure, tries_made: int) -> None:
        wait = _wait_after(failure, tries_made)
        if not failure.can_retry:
            raise self._error(failure.reason, tries_made)
        if wait > LONGEST_WAIT_SECONDS:
            raise self._error(
                f"{failure.reason}. The provider asks for a wait of {wait:g} seconds, "
                f"over our {LONGEST_WAIT_SECONDS}. Save progress and run again later",
                tries_made,
            )
        if tries_made == MAX_TRIES:
            raise self._error(failure.reason, tries_made)
        if self._is_request_limit_reached():
            raise self._error(f"{failure.reason}, and {self._limit_used_up}", tries_made)

    def _is_request_limit_reached(self) -> bool:
        return self.requests_made >= self._request_limit

    def _try_once(self, prompt: str, field: str) -> dict[str, Any] | _Failure:
        try:
            body = self._send(prompt)
        except openai.APIStatusError as error:
            return _refusal(error, prompt)
        except (openai.APITimeoutError, httpx2.TimeoutException):
            return _Failure(f"no reply within {TIME_LIMIT_SECONDS:g} seconds")
        except (openai.APIConnectionError, httpx2.RequestError):
            return _Failure("the connection failed")
        except UnicodeEncodeError:
            return _Failure("the key or the prompt cannot be sent", can_retry=False)
        completion = _json_object(body) or {}
        self._count_tokens(completion)
        return _reply_in(completion, field, prompt)

    def _send(self, prompt: str) -> bytes:
        deadline = time.monotonic() + TIME_LIMIT_SECONDS
        effort = self._service.reasoning_effort
        body = bytearray()
        with self._provider.chat.completions.with_streaming_response.create(
            model=self._service.model,
            messages=[{"role": "user", "content": prompt}],
            extra_body={"reasoning_effort": effort} if effort else None,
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
        message = f"No reply from {self._service.model}, tries made: {tries_made}. Reason: {reason}"
        return AIRequestError(message.replace(self._service.api_key, "[key]"))


def _refusal(error: openai.APIStatusError, prompt: str) -> _Failure:
    status = error.status_code
    return _Failure(
        f"HTTP {status}{_detail_from(error.body, prompt)}",
        can_retry=status in _BUSY_STATUSES or status >= 500,
        asked_wait_seconds=_seconds_in(error.response.headers.get("retry-after")),
    )


def _seconds_in(retry_after: str | None) -> float | None:
    try:
        seconds = float(retry_after or "")
    except ValueError:
        return None
    return seconds if seconds >= 0 else None


def _wait_after(failure: _Failure, tries_made: int) -> float:
    if failure.asked_wait_seconds is not None:
        return failure.asked_wait_seconds
    return float(FIRST_WAIT_SECONDS * 2 ** (tries_made - 1))


def _reply_in(completion: dict[str, Any], field: str, prompt: str) -> dict[str, Any] | _Failure:
    try:
        choice = completion["choices"][0]
        text = choice["message"]["content"]
    except (KeyError, IndexError, TypeError):
        detail = _detail_from(completion.get("error"), prompt)
        return _Failure(f"the response had no reply{detail}")
    error = completion.get("error") or choice.get("error")
    if error or choice.get("finish_reason") != "stop":
        return _Failure(
            f"the reply was not finished, finish_reason {choice.get('finish_reason')}"
            f"{_detail_from(error, prompt)}"
        )
    if not isinstance(text, str):
        return _Failure("the reply had no text")
    reply = _object_that_ends(text)
    if reply is None or field not in reply:
        return _Failure(f"the reply did not end in a JSON object with {field}")
    return reply


def _object_that_ends(text: str) -> dict[str, Any] | None:
    text = text.rstrip().removesuffix("```")
    for brace in re.finditer("{", text):
        found = _json_object(text[brace.start() :])
        if found is not None:
            return found
    return None


def _json_object(text: str | bytes) -> dict[str, Any] | None:
    try:
        value = json.loads(text)
    except (ValueError, RecursionError):
        return None
    return value if isinstance(value, dict) else None


def _detail_from(error: object, prompt: str) -> str:
    message = error.get("message") if isinstance(error, dict) else None
    if not isinstance(message, str) or _quotes(message, prompt):
        return ""
    return f": {message}"


def _quotes(message: str, prompt: str) -> bool:
    words, asked = _on_one_line(message), _on_one_line(prompt)
    starts = range(len(words) - QUOTE_LENGTH + 1)
    return any(words[start : start + QUOTE_LENGTH] in asked for start in starts)


def _on_one_line(text: str) -> str:
    return " ".join(text.replace("\\n", " ").split())


def _count_at(value: object, *keys: str) -> int:
    for key in keys:
        value = value.get(key) if isinstance(value, dict) else None
    return value if isinstance(value, int) else 0
