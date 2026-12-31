from check_puzzle import LIMIT, TOPICS, WORDS
from crossword.data_classes import PersonaName, Topic
from crossword.settings import (
    MAX_ANSWER_LENGTH,
    MIN_ANSWER_LENGTH,
    PERSONAS,
    TARGET_SCORES,
    WORDS_PER_PUZZLE,
)


def test_miss_limits_match_dubdubs_checker() -> None:
    assert {persona.name: persona.miss_limit for persona in PERSONAS} == LIMIT


def test_each_persona_reads_its_own_topic_in_full() -> None:
    assert {persona.name: persona.topic for persona in PERSONAS} == {
        PersonaName.SPORTS_FAN: Topic.SPORTS,
        PersonaName.ENTERTAINMENT_FAN: Topic.ENTERTAINMENT,
        PersonaName.CURRENT_AFFAIRS_FAN: Topic.CURRENT_AFFAIRS,
    }


def test_the_personas_cannot_be_changed() -> None:
    assert isinstance(PERSONAS, tuple)


def test_topics_match_dubdubs_checker() -> None:
    assert set(Topic) == TOPICS


def test_a_puzzle_has_as_many_words_as_dubdubs_checker_expects() -> None:
    assert WORDS == WORDS_PER_PUZZLE


def test_answers_are_three_to_nine_letters_long() -> None:
    assert (MIN_ANSWER_LENGTH, MAX_ANSWER_LENGTH) == (3, 9)


def test_a_persona_should_solve_five_or_six_words() -> None:
    assert TARGET_SCORES == (5, 6)
