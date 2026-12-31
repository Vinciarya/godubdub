from datetime import date
from pathlib import Path
from typing import Final

from crossword.data_classes import GRID_SIZE, Persona, PersonaName, Topic

PROMPTS_FOLDER: Final = Path(__file__).parents[1] / "prompts"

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

LEARNING_DATES: Final = tuple(date(2026, 12, day) for day in range(26, 31))
FINAL_DATES: Final = (date(2026, 12, 31), date(2027, 1, 1), date(2027, 1, 2))

CREATOR_REQUEST_LIMIT: Final = 50
PLAYER_REQUEST_LIMIT: Final = 200

NEWS_SECTIONS: Final = (
    (Topic.SPORTS, "news/Sports", 6),
    (Topic.ENTERTAINMENT, "news/Arts_and_Entertainment", 6),
    (Topic.CURRENT_AFFAIRS, "news/Politics", 2),
    (Topic.CURRENT_AFFAIRS, "news/Business", 2),
    (Topic.CURRENT_AFFAIRS, "news/Technology", 2),
    (Topic.OTHER, "news/Health", 3),
)
MIN_ARTICLE_WORDS: Final = 100
MAX_ARTICLE_WORDS: Final = 500
MAX_ARTICLES_PER_OUTLET: Final = 2

SAD_CHECK_WORDS: Final = 50
SAD_WORDS: Final = (
    "abuse|accident|accused|airstrike|airstrikes|arrest|arrested|assault|assaulted|attack|"
    "attacks|avalanche|blast|bomb|bombed|break-in|burglary|charged|collision|condolences|"
    "convicted|crash|crashes|crime|crimes|criminal|cyclone|dead|death|deaths|detained|died|"
    "dies|drought|drowned|drowning|earthquake|explosion|fatal|fighting|flood|floods|fraud|"
    "funeral|guilty|gunman|hacked|hacker|hit-and-run|hostage|hurricane|jailed|kidnapped|killed|"
    "killing|kills|landslide|laundering|loses life|lost her life|lost his life|lost their life|"
    "manslaughter|memorial|memoriam|military strike|military strikes|missile|mourns|murder|"
    "murdered|obituary|passed away|passes away|police|raid|rape|raped|refugee|refugees|robbery|"
    "shooting|smuggling|stabbed|stabbing|stolen|suicide|suspect|terrorism|terrorist|theft|"
    "tornado|trafficking|tragedy|tragic|tribute|tributes|tsunami|typhoon|victim|victims|"
    "violence|war|wildfire"
)
