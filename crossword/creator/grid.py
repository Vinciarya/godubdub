import random
import re
from collections.abc import Sequence
from dataclasses import replace
from functools import cache
from itertools import pairwise, product
from typing import Final

from crossword.creator.scoreboard import Scoreboard
from crossword.data_classes import GRID_SIZE, Clue, Direction, PlacedWord
from crossword.settings import MAX_NAMES_PER_PUZZLE, TARGET_SCORES, WORDS_PER_PUZZLE

TRIES: Final = 400

_Cell = tuple[int, int]
_Letters = dict[_Cell, str]


class GridNotFoundError(Exception):
    pass


def build_grid(clues: Sequence[Clue], scoreboard: Scoreboard, seed: int) -> tuple[PlacedWord, ...]:
    randomness = random.Random(seed)
    tried_grids = (
        _fill_grid(randomness.sample(clues, len(clues)), randomness) for _ in range(TRIES)
    )
    complete = [words for words in tried_grids if len(words) == WORDS_PER_PUZZLE]
    if not complete:
        raise GridNotFoundError(
            f"No grid of {WORDS_PER_PUZZLE} words from {len(clues)} clues in {TRIES} tries"
        )
    return _number_words(min(complete, key=lambda words: _rank_grid(words, scoreboard)))


def distance_from_target(score: float) -> float:
    lowest, highest = TARGET_SCORES
    return max(lowest - score, score - highest, 0)


def _rank_grid(words: Sequence[PlacedWord], scoreboard: Scoreboard) -> tuple[float, int]:
    predictions = scoreboard.predict_scores([word.clue for word in words])
    distance = sum(distance_from_target(prediction.score) for prediction in predictions)
    return round(distance, 9), -_count_crossings(words)


def _count_crossings(words: Sequence[PlacedWord]) -> int:
    filled = {cell for word in words for cell in word.cells}
    return sum(len(word.cells) for word in words) - len(filled)


def _fill_grid(clues: Sequence[Clue], randomness: random.Random) -> list[PlacedWord]:
    words: list[PlacedWord] = []
    letters: _Letters = {}
    while len(words) < WORDS_PER_PUZZLE:
        word = _choose_next_word(clues, words, letters, randomness)
        if word is None:
            break
        words.append(word)
        letters.update(word.letters)
    return words


def _choose_next_word(
    clues: Sequence[Clue],
    words: Sequence[PlacedWord],
    letters: _Letters,
    randomness: random.Random,
) -> PlacedWord | None:
    for clue in clues:
        places = _find_places(clue, letters) if _is_allowed(clue, words) else []
        if places:
            most = max(_count_filled(place, letters) for place in places)
            return randomness.choice(
                [place for place in places if _count_filled(place, letters) == most]
            )
    return None


def _is_allowed(clue: Clue, words: Sequence[PlacedWord]) -> bool:
    is_repeat = any(word.clue.answer == clue.answer for word in words)
    names = sum(word.clue.is_name for word in words)
    is_one_name_too_many = clue.is_name and names == MAX_NAMES_PER_PUZZLE
    gives_away = any(
        _prints_answer(f"{giver.text} {giver.hint}", taker.answer)
        for word in words
        for giver, taker in ((clue, word.clue), (word.clue, clue))
    )
    return not (is_repeat or is_one_name_too_many or gives_away)


@cache
def _prints_answer(text: str, answer: str) -> bool:
    answer = answer.lower()
    forms = (answer, f"{answer}s", f"{answer}es")
    return any(
        printed in forms or answer in (f"{printed}s", f"{printed}es")
        for printed in re.findall("[a-z]+", text.lower())
    )


def _find_places(clue: Clue, letters: _Letters) -> list[PlacedWord]:
    starts = _crossing_starts(clue, letters) if letters else _every_start()
    places = [
        PlacedWord(clue=clue, number=0, direction=direction, row=row, column=column)
        for row, column, direction in starts
    ]
    return [place for place in places if _fits(place, letters)]


def _every_start() -> list[tuple[int, int, Direction]]:
    positions = range(1, GRID_SIZE + 1)
    return list(product(positions, positions, Direction))


def _crossing_starts(clue: Clue, letters: _Letters) -> list[tuple[int, int, Direction]]:
    starts: dict[tuple[int, int, Direction], None] = {}
    for (row, column), letter in letters.items():
        for offset, own_letter in enumerate(clue.answer):
            if own_letter == letter:
                for direction in Direction:
                    down, right = _step(direction)
                    starts[row - offset * down, column - offset * right, direction] = None
    return list(starts)


def _fits(word: PlacedWord, letters: _Letters) -> bool:
    if not _is_inside_the_grid(word):
        return False
    own_letters = word.letters
    cells = list(own_letters)
    return (
        _has_free_ends(cells, word.direction, letters)
        and not _runs_along_a_word(cells, letters)
        and all(
            _can_hold(cell, letter, word.direction, letters) for cell, letter in own_letters.items()
        )
    )


def _is_inside_the_grid(word: PlacedWord) -> bool:
    down, right = _step(word.direction)
    steps = len(word.clue.answer) - 1
    last_row, last_column = word.row + down * steps, word.column + right * steps
    return min(word.row, word.column) >= 1 and max(last_row, last_column) <= GRID_SIZE


def _has_free_ends(cells: Sequence[_Cell], direction: Direction, letters: _Letters) -> bool:
    down, right = _step(direction)
    (first_row, first_column), (last_row, last_column) = cells[0], cells[-1]
    before = (first_row - down, first_column - right)
    after = (last_row + down, last_column + right)
    return before not in letters and after not in letters


def _runs_along_a_word(cells: Sequence[_Cell], letters: _Letters) -> bool:
    return any(one in letters and next_one in letters for one, next_one in pairwise(cells))


def _can_hold(cell: _Cell, letter: str, direction: Direction, letters: _Letters) -> bool:
    if cell in letters:
        return letters[cell] == letter
    row, column = cell
    down, right = _step(direction)
    sides = ((row - right, column - down), (row + right, column + down))
    return not any(side in letters for side in sides)


def _step(direction: Direction) -> tuple[int, int]:
    match direction:
        case Direction.ACROSS:
            return 0, 1
        case Direction.DOWN:
            return 1, 0


def _count_filled(word: PlacedWord, letters: _Letters) -> int:
    return sum(cell in letters for cell in word.cells)


def _number_words(words: Sequence[PlacedWord]) -> tuple[PlacedWord, ...]:
    starts = sorted({(word.row, word.column) for word in words})
    numbered = [replace(word, number=starts.index((word.row, word.column)) + 1) for word in words]
    return tuple(sorted(numbered, key=lambda word: (word.number, word.direction)))
