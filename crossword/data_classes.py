from dataclasses import dataclass
from enum import StrEnum
from typing import Final

GRID_SIZE: Final = 9


class Topic(StrEnum):
    SPORTS = "sports"
    ENTERTAINMENT = "entertainment"
    CURRENT_AFFAIRS = "current_affairs"
    OTHER = "other"


class PersonaName(StrEnum):
    SPORTS_FAN = "sports_fan"
    ENTERTAINMENT_FAN = "entertainment_fan"
    CURRENT_AFFAIRS_FAN = "current_affairs_fan"


@dataclass(frozen=True, slots=True, kw_only=True)
class Persona:
    name: PersonaName
    topic: Topic
    miss_limit: int
