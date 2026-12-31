import pytest

from crossword.data_classes import Persona, Topic
from crossword.player.reading import select_reading
from crossword.settings import CURRENT_AFFAIRS_FAN, ENTERTAINMENT_FAN, SPORTS_FAN
from tests.examples import body_of, headline_of, news_on_every_topic


@pytest.mark.parametrize(
    ("persona", "read_in_full"),
    [
        (SPORTS_FAN, Topic.SPORTS),
        (ENTERTAINMENT_FAN, Topic.ENTERTAINMENT),
        (CURRENT_AFFAIRS_FAN, Topic.CURRENT_AFFAIRS),
    ],
)
def test_a_persona_reads_only_its_own_topic_in_full(persona: Persona, read_in_full: Topic) -> None:
    reading = select_reading(persona, news_on_every_topic())

    assert [topic for topic in Topic if body_of(topic) in reading] == [read_in_full]


def test_a_persona_reads_every_headline() -> None:
    reading = select_reading(SPORTS_FAN, news_on_every_topic())

    assert [topic for topic in Topic if headline_of(topic) not in reading] == []
