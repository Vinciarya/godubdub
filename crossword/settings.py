from typing import Final

from crossword.data_classes import GRID_SIZE, Persona, PersonaName, Topic

SPORTS_FAN: Final = Persona(name=PersonaName.SPORTS_FAN, topic=Topic.SPORTS, miss_limit=3)
ENTERTAINMENT_FAN: Final = Persona(
    name=PersonaName.ENTERTAINMENT_FAN, topic=Topic.ENTERTAINMENT, miss_limit=4
)
CURRENT_AFFAIRS_FAN: Final = Persona(
    name=PersonaName.CURRENT_AFFAIRS_FAN, topic=Topic.CURRENT_AFFAIRS, miss_limit=6
)
PERSONAS: Final = (SPORTS_FAN, ENTERTAINMENT_FAN, CURRENT_AFFAIRS_FAN)

WORDS_PER_PUZZLE: Final = 8
MIN_ANSWER_LENGTH: Final = 3
MAX_ANSWER_LENGTH: Final = GRID_SIZE
MAX_NAMES_PER_PUZZLE: Final = 4
TARGET_SCORES: Final = (5, 6)
