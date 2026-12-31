from dataclasses import dataclass, replace
from pathlib import Path
from string import Template
from typing import Any

from crossword.ai_client import AIClient, AIRequestError
from crossword.data_classes import Attempt, DailyNews, Persona, PlacedWord, Play, Puzzle
from crossword.player.reading import select_reading

REPLY_TRIES = 3
_PROMPT_FILE = Path(__file__).parents[2] / "prompts" / "answer_clues.txt"


@dataclass(frozen=True, slots=True, kw_only=True)
class OpenClue:
    word_id: str
    text: str
    letters: str


@dataclass(frozen=True, slots=True, kw_only=True)
class Guess:
    word_id: str
    text: str


def play_puzzle(puzzle: Puzzle, persona: Persona, news: DailyNews, ai: AIClient) -> Play:
    reading = select_reading(persona, news)
    play = Play(persona=persona, attempts=())
    while not play.gave_up and len(play.attempts) < len(puzzle.words):
        guesses = ask_for_guesses(_find_open_clues(puzzle, play), reading, ai)
        play = _check_guesses(puzzle, play, guesses)
    return play


def ask_for_guesses(open_clues: list[OpenClue], reading: str, ai: AIClient) -> list[Guess]:
    prompt = _write_prompt(open_clues, reading)
    open_ids = [clue.word_id for clue in open_clues]
    for _ in range(REPLY_TRIES):
        guesses = _read_guesses(ai.ask(prompt, "guesses"), open_ids)
        if guesses:
            return guesses
    raise AIRequestError(f"No usable guesses in {REPLY_TRIES} replies for {', '.join(open_ids)}")


def _find_open_clues(puzzle: Puzzle, play: Play) -> list[OpenClue]:
    tried = {attempt.word for attempt in play.attempts}
    return [
        OpenClue(word_id=word.id, text=word.clue.text, letters=_show_letters(word, play))
        for word in sorted(puzzle.words, key=lambda word: (word.number, word.direction))
        if word not in tried
    ]


def _check_guesses(puzzle: Puzzle, play: Play, guesses: list[Guess]) -> Play:
    words = {word.id: word for word in puzzle.words}
    for position, guess in enumerate(guesses):
        word = words[guess.word_id]
        if position > 0 and not _fits(guess.text, _show_letters(word, play)):
            break
        attempt = Attempt(word=word, guess=guess.text)
        play = replace(play, attempts=(*play.attempts, attempt))
        if not attempt.is_correct:
            break
    return play


def _show_letters(word: PlacedWord, play: Play) -> str:
    earned = {
        cell: letter
        for attempt in play.attempts
        if attempt.is_correct
        for cell, letter in zip(attempt.word.cells, attempt.guess, strict=True)
    }
    return "".join(earned.get(cell, "_") for cell in word.cells)


def _fits(guess: str, letters: str) -> bool:
    return len(guess) == len(letters) and all(
        shown in ("_", letter) for letter, shown in zip(guess, letters, strict=True)
    )


def _write_prompt(open_clues: list[OpenClue], reading: str) -> str:
    clues = "\n".join(
        f"{clue.word_id}, {len(clue.letters)} letters, {clue.letters}: {clue.text}"
        for clue in open_clues
    )
    template = Template(_PROMPT_FILE.read_text(encoding="utf-8"))
    return template.substitute(reading=reading, clues=clues)


def _read_guesses(reply: dict[str, Any], open_ids: list[str]) -> list[Guess]:
    match reply:
        case {"guesses": [*entries]} if len(reply) == 1:
            pass
        case _:
            return []
    unused_ids = set(open_ids)
    guesses = []
    for entry in entries:
        match entry:
            case {"word": str(word_id), "guess": str(text)} if len(entry) == 2:
                if word_id not in unused_ids:
                    return []
                unused_ids.remove(word_id)
                guesses.append(Guess(word_id=word_id, text=text.strip().upper()))
            case _:
                return []
    return guesses
