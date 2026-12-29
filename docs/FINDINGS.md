# What the checks found in public data

The checks were tested on open recordings, and they found some things that users of these recordings may want to know.
First of all: these are careful and very useful data sets, shared by people who did not have to do it. Nothing below touches what they were made for.
It is the best argument for automatic checks, because such things happen in every study and cannot be seen by looking at the files.

The numbers can be counted again with [tools/findings.py](../tools/findings.py), and `twoclocks inspect data/boas` writes the questions to the site.
For BOAS they include all 128 nights: the 32 that were used to build the methods and the 96 test nights of [RESULTS.md](RESULTS.md).

## BOAS: a clock jump at every long pause

[BOAS](https://openneuro.org/datasets/ds005555) holds 1,001 hours of 100 people who slept with a sleep lab's recorder and a headband at the same time. Both files of a night have the same start time.

- In a typical night the clocks are up to 86 ms apart (median of the largest differences; at most 286 ms). They are more than 20 ms apart in 120 of 128 nights, and more than 100 ms in 46.
- The headband's clock drifts slowly against the lab's: 4.9 ppm in the median, that is 18 ms per hour.
- **In 29 nights, a clock jumps.** There are 32 jumps of 41 to 305 ms.

Nearly all jumps have the same reason. The sleep lab's recording has 28 pauses of more than one minute in the middle of the night, for example when somebody gets up and is disconnected.
**At every one of these 28 pauses the clock jumps, always in the same direction:** the gap in the file is 81 to 305 ms shorter than the real pause. Two more jumps are at pauses of ten seconds.
My guess is that the recorder needs a moment to start again and that this moment is missing in the file, but only the authors or the manufacturer can know. The headband was silent for more than a minute six times, and only one of these places has a jump. The last of the 32 jumps is at a headband pause of 48 seconds.

The [pulse](RESULTS.md#an-independent-witness-the-pulse) shows the same jumps, although it comes from other sensors of the two devices.

*Does it matter?* Not for sleep stages of 30 seconds. It does for everybody who compares waves of the two devices or trains a model on one device with the signals of the other:
in the band of sleep spindles, the similarity of the published files is −0.01, and 0.85 after the correction. The corrections for all nights are a small table: [corrections/](../corrections/).

## BOAS: exchanged electrodes in three nights

In sub-3, sub-7 and sub-94, each headband channel is more similar to the lab's electrode on the *other* side of the head. The lab's own C3 and C4 show which device is wrong:
C3 fits F4 better, and C4 fits F3 better, although both pairs sit on opposite sides. So in these three nights, F3 and F4 of the sleep lab are probably exchanged.
This changes nothing for sleep stages, but it does for everybody who looks at the left and the right side. The program only asks; it never exchanges channels on its own.

## BOAS: what a site would have been asked

| night | question |
|---|---|
| sub-8 | The night is only 3.4 hours long. |
| sub-16 | The age is missing in the list of people. |
| sub-1, sub-13, sub-57 | The headband is silent for hours (sub-57: only the left channel). Battery, radio connection or a plug? |
| sub-7, sub-29, sub-38, sub-61, sub-65, sub-67, sub-75, sub-87 | One electrode of the headband has almost no signal for a large part of the night (sub-87: both). Does it touch the skin? |
| sub-11 | Mains hum in the left channel of the headband. |
| sub-38, sub-47, sub-99 | Mains hum in F3 or F4 of the sleep lab. |

Together with sub-3 and sub-94 (above) and with two nights that got only a wrong question (sub-17 and sub-121, below), this makes 20 of 128 nights. The other 108 are ready to use without asking anybody.

## Messages that were wrong

For the 96 test nights I looked at every message ([list](RESULTS.md#q5-mistakes-in-deliveries)). In 8 nights one of them was wrong:

- **S4**, "the scores do not follow the brain signals", in sub-8, sub-17 and sub-121. The scores are right: they fit the stages of the authors' program best without any shift. One of these nights is very short.
- **F5**, "wrong unit", in sub-38, sub-61, sub-65, sub-67 and sub-75. In truth one electrode had no contact, which Q1 reported as well. F5 was changed after the study ([plan](ANALYSIS_PLAN.md#changed-after-the-study)).

## Bad signals that the headband did not notice

This criterion was not met: the headband alone found 72 % of its bad epochs, and I wanted 80 %. After the study I looked at the 2,855 epochs that it missed. They have four reasons:

| share | what is seen | what it means |
|---|---|---|
| 49 % | Both headband channels agree with each other, but not with the lab. | Probably the electrode that all channels of one device share (its reference) carries another signal. One channel alone cannot show this. |
| 26 % | Only this headband channel is different. | A real miss. |
| 13 % | The lab's F3 or F4 does not agree with its own neighbour C3 or C4. | The lab's signal is the bad one, so the headband is right. Nearly all of these epochs are in one night (sub-4). |
| 13 % | At the exact place of the time map, the signals are similar after all. | The measure of the study was too strict: it counts a window as different if it fits even better upside down at another place. |

Without the last two groups the headband finds 77 % of its bad epochs, so the criterion would still not be met. The next version of this check has to compare the channels of a device with each other.
I did not add it here, because the same nights would then have been used to build and to test it.

## Four devices, one heart: a wrong rate in the header

In the [simultaneous measurements](https://physionet.org/content/simultaneous-measurements/1.0.2/), the raw NeXus files of ten people (x004 to x013) say 8,192 samples per second. The hearts in the files of the three other devices say 8,000.
The authors' page says 8,000, too, and their processed files are right; only the headers of the raw files are wrong. Whoever trusts them is wrong by 42 seconds after half an hour.
The FAROS has the most restless clock of all devices here: it is 165 to 435 ppm fast, and this changes within one recording.

## Dreem scores: difficult nights, and a trap

- 11 of the 275 score files of patients do not fit the other four experts (kappa below 0.4). In three nights it is one single file (18482adf, 90aef91a, c11c730f), which is worth a look.
  In the other three (4b72b905, a79d1f0e, cebd3520) two or three files are odd, so the night itself is difficult to score. In the 25 nights of healthy people, two single files are odd (095d6e40, aa160c78).
- The files of the computer programs start later than those of the experts, in 51 of 55 nights and by up to 3.8 hours: at the first epoch that all five experts have scored. The rule is in the authors' evaluation code, but not in the files.
  I overlooked it at first and got a kappa of 0.08 instead of 0.71 ([plan](ANALYSIS_PLAN.md#after-the-results-were-opened-two-mistakes-in-the-evaluation)). A file with scores should always say at which moment it starts.

## If you maintain one of these data sets

Please open an issue if something here is wrong, or if I can help with a corrected version.
