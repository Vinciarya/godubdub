from collections.abc import Callable, Sequence
from dataclasses import replace

import pytest

from check_puzzle import LIMIT, check
from crossword.creator import grid
from crossword.creator.grid import GridNotFoundError, build_grid, distance_from_target
from crossword.creator.scoreboard import Scoreboard
from crossword.data_classes import Clue, PlacedWord, Play, Puzzle, PuzzleResult, Topic
from crossword.settings import PERSONAS
from tests.examples import NEWS_DATE, a_clue, a_play

SAMPLE_ANSWERS = "TRAILER WICKET ALBUM BUDGET MEDAL MERGER ACTOR SINGER"
MORE_ANSWERS = "CAT CATTLE ELECTION STADIUM FILM MARKET COACH SENATE CONCERT GOAL TAX ORBIT"
NO_PLAYS = Scoreboard.from_rounds([])


@pytest.fixture(autouse=True)
def fewer_tries(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(grid, "TRIES", 30)


@pytest.mark.parametrize("seed", range(5))
def test_dubdubs_checker_accepts_the_grid(seed: int) -> None:
    words = build_grid(some_clues(f"{SAMPLE_ANSWERS} {MORE_ANSWERS}"), NO_PLAYS, seed)

    assert checker_errors(words) == []
    ids = [word.id for word in words]
    assert ids == sorted(ids, key=lambda word_id: (int(word_id[:-1]), word_id[-1]))


@pytest.mark.parametrize("answers", ["CAT CATTLE", "CATTLE CAT"])
def test_a_word_never_lies_on_top_of_another(answers: str, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(grid, "WORDS_PER_PUZZLE", 2)

    first, second = build_grid(some_clues(answers), NO_PLAYS, seed=1)

    assert first.direction != second.direction
    assert len(set(first.cells) & set(second.cells)) == 1


def test_words_that_start_in_one_square_share_a_number(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(grid, "WORDS_PER_PUZZLE", 2)

    words = build_grid(some_clues("CAT COW"), NO_PLAYS, seed=1)

    assert [word.id for word in words] == ["1A", "1D"]


@pytest.mark.parametrize("seed", range(5))
def test_no_word_runs_off_the_grid(seed: int, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(grid, "WORDS_PER_PUZZLE", 2)

    words = build_grid(some_clues("NEWSPAPER PRESIDENT"), NO_PLAYS, seed)

    assert all(1 <= row <= 9 and 1 <= column <= 9 for word in words for row, column in word.cells)


def test_with_no_plays_the_grid_with_the_most_crossings_wins(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(grid, "WORDS_PER_PUZZLE", 4)
    monkeypatch.setattr(grid, "TRIES", 100)

    ring, chain = "CAT COW TEN WIN", "BDF FGH HJK KLM"

    words = build_grid(some_clues(f"{ring} {chain}"), NO_PLAYS, seed=1)

    assert filled_squares(words) == 8


def test_the_grid_whose_predicted_scores_are_nearest_the_target_wins(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(grid, "TRIES", 200)
    solvable = some_clues(SAMPLE_ANSWERS, is_headline_word=True)
    hopeless = some_clues("STADIUM FILM MARKET COACH SENATE CONCERT ELECTION ORBIT")
    results = "solve " * 10, "miss " * 10
    plays = [
        a_play(persona, clue, result)
        for persona in PERSONAS
        for clue, result in zip((solvable[0], hopeless[0]), results, strict=True)
    ]

    words = build_grid([*solvable, *hopeless], a_scoreboard(plays), seed=1)

    assert sum(word.clue.is_headline_word for word in words) == 6


def test_grids_with_the_same_words_are_compared_by_their_crossings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(grid, "WORDS_PER_PUZZLE", 6)
    monkeypatch.setattr(grid, "TRIES", 100)
    answers = "TRAILER WICKET ALBUM BUDGET MEDAL MERGER"
    topics = [*Topic, *Topic][:6]
    clues = [
        replace(clue, article=replace(clue.article, topic=topic), is_headline_word=number < 3)
        for number, (clue, topic) in enumerate(zip(some_clues(answers), topics, strict=True))
    ]
    results = ["wrong wrong wrong solve", "solve wrong", "solve solve wrong"]
    results += ["solve wrong", "solve solve wrong", "solve solve wrong"]
    plays = [
        a_play(persona, clue, result)
        for persona in PERSONAS
        for clue, result in zip(clues, results, strict=True)
    ]

    words = build_grid(clues, a_scoreboard(plays), seed=3)

    letters_less_six_crossings = 35 - 6
    assert filled_squares(words) == letters_less_six_crossings
    assert filled_squares(build_grid(clues, NO_PLAYS, seed=3)) == letters_less_six_crossings


@pytest.mark.parametrize(
    ("score", "distance"), [(0, 5), (4, 1), (5, 0), (5.5, 0), (6, 0), (7, 1), (8, 2)]
)
def test_the_distance_from_the_target_is_the_gap_to_five_or_six(
    score: float, distance: float
) -> None:
    assert distance_from_target(score) == distance


def test_four_names_are_allowed(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(grid, "WORDS_PER_PUZZLE", 5)

    words = build_grid(five_clues_with_names(4), NO_PLAYS, seed=1)

    assert sum(word.clue.is_name for word in words) == 4


def test_a_fifth_name_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(grid, "WORDS_PER_PUZZLE", 5)

    with pytest.raises(GridNotFoundError):
        build_grid(five_clues_with_names(5), NO_PLAYS, seed=1)


@pytest.mark.parametrize(
    "clues",
    [
        pytest.param(lambda: some_clues(SAMPLE_ANSWERS)[:7], id="only seven clues"),
        pytest.param(lambda: some_clues(SAMPLE_ANSWERS)[:7] * 2, id="an answer twice"),
        pytest.param(lambda: [], id="no clues"),
    ],
)
def test_no_grid_is_found_when_only_a_broken_rule_would_fill_it(
    clues: Callable[[], list[Clue]],
) -> None:
    with pytest.raises(GridNotFoundError):
        build_grid(clues(), NO_PLAYS, seed=1)


def test_the_same_seed_gives_the_same_grid_and_another_seed_another() -> None:
    clues = some_clues(f"{SAMPLE_ANSWERS} {MORE_ANSWERS}")

    first = build_grid(clues, NO_PLAYS, seed=1)

    assert build_grid(clues, NO_PLAYS, seed=1) == first
    assert build_grid(clues, NO_PLAYS, seed=2) != first


def a_scoreboard(plays: Sequence[Play]) -> Scoreboard:
    puzzle = Puzzle(news_date=NEWS_DATE, words=())
    result = PuzzleResult(puzzle=puzzle, predicted_scores=(), plays=tuple(plays))
    return Scoreboard.from_rounds([result])


def filled_squares(words: Sequence[PlacedWord]) -> int:
    rows = Puzzle(news_date=NEWS_DATE, words=tuple(words)).rows
    return sum(square != "#" for row in rows for square in row)


def some_clues(answers: str, is_headline_word: bool = False) -> list[Clue]:
    return [
        replace(a_clue(Topic.SPORTS, is_headline_word, answer), text="-")
        for answer in answers.split()
    ]


def five_clues_with_names(names: int) -> list[Clue]:
    clues = some_clues("TRAILER WICKET ALBUM BUDGET MEDAL")
    return [replace(clue, is_name=True) for clue in clues[:names]] + clues[names:]


def checker_errors(words: Sequence[PlacedWord]) -> list[str]:
    puzzle = Puzzle(news_date=NEWS_DATE, words=tuple(words))
    errors: list[str] = check(
        {
            "puzzle_id": "final-1",
            "news_date": NEWS_DATE.isoformat(),
            "grid": list(puzzle.rows),
            "words": [
                {
                    "id": word.id,
                    "direction": word.direction,
                    "row": word.row,
                    "col": word.column,
                    "answer": word.clue.answer,
                    "clue": word.clue.text,
                    "topic": word.clue.topic,
                    "source": {
                        "url": word.clue.article.url,
                        "published_date": word.clue.article.published_date.isoformat(),
                    },
                }
                for word in puzzle.words
            ],
            "plays": [
                {"persona": name, "attempts": [], "gave_up": False, "words_solved": 0}
                for name in LIMIT
            ],
        }
    )
    return errors
