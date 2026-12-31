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
TARGET_SCORES: Final = (5, 6)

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
    "abused|arrested|assault|assaulted|bomb|dead|died|dies|drowned|drowning|explosion|fatal|funeral|"
    "gunman|hostage|jailed|killed|manslaughter|mourns|murder|murdered|police|raped|stabbed|stabbing|"
    "suicide|victims|avalanche|cyclone|earthquake|hurricane|landslide|tornado|tsunami|typhoon|"
    "wildfire|passed away|passes away|lost his life|lost her life|lost their life|loses life"
)
SAD_HEADLINE_WORDS: Final = (
    "abuse|accused|blast|charged|convicted|crash|crashes|death|deaths|detained|flood|floods|fraud|"
    "guilty|kidnapped|kills|laundering|missile|raid|rape|robbery|shooting|shot|theft|trafficking"
)
HARMLESS_PHRASES: Final = (
    "sudden death|death overs|dead heat|dead ball|shot down|"
    "crash out|crashes out|crashed out|crashing out"
)
