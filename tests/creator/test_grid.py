import random
from collections.abc import Callable, Sequence
from dataclasses import replace

import pytest

from check_puzzle import LIMIT, check
from crossword.creator import grid
from crossword.creator.grid import GridNotFoundError, build_grid, distance_from_target
from crossword.creator.scoreboard import Scoreboard
from crossword.data_classes import (
    Clue,
    PlacedWord,
    Play,
    PredictedScore,
    Puzzle,
    PuzzleResult,
    Topic,
)
from crossword.settings import PERSONAS
from tests.examples import NEWS_DATE, a_clue, a_play

SAMPLE_ANSWERS = "TRAILER WICKET ALBUM BUDGET MEDAL MERGER ACTOR SINGER"
MORE_ANSWERS = "CAT CATTLE ELECTION STADIUM FILM MARKET COACH SENATE CONCERT GOAL TAX ORBIT"
LONG_RING = "NUVWO NXYZP ORSTQ PEIAQ"
SHORT_CHAIN = "BDF FGH HJK KLM"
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
    words = build_grid(some_clues(f"{LONG_RING} {SHORT_CHAIN}"), NO_PLAYS, seed=1)

    assert sorted(word.clue.answer for word in words) == sorted(LONG_RING.split())


def test_a_grid_nearer_the_target_beats_one_with_more_crossings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(grid, "WORDS_PER_PUZZLE", 4)
    monkeypatch.setattr(grid, "TRIES", 100)
    predict_these_scores(monkeypatch, {SHORT_CHAIN: (5, 5, 5)}, otherwise=(4, 4, 4))

    words = build_grid(some_clues(f"{LONG_RING} {SHORT_CHAIN}"), NO_PLAYS, seed=1)

    assert sorted(word.clue.answer for word in words) == SHORT_CHAIN.split()


@pytest.mark.parametrize("seed", range(3))
def test_the_grid_nearest_the_target_for_all_three_personas_wins(
    seed: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(grid, "WORDS_PER_PUZZLE", 2)
    monkeypatch.setattr(grid, "TRIES", 100)
    predict_these_scores(
        monkeypatch,
        {
            "CAT COW": (4, 4, 4),
            "CAT CUP": (5, 5, 0),
            "CAB CAT": (0, 5, 5),
            "CAN CAT": (8, 8, 0),
            "CAM CAT": (5, 0, 5),
        },
        otherwise=(0, 0, 0),
    )

    words = build_grid(some_clues("CAT COW CUP CAB CAN CAM"), NO_PLAYS, seed)

    assert sorted(word.clue.answer for word in words) == ["CAT", "COW"]


def test_grids_with_the_same_words_are_compared_by_their_crossings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(grid, "WORDS_PER_PUZZLE", 6)
    monkeypatch.setattr(grid, "TRIES", 100)
    answers = "TRAILER WICKET ALBUM BUDGET MEDAL MERGER"
    topics = [*Topic, *Topic][:6]
    clues = [
        replace(
            clue, article=replace(clue.article, topic=topic), is_solved_from_headlines=number < 3
        )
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
    ("ring_scores", "chain_scores"),
    [((6, 6, 6), (5, 5, 5)), ((5, 5, 5), (6, 6, 6)), ((5, 6, 5), (5.5, 5.5, 5.5))],
)
def test_inside_the_band_only_the_crossings_decide(
    ring_scores: tuple[float, float, float],
    chain_scores: tuple[float, float, float],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(grid, "WORDS_PER_PUZZLE", 4)
    monkeypatch.setattr(grid, "TRIES", 100)
    predict_these_scores(
        monkeypatch, {LONG_RING: ring_scores, SHORT_CHAIN: chain_scores}, otherwise=(0, 0, 0)
    )

    words = build_grid(some_clues(f"{LONG_RING} {SHORT_CHAIN}"), NO_PLAYS, seed=1)

    assert sorted(word.clue.answer for word in words) == LONG_RING.split()


@pytest.mark.parametrize(
    ("score", "distance"), [(0, 5), (4, 1), (5, 0), (5.5, 0), (6, 0), (7, 1), (8, 2)]
)
def test_the_distance_from_the_target_is_the_gap_to_five_or_six(
    score: float, distance: float
) -> None:
    assert distance_from_target(score) == distance


def test_an_ordinary_word_can_follow_the_fourth_name(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(grid, "WORDS_PER_PUZZLE", 5)
    monkeypatch.setattr(random.Random, "sample", lambda self, clues, count: list(clues))

    words = build_grid(five_clues_with_names(4), NO_PLAYS, seed=1)

    assert [word.clue.is_name for word in words].count(True) == 4
    assert "IMP" in [word.clue.answer for word in words]


@pytest.mark.parametrize(
    ("clues", "words_per_puzzle"),
    [
        pytest.param(lambda: five_clues_with_names(5), 5, id="a fifth name"),
        pytest.param(lambda: two_clues_with_one_answer(), 2, id="one answer in two clues"),
        pytest.param(lambda: some_clues(SAMPLE_ANSWERS)[:7], 8, id="only seven clues"),
        pytest.param(lambda: [], 8, id="no clues"),
    ],
)
def test_no_grid_is_found_when_only_a_broken_rule_would_fill_it(
    clues: Callable[[], list[Clue]], words_per_puzzle: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(grid, "WORDS_PER_PUZZLE", words_per_puzzle)

    with pytest.raises(GridNotFoundError):
        build_grid(clues(), NO_PLAYS, seed=1)


@pytest.mark.parametrize(
    "order", [1, -1], ids=["a placed clue prints it", "the new clue prints a placed one"]
)
def test_no_clue_prints_the_answer_of_another_word(
    order: int, monkeypatch: pytest.MonkeyPatch
) -> None:
    mount, homeview = some_clues("MOUNT HOMEVIEW")
    mount = replace(mount, text="Accessory that attaches HomeView to electrical box")
    monkeypatch.setattr(grid, "WORDS_PER_PUZZLE", 2)
    monkeypatch.setattr(random.Random, "sample", lambda self, clues, count: list(clues))

    with pytest.raises(GridNotFoundError):
        build_grid([mount, homeview][::order], NO_PLAYS, seed=1)


@pytest.mark.parametrize(
    ("text", "answer"),
    [("Shelter animals", "ANIMAL"), ("A pet at home", "PETS"), ("Two boxes", "BOX")],
)
def test_the_plural_or_singular_of_an_answer_gives_it_away(
    text: str, answer: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(grid, "WORDS_PER_PUZZLE", 2)

    with pytest.raises(GridNotFoundError):
        build_grid(a_clue_and_an_answer(text, answer), NO_PLAYS, seed=1)


@pytest.mark.parametrize(
    ("text", "answer"), [("Total amount raised", "MOUNT"), ("Back-to-back games", "BACKROOMS")]
)
def test_a_longer_word_that_only_holds_the_answer_is_allowed(
    text: str, answer: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(grid, "WORDS_PER_PUZZLE", 2)

    words = build_grid(a_clue_and_an_answer(text, answer), NO_PLAYS, seed=1)

    assert len(words) == 2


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


def some_clues(answers: str, is_solved_from_headlines: bool = False) -> list[Clue]:
    return [
        replace(a_clue(Topic.SPORTS, is_solved_from_headlines, answer), text="-")
        for answer in answers.split()
    ]


def five_clues_with_names(names: int) -> list[Clue]:
    clues = some_clues("CAT COW TEN WIN IMP")
    return [replace(clue, is_name=True) for clue in clues[:names]] + clues[names:]


def two_clues_with_one_answer() -> list[Clue]:
    [park] = some_clues("PARK")
    return [park, replace(park, text="Green space")]


def a_clue_and_an_answer(text: str, answer: str) -> list[Clue]:
    carrier, other = some_clues(f"OPTIMAL {answer}")
    return [replace(carrier, text=text), other]


def predict_these_scores(
    monkeypatch: pytest.MonkeyPatch,
    scores_by_answers: dict[str, tuple[float, float, float]],
    otherwise: tuple[float, float, float],
) -> None:
    def predict(scoreboard: Scoreboard, clues: Sequence[Clue]) -> tuple[PredictedScore, ...]:
        answers = " ".join(sorted(clue.answer for clue in clues))
        scores = scores_by_answers.get(answers, otherwise)
        return tuple(
            PredictedScore(persona_name=persona.name, score=score)
            for persona, score in zip(PERSONAS, scores, strict=True)
        )

    monkeypatch.setattr(Scoreboard, "predict_scores", predict)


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
