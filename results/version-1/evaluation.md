# Evaluation

Distance is how many words a persona's score is from 5 or 6, averaged over the plays and the personas. Lower is better and 0 is perfect.

All four tests ran.
Days not compared: 2027-01-01 (no final puzzle yet), 2027-01-02 (no final puzzle yet), 2026-12-25 (not finished), 2026-12-24 (not finished), 2026-12-23 (not finished), 2026-12-22 (not finished), 2026-12-21 (not finished).

In round 1 the current affairs fan was furthest from the target, by 2 words.

## Test 1: no memory against memory

| Day | No memory | Memory | Difference |
| --- | --- | --- | --- |
| 2026-12-31 | 0.92 | 0.83 | +0.08 |

Each column is an average distance. Difference is no memory minus memory, so above 0 means memory was closer.

Memory was closer on 1 of 1 day, further on 0 and equal on 0. Average difference: +0.08, no standard error from 1 day.

There is no clear difference between the two creators.

Average words solved:

| Day | Creator | sports fan | entertainment fan | current affairs fan |
| --- | --- | --- | --- | --- |
| 2026-12-31 | no memory | 6.8 | 7.5 | 6.5 |
| 2026-12-31 | memory | 4.0 | 7.0 | 6.0 |

## Test 2: plays of the same puzzle

Each puzzle was played 4 times. For one persona on one puzzle, the highest and lowest score were 1.17 words apart on average, and 4 at most. A difference of this size can be luck.

## Test 3: real results against shuffled results

A scoreboard built from the learning rounds predicted each word tried on the test puzzles of 1 day. Its error (Brier score, lower is better) was 0.190. 110 of 999 scoreboards built from shuffled results did as well or better, so the share is 0.111.

This does not show that the creator learned anything. Luck explains it well enough. The test often misses real learning with so few plays.

## Test 4: with news against without news

| Play | sports fan | entertainment fan | current affairs fan |
| --- | --- | --- | --- |
| with news | 6 | 7 | 6 |
| without news | 6 | 6 | 6 |

A score that stays high without news comes from general knowledge.
