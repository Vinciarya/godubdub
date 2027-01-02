# Crossword engine

**[Play the final puzzles in your browser](https://vinciarya.github.io/godubdub/game/)**

[![The crossword game: a grid of white keys, a clue panel and the News and Hint keys](images/game.png)](https://vinciarya.github.io/godubdub/game/)

This program makes a crossword from one day's news and learns from how it is played. Each
puzzle is a 9x9 grid with exactly 8 connected words. The clues come from that day's articles.
A day runs by UTC time, so a link can show the date of the next or previous day.

It has two AI agents. The creator writes and checks the clues, and the program builds the grid
from them. The player solves the puzzle three times, as three personas:

| Persona | Reads in full | Gives up after |
|---|---|---|
| Sports fan | Sports articles | 3 misses in a row |
| Entertainment fan | Entertainment articles | 4 misses in a row |
| Current affairs fan | Current affairs articles | 6 misses in a row |

Each persona sees only the headlines of the other articles. The goal is a puzzle where each
persona solves 5 or 6 of the 8 words.

## How the creator learns

The creator keeps a scoreboard with three solve rates: how often a fan solves

- a clue from the fan's own topic
- another clue that the headline tester solved
- another clue that the headline tester missed

The headline tester is one request to the creator's AI. It tries every clue from the day's
headlines alone, because that is all a fan sees outside their own topic. Each rate starts at 50%
and moves slowly, as if 8 tries had already been counted, so one easy round can't swing it.

Before a puzzle is played, the creator adds up these rates to predict each score. It builds
many grids and picks the one whose predicted scores are closest to 5 or 6.

After a round it counts which clues each persona solved and updates the scoreboard. It also
remembers the answers it has used, so it doesn't repeat them. There are 5 learning rounds. No
file is edited by hand between them.

The prompts and the models stay the same. Only the scoreboard and the used answers change.

## Install

You need [uv](https://docs.astral.sh/uv/). It also installs Python if you don't have a version
from 3.11 up. In the project folder, run:

```
uv sync
```

## Set your keys

Copy the example file:

```
cp .env.example .env
```

Fill in `.env`:

| Setting | What to put there |
|---|---|
| `NEWS_API_KEY` | A key from [NewsAPI.ai](https://newsapi.ai) |
| `CREATOR_AI_URL`, `CREATOR_AI_KEY`, `CREATOR_AI_MODEL` | The service, key and model for the creator |
| `PLAYER_AI_URL`, `PLAYER_AI_KEY`, `PLAYER_AI_MODEL` | The service, key and model for the player |
| `CREATOR_AI_REASONING_EFFORT`, `PLAYER_AI_REASONING_EFFORT` | Optional. Leave empty if your model has no such setting |

Any provider with an OpenAI-compatible API works. The example file has URLs for OpenRouter and
Groq. Git ignores `.env`.

## Run

Run the commands in this order.

| Command | What it does | What it writes |
|---|---|---|
| `uv run --env-file .env run.py learn` | Plays the 5 learning rounds on the news of 26 to 30 December 2026 | `results/round-1.json` to `round-5.json` and `results/improvement_log.md` |
| `uv run --env-file .env run.py final` | Makes the 3 final puzzles from the news of 20 December, 31 December and 1 January | `results/final-1.json` to `final-3.json`, and adds them to the log |
| `uv run --env-file .env run.py evaluate` | Tests whether the creator improved, on 6 other days | `results/evaluation.md` |

The program also saves articles and progress in `data/`, which Git ignores. If a run stops,
for example at a free limit, run the same command again. It continues where it stopped.
This is true of `learn`, `final` and `evaluate`. One run sends at most 50 requests to the
creator and 1500 to the player.

`final` needs all 5 learning rounds. It skips a day that is not over yet, by UTC time. Run it
again later.

The repository already holds results from earlier runs. A new copy of the project has no
`data/` folder, so `learn` plays the rounds again and replaces those files.

## The evaluation

`evaluate` needs all 5 learning rounds. It asks one question: does a longer memory make better
puzzles?

It freezes the memory after 0, 1, 2, 3, 4 and 5 rounds. For each of 6 days the creator writes one
set of clues, and every memory builds its puzzle from those same clues. So only the memory
differs. All three personas play every puzzle 4 times, because one play can be luck. The creator
never learns from these days: 21 to 25 December and 31 December 2026.

The report shows how far the scores are from the target for each memory and each day. Nothing
from the evaluation reaches the creator. It needs about 30 creator requests and up to about 1,000
player requests. If it stops, run it again and it continues.

![Line chart: both versions get closer to the target with more learning rounds](images/learning.svg)

Learning helped in both versions. After 5 rounds, version 2 was 0.40 words from the target and the
current version is 0.81. The current version started further away, at 1.81 words against 0.93. The
numbers come from `results/version-2/evaluation.md` and `results/evaluation.md`.

`results/version-1/` holds the results of our first scoreboard. It used the topic and whether the
answer was in a headline, and it did not improve. That is why we changed it.

`results/version-2/` holds the results of the second version. Its creator improved, but many
answers were names or abbreviations, and some clues made no sense without the article. We found
this by playing the puzzles. So the creator now prefers everyday words, never uses an
abbreviation, and writes an easy hint with every clue. Only human players see the hints. We tried
the new rules on the news of 21 to 24 December, which are also test days.

## Play the final puzzles

This is an extra. Play the 3 final puzzles [online](https://vinciarya.github.io/godubdub/game/), or
open them from your own copy:

```
uv run run.py play
```

It needs no keys and asks no AI. You can read the news first, like the personas do. Turn the round
knob for the next puzzle. The Hint key gives an easier clue, then the first letter, then a link to
the story. At the end you see your score next to the scores of the personas.

## Check a puzzle

`check_puzzle.py` checks a puzzle file and needs only Python:

```
uv run python check_puzzle.py sample_puzzle.json
```

It prints `PASS` or `FAIL` with the reasons. You can name several files.

## Run the tests

The tests use no keys and send no requests to an AI or news service.

```
uv run pytest
uv run mypy
uv run ruff check
uv run ruff format --check
```
