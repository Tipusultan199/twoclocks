# Scoring guide for paired nights

For experts who score the sleep lab's recording of a night in which a headband was worn, too. Draft of a training document; the binding rules are those of the current AASM manual.

## 1. What you score, and what you do not

- You score the **sleep lab's recording only**. You do not see the headband, its automatic stages, or the scores of others. If you saw them, the comparison would be worthless.
- One stage for every 30 seconds: W, N1, N2, N3, REM. Use code 8 only where the lab's recording was disconnected.
- Your files have random names and no date. You cannot see whose night it is, or which nights belong together. Please do not try to find out.
- Start at the first epoch of the file, also if the light is still on. Do not cut anything at the start: a missing first minute moves all later scores.

## 2. The stages in short

| stage | what decides | what often goes wrong |
|---|---|---|
| W | alpha rhythm (8 to 13 Hz) for more than half of the epoch, or open eyes with blinks and reading movements | people without clear alpha: look at the eyes and the chin |
| N1 | alpha is gone, low mixed activity (4 to 7 Hz), slow rolling eyes, sharp waves at the vertex | the least reliable stage; do not change the rule from night to night |
| N2 | a K-complex without arousal or a sleep spindle in the first half of this epoch or the last half of the one before | keep N2 until something ends it: an arousal, a large body movement, another stage |
| N3 | slow waves (0.5 to 2 Hz, more than 75 µV from peak to peak over the frontal electrodes) in at least 20 % of the epoch, that is 6 seconds | measure the 75 µV, do not estimate it |
| REM | low mixed activity **and** low chin tone **and** rapid eye movements | keep REM without eye movements as long as the chin stays low and nothing else begins |

## 3. REM sleep without atonia

In healthy REM sleep the muscles are switched off. If they are not, this can be an early sign of a disease of the nervous system, so mark it even if nobody asked for it.
Mark the epoch **and still score it as REM** if eye movements and EEG say so.

- **Tonic:** the chin is active for at least half of the epoch, above its lowest level in NREM sleep.
- **Phasic:** divide the epoch into ten pieces of 3 seconds. At least five of them contain bursts of 0.1 to 5 seconds that are at least four times as high as the background.
  (Some studies use twice the background. The team agrees on one number, from the manual in force, before the first night is scored.)
- Not REM sleep without atonia: snoring that shakes the chin electrode, a loose electrode, an arousal at the end of the epoch.

A headband has no chin electrode. Where a study needs this finding, the sleep lab's recording stays the only source.

## 4. Before your scores count

1. Read this guide and score three training nights with solutions.
2. Score five test nights that at least three other experts have scored. You are accepted if your mean kappa with their consensus is **at least 0.70 for nights of healthy people, or 0.65 for nights of patients**.
3. If you miss it, we look at the epochs together and you score five other nights. After two attempts we stop.
4. One of 25 nights is also scored by a second expert, and neither of you is told which one (`twoclocks tasks` hands out the nights). Below 0.50, we talk before you continue.
5. Once a month everybody gets a report like [this one](SCORING_REPORT.md): agreement with the others, night by night and stage by stage, and one sentence about what to talk about. It is written by `twoclocks scorers`.

Why these numbers: the limit is the highest one that at least 85 % of trained experts pass. I calculated it with the public [Dreem scores](https://github.com/Dreem-Organization/dreem-learning-evaluation) of five trained experts.

| rule for five nights | trained experts pass: healthy people | patients | somebody who guesses in one of five epochs passes: healthy people | patients |
|---|---|---|---|---|
| mean kappa of 0.65 | 94 % | **88 %** | 17 % | **4 %** |
| mean kappa of 0.70 | **86 %** | 66 % | **0 %** | 0 % |
| my first draft: 0.70, at least 0.60 in every night, and 70 % in N3 and in REM | 64 % | 21 % | 0 % | 0 % |

My first draft sounded careful, but it would have sent most of these experts away. For a new group of patients the limit has to be calculated again:
`twoclocks scorers` does this for every table with enough nights ([example](SCORING_REPORT.md#is-the-entry-test-fair)).

## 5. The second look

A computer program scores the night, too. Where it disagrees with you, a second expert scores this epoch without seeing your stage or the computer's.
The second stage replaces yours only if the computer supports it. In [RESULTS.md](RESULTS.md#q8-how-should-a-budget-for-scoring-be-spent) this costs about a fifth more work than one expert, and the result agrees with an unseen expert at least as well as the scores of three experts do.
The program there had learned from the same group of experts. With new experts or a new device, we check this again on the first ten nights.

The computer's stage is never used alone. It only decides where a human looks again.

## 6. What the program checks when you upload

| check | what you may read |
|---|---|
| S1 | scores are missing at the end or at the start |
| S2 | a code that we did not agree on, for example 5 for REM |
| S3 | all scores are some epochs too late or too early |
| S4 | the scores do not follow the signals of this night: probably the name of the file is wrong |

These messages are about files, not about you. Nobody is judged by them.
