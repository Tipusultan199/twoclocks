# Analysis plan

This plan was committed before any of the test recordings was opened. The commit history shows the order: plan, then results.
Changes made after that are listed at the end, with the reason.

## Data

| data | used to build the methods ("design") | used once for the results ("test") |
|---|---|---|
| [BOAS](https://openneuro.org/datasets/ds005555) 1.1.3, sleep lab and headband in the same night | 32 nights of 24 people (list in [configs/main.yaml](../configs/main.yaml)) | the other 96 nights of 76 people |
| [Simultaneous measurements](https://physionet.org/content/simultaneous-measurements/1.0.2/) 1.0.2, ECG of four devices | x001, x005, x008, x012 | the other 9 people |
| [Dreem scores](https://github.com/Dreem-Organization/dreem-learning-evaluation), five experts per night | 25 nights of healthy people (DOD-H) | 55 nights of patients (DOD-O) |

People, not nights, were divided: all nights of a person are on the same side.

**What was seen before this plan.** All limits and settings come from the design data. From the test data I had seen: the table of people
of BOAS, and for DOD-O the overall agreement of the experts (kappa of pairs, share of epochs in which all five agree, share of each stage).
No recording and no single night of the test data had been opened; I only looked at the names and sizes of the files.

**The rehearsal.** The complete study was first run on the design data. It showed one gap: white noise from a loose electrode passed the check of
signal quality (found in 16 of 28 nights). The rule for noise was changed before this plan was committed. All other checks and methods stayed as they were.

## Questions

Confidence intervals come from 10,000 random draws of people (all nights of a person together). "Error" is always in milliseconds.

**Q1. Both files of a night start at the same time. How far apart do the clocks run after that, and what does each method leave?**
BOAS describes the two recordings as acquired simultaneously. It does not say how exact this is, and for sleep stages of 30 seconds it hardly matters.
The time map is made from the electrodes on one side of the head. It is tested on the windows of the other side, which it has never seen,
in both directions, and the two answers are averaged. The electrodes of the two sides can differ by a constant (up to about 1 ms), so the median
difference is removed for every method, but not for the published files. For each night: the error that is not exceeded in 95 % of the night.
Compared are: the files as published, the best single shift, one straight line
(the method of [Luna's INSERT](https://zzz-luna.org/luna/vignettes/insert/) with its default settings), and TwoClocks.
*Success:* TwoClocks leaves at most 10 ms in at least 95 % of the nights that it accepts.
Reported as well: how many nights have a jump of the clock (10 ms or more; 5 ms if a device was silent at this moment), and whether both
sides of the head show it independently.

**Q2. Does it find errors that are known exactly?**
Into the headband's left channel of every night I build a start up to two hours off, a drift of up to 300 ppm, up to three breaks
(20 ms to 60 s lost or added, half of them without a trace in the file), and in a quarter of the nights a wrong sampling rate in the header.
The truth is the built-in error on top of the map of the untouched right side.
A break counts as found if it is reported within 30 s of its place and within 10 ms of its size. A break is "visible" if there are at least
150 s of usable signal on both sides of it. A reported jump that belongs to no built-in break and to no jump of the untouched night is a false one.
The two simple methods get the true start for free.
*Success:* at least 95 % of the visible breaks found; at most one false jump in 20 nights; error at most 10 ms (95 % of the night) in at least 95 % of the nights.

**Q3. Does it refuse recordings that do not belong together?**
Every headband night is combined with three sleep lab recordings of other nights, one of them of the same person if there is one.
*Success:* none is accepted.

**Q4. Does it work for other devices and another signal, and does it agree with experts?**
For nine people, the raw ECG files of a FAROS, a Hexoskin and a SOMNOtouch are aligned with a NeXus. The authors of the data published an
alignment that they made and checked by hand. Both time maps are compared along the whole recording, after removing the constant that comes
from the different leads. Loops over three devices must add up to zero.
*Success:* all pairs aligned without help; difference from the experts at most 5 ms (95 % of the recording) in every pair.

**Q5. Do the checks find mistakes in deliveries, and are they quiet when nothing is wrong?**
21 kinds of mistakes are built into every night, one at a time. A mistake is found if the check that is responsible for it reports it.
If this check already had something to say about the untouched night, the night is left out for this kind of mistake (not for clock jumps, because they have a place).
Clock jumps are built in where both devices have a usable signal: where one of them is silent, nobody can find a jump.
*Success:* each kind found in at least 95 % of the nights. For the untouched nights every message is listed. Messages of the checks
F1 to F6, F8, F10 to F12, S1, S2 and P1 count as false alarms unless the file itself proves them right.
Messages about sides (F7), scores (S3, S4) and signals (Q1) are looked at one by one.

**Q6. Does the headband alone know when its signal is bad?**
The truth comes from the sleep lab: in a good epoch both devices show the same signal (similarity above 0.6), in a bad one they do not (below 0.3).
Only epochs with a good sleep lab channel count.
*Success:* at least 80 % of the bad epochs found, at most 2 % of the good epochs called bad.

**Q7. Does the repair matter for somebody who uses the data?**
(a) Similarity of the two devices in the band of sleep spindles (11 to 16 Hz), in slow waves (0.5 to 4 Hz) and in the whole EEG, at the same moment of the published
and of the repaired files. The map comes from the other side of the head. (b) A small linear model predicts the sleep lab's F3 and F4 from the headband.
It is trained on published or on repaired nights of all other people, and tested on repaired nights. No success criterion: this question measures a size.

**Q8. How should a budget for scoring be spent?**
Quality is the agreement (kappa) with an expert whose scores were not used. Cost is the number of scored epochs per epoch of the night.
*Main hypothesis:* one expert plus a second look by another expert only where a computer program disagrees is as good as two experts plus a third who decides
(not worse by more than 0.02), at a cost below 1.5 instead of about 2.2. The same number of second looks at random places is the control.

**Q9. Are odd score files found?**
In every night one of the five files is moved by 2 to 40 epochs, or replaced by the file of another night.
*Success:* at least 90 % of the moved files found with the exact number of epochs, and at least 90 % of the exchanged files noticed. Files that are odd without my help are listed.

**Q10. A device validation report, as an example.**
Data: the stages that the authors' model gave from the headband's signals (`stage_ai` in BOAS, trained by them with cross-validation), against the consensus of the human experts, on the 96 test nights.
Success criteria, fixed here: the lower end of the 95 % interval of kappa is at least 0.60, and the lower end of the positive percent agreement for each of the stages W, N2, N3 and REM is at least 70 %.
N1 is reported without a criterion, because human experts do not agree on it either. The report says "not met" if a criterion is not met.

## Rules

- Every test night is processed once with the code of the commit that holds this plan. If a mistake in the code makes a repetition necessary, it is listed below.
- All questions are reported, also those that fail.
- Nights in which TwoClocks refuses its answer are counted and shown, never dropped silently.

## Changes after the plan

No question, limit or criterion was changed.

### Before the results were opened

Added while the test nights were being processed:

- **the pulse as an independent witness** (end of Q1 in [RESULTS.md](RESULTS.md)). Both devices have a pulse sensor that uses light. If a clock really jumps, the pulse waves must jump, too.
  The settings in [pulse.py](../src/twoclocks/pulse.py) come from the design nights. It has no criterion; every jump that can be tested is shown.
- the table "How many people would the next study need?" in [VALIDATION.md](VALIDATION.md). It has no criterion.
- the report about single experts, [SCORING_REPORT.md](SCORING_REPORT.md). It uses the same scores as Q8 and Q9 and has no criterion.
- the order of the bytes in the names of recordings (UUIDs) in the Onda tables was corrected, so Julia reads the same names. This has nothing to do with the study.

### After the results were opened: two mistakes in the evaluation

Both changed a "not met" into a "met", so here is exactly what happened. The methods were not touched.

| | first result | corrected result |
|---|---|---|
| Q2, false jumps | 7 in 95 nights (not met) | 2 in 95 nights (met) |
| Q8, difference to two experts and a third | -0.025 (-0.033 to -0.017), cost 1.60 (not met) | +0.022 (+0.016 to +0.028), cost 1.19 (met) |

- **Q2.** The plan says that a jump which the untouched night already had is not a false one. The program compared the *start* of a pause with the *end* of the same pause and allowed five minutes.
  So five real jumps at longer pauses were counted as false (sub-28, sub-42, sub-43, sub-47, sub-50). They are in the table of real jumps in Q1, where both sides of the head show them.
  Q2 was computed again for all nights with the same random numbers; every other value is identical to the first run. The two that remain are true mistakes: breaks that were found with the right size, but at the wrong place.
- **Q8.** The authors' computer program starts at the first epoch that all five experts have scored (a rule in their `evaluation.py`). I had put its stages at the start of the experts' files.
  The computer alone had a kappa of 0.08, which cannot be right for a published program, so I looked again. With the rule, the length of the program's file fits in all 55 nights,
  and in each of them the best agreement between program and experts is exactly at the place that the rule gives. The computer alone then has 0.71. Q9 does not use the computer's stages, so its first result stands.

### Changed after the study

- The check **F5** (unit of the signals) gave a wrong hint in five nights, in which one electrode had no contact: such a signal is a thousand times too small, too. Now F5 speaks only if all compared channels of a device have the wrong size.
  [RESULTS.md](RESULTS.md) shows the older version. With the new one, the hint is gone in all five nights, and the built-in mistake is still found in all 96.
- The code was brought into a form that is easier to read (shorter lines). To be sure that nothing else changed, eight test nights were computed again from the raw files, with all questions.
  Every number is identical to the stored answer, except for F5 in sub-38 as described above.
