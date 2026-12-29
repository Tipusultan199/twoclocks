# Scoring report: public Dreem scores (DOD-O, patients)

<!-- Written by `twoclocks scorers`. -->

An example of the report that keeps a scoring program honest. Data: [Dreem scores](https://github.com/Dreem-Organization/dreem-learning-evaluation) (MIT licence).
It says nothing about the quality of these experts: they did not score by the rules of my guide, and nobody corrected them.

55 nights with two or more experts, 60,471 epochs, 5 experts. Two experts give the same stage in 78% of the epochs.

## Each expert against the consensus of the others

| expert | mean kappa | lowest night | nights below 0.50 | W | N1 | N2 | N3 | REM | what to talk about |
|---|---|---|---|---|---|---|---|---|---|
| expert 1 | 0.72 | 0.30 | 7 | 96% | 25% | 82% | 71% | 83% | scores 4% of the night less as N1 than the others: look at the rule for N1 together; 7 of 55 nights below 0.50 |
| expert 2 | 0.71 | 0.33 | 5 | 85% | 55% | 73% | 95% | 94% | scores 9% of the night less as N2 than the others: look at the rule for N2 together; 5 of 55 nights below 0.50 |
| expert 3 | 0.73 | 0.38 | 3 | 97% | 28% | 86% | 52% | 89% | scores 3% of the night less as N1 than the others: look at the rule for N1 together; agrees too rarely in N3; 3 of 55 nights below 0.50 |
| expert 4 | 0.71 | 0.26 | 5 | 84% | 74% | 82% | 62% | 86% | scores 6% of the night more as N1 than the others: look at the rule for N1 together; agrees too rarely in N3; 5 of 55 nights below 0.50 |
| expert 5 | 0.74 | 0.38 | 5 | 87% | 68% | 85% | 62% | 92% | scores 4% of the night more as N1 than the others: look at the rule for N1 together; agrees too rarely in N3; 5 of 55 nights below 0.50 |

The columns W to REM show how often the expert gives this stage where the others do.

## Each expert against every other (mean kappa)

| | expert 1 | expert 2 | expert 3 | expert 4 | expert 5 |
|---|---|---|---|---|---|
| expert 1 |  | 0.67 | 0.70 | 0.63 | 0.67 |
| expert 2 | 0.67 |  | 0.65 | 0.69 | 0.69 |
| expert 3 | 0.70 | 0.65 |  | 0.64 | 0.69 |
| expert 4 | 0.63 | 0.69 | 0.64 |  | 0.72 |
| expert 5 | 0.67 | 0.69 | 0.69 | 0.72 |  |

## Where they disagree

Of all epochs in which two experts give different stages: N2 or N3 40%, N1 or N2 19%, N2 or REM 12%, W or N1 11%.

## Files to look at

| night | expert | kappa with the others | what it looks like |
|---|---|---|---|
| 18482adf | expert 3 | 0.38 | does not fit: another night, or another way of scoring |
| 4b72b905 | expert 3 | 0.39 | does not fit: another night, or another way of scoring |
| 4b72b905 | expert 4 | 0.38 | does not fit: another night, or another way of scoring |
| 4b72b905 | expert 5 | 0.39 | does not fit: another night, or another way of scoring |
| 90aef91a | expert 1 | 0.30 | does not fit: another night, or another way of scoring |
| a79d1f0e | expert 2 | 0.33 | does not fit: another night, or another way of scoring |
| a79d1f0e | expert 5 | 0.38 | does not fit: another night, or another way of scoring |
| c11c730f | expert 1 | 0.36 | does not fit: another night, or another way of scoring |
| cebd3520 | expert 1 | 0.39 | does not fit: another night, or another way of scoring |
| cebd3520 | expert 2 | 0.33 | does not fit: another night, or another way of scoring |
| cebd3520 | expert 4 | 0.26 | does not fit: another night, or another way of scoring |

## Is the entry test fair?

A new expert scores 5 nights before the work starts ([scoring guide](SCORING_GUIDE.md)). How often would the experts above pass, if the nights were drawn at random? And how often if they guessed in one of five epochs? The solution is the consensus of the others.

| rule | these experts | with guesses |
|---|---|---|
| mean kappa of 0.60 | 97% | 32% |
| **mean kappa of 0.65** | **88%** | **4%** |
| mean kappa of 0.70 | 66% | 0% |
| mean kappa of 0.75 | 34% | 0% |
| mean kappa of 0.70, and 0.60 in every night | 41% | 0% |
| mean kappa of 0.70, 0.60 in every night, and 70% in N3 and in REM | 21% | 0% |

Our rule for this group is a mean kappa of 0.65: the highest one that at least 85% of the experts pass. Stricter rules sound safe, but they send good experts away.
