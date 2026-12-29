# Device validation report (example)

<!-- Written by `twoclocks report`. -->

This is an exercise with public data: the report that a validation study ends with. It is not a statement about any product.
The "device" is the EEG headband of the BOAS data together with the staging model of the authors. They trained the model on human scores with cross-validation and published its stages (`stage_ai`).

## Question

Do the sleep stages from the headband agree with the consensus of human experts who scored the sleep lab's recording of the same night?

## Data

96 nights of 76 people, 86,430 epochs of 30 seconds in which both have a stage. None of these nights was used to choose anything. The two recordings of a night were compared epoch by epoch; clock errors in these files are far below one epoch, so they do not matter here.

## Criteria, fixed before the data were opened

1. The lower end of the 95 % interval of Cohen's kappa is at least 0.60.
2. For W, N2, N3 and REM, the lower end of the 95 % interval of the positive percent agreement (PPA) is at least 70%.

N1 has no criterion, because human experts do not agree on it either.

## Result: **not met**

| | value | 95 % interval | criterion | |
|---|---|---|---|---|
| kappa | 0.77 | 0.75 to 0.80 | at least 0.60 | met |
| same stage | 87.0% | 85.3% to 88.4% | | |
| W, PPA | 89.1% | 86.9% to 91.2% | at least 70% | met |
| N1, PPA | 27.9% | 24.0% to 31.6% | | |
| N2, PPA | 92.3% | 90.3% to 94.0% | at least 70% | met |
| N3, PPA | 55.6% | 45.5% to 64.6% | at least 70% | not met |
| REM, PPA | 85.8% | 82.1% to 89.0% | at least 70% | met |
| W, NPA | 97.1% | 96.0% to 98.1% | | |
| N1, NPA | 99.0% | 98.8% to 99.1% | | |
| N2, NPA | 85.7% | 83.9% to 87.4% | | |
| N3, NPA | 99.1% | 98.7% to 99.4% | | |
| REM, NPA | 96.4% | 95.5% to 97.2% | | |

Intervals come from 10,000 random draws of people. PPA (positive percent agreement): of the epochs to which the experts gave this stage, the share to which the device gave it, too. NPA: of all other epochs, the share to which the device did not give it.

## Which stages are confused

| experts \ device | W | N1 | N2 | N3 | REM |
|---|---|---|---|---|---|
| W | 89 % | 2 % | 5 % | 0 % | 3 % |
| N1 | 27 % | 28 % | 34 % | 0 % | 11 % |
| N2 | 2 % | 1 % | 92 % | 1 % | 4 % |
| N3 | 0 % | 0 % | 44 % | 56 % | 0 % |
| REM | 2 % | 1 % | 11 % | 0 % | 86 % |

## Measures of the whole night

| | experts | device | mean difference | 95 % of the nights lie between |
|---|---|---|---|---|
| total sleep time (min) | 376 | 373 | -2.7 | -43 and +37 |
| sleep efficiency (%) | 83 | 83 | -0.5 | -9 and +8 |
| time until asleep (min) | 38 | 36 | -2.1 | -22 and +18 |
| awake after falling asleep (min) | 38 | 43 | +4.8 | -39 and +49 |
| time until REM (min) | 124 | 73 | -51.3 | -205 and +102 |
| N1 (min) | 16 | 9 | -6.7 | -23 and +10 |
| N2 (min) | 270 | 275 | +4.9 | -58 and +67 |
| N3 (min) | 19 | 15 | -4.7 | -34 and +24 |
| REM (min) | 70 | 74 | +3.8 | -41 and +49 |

## How many people would the next study need?

This part was added after the plan and has no criterion. If the people of the next study were like these, a study would meet each criterion with this chance:

| people | kappa | W, PPA | N2, PPA | N3, PPA | REM, PPA | all together |
|---|---|---|---|---|---|---|
| 10 | 93% | 100% | 100% | 1% | 75% | 0% |
| 20 | 100% | 100% | 100% | 0% | 92% | 0% |
| 30 | 100% | 100% | 100% | 0% | 99% | 0% |
| 40 | 100% | 100% | 100% | 0% | 100% | 0% |
| 60 | 100% | 100% | 100% | 0% | 100% | 0% |
| 80 | 100% | 100% | 100% | 0% | 100% | 0% |
| 120 | 100% | 100% | 100% | 0% | 100% | 0% |

About 20 people give a chance of 90 % for each criterion except N3. There, more people do not help: the value itself is below the limit, so the device has to get better first.

## Limits

- One headband, one group of researchers, people without severe illness. A study for a medical claim needs the people for whom the device is meant.
- The experts' consensus is the reference, but experts disagree, too. In the Dreem data of this repository two experts agree with a kappa of about 0.7.
- The analysis software would have to be validated itself (IEC 62304, ISO 13485); [REQUIREMENTS.md](REQUIREMENTS.md) shows how each requirement is linked to its tests.
