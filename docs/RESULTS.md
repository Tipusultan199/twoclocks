# Results

<!-- Written by `twoclocks report`. All numbers are also in results.json. -->

The questions, criteria and data are those of the [analysis plan](ANALYSIS_PLAN.md), which was fixed before these recordings were opened. 96 nights (751 hours) from two devices, intervals from 10,000 random draws of people. The nights were processed with version 0.1.0 (c041b8c) of the code.

## 10 of 12 criteria are met

| question | criterion | result | |
|---|---|---|---|
| Q1 published clocks | at most 10 ms left in at least 95 % of the accepted nights | 92 of 96 (96%) | met |
| Q2 known errors: found | at least 95 % of the visible breaks | 128 of 132 (97%) | met |
| Q2 known errors: false jumps | at most 1 in 20 nights | 2 in 95 nights | met |
| Q2 known errors: accuracy | at most 10 ms in at least 95 % of the nights | 92 of 95 (97%) | met |
| Q3 wrong pairs | none accepted | 0 of 288 | met |
| Q4 four devices: aligned | all pairs, without help | 27 of 27 (100%) | met |
| Q4 four devices: accuracy | at most 5 ms from the experts' alignment in every pair | largest 3.4 ms | met |
| Q5 mistakes in deliveries | each kind found in at least 95 % of the nights | 21 of 21 kinds; lowest: left and right exchanged, 92 of 95 (97%) | met |
| Q6 bad signals | at least 80 % found, at most 2 % false | 72.4% found, 0.6% false | **not met** |
| Q8 budget for scoring | not worse by more than 0.02 kappa than two experts and a third, cost below 1.5 | +0.022 (+0.016 to +0.028), cost 1.19 | met |
| Q9 odd score files | at least 90 % of moved and of exchanged files found | moved 50 of 52 (96%), exchanged 51 of 52 (98%) | met |
| Q10 example of a device validation | kappa at least 0.60; W, N2, N3, REM at least 70 % (lower ends of the intervals) | not met: N3 | **not met** |

**Corrected after the first evaluation:** In Q2, jumps that a night already had before were counted as false if the pause around them was longer than five minutes. In Q8, the computer's stages were placed at the start of the file, although the authors' program starts where all five experts have begun. The methods were not changed. The first numbers are in the [plan](ANALYSIS_PLAN.md#changes-after-the-plan).

## Q1. How far apart are the clocks?

![Clock difference of all nights](figures/clocks.png)

![Error per night and method](figures/errors.png)

Medians over 96 nights, in milliseconds. The map comes from one side of the head and is tested on the other side.

| | middle error | 95 % of the night | worst night | nights with 10 ms or better | time with more than 20 ms |
|---|---|---|---|---|---|
| files as published | 35.3 | 77.5 | 186 | 4 of 96 (4%) | 63% |
| best single shift | 35.4 | 68.6 | 131 | 4 of 96 (4%) | 61% |
| one straight line (Luna's method) | 1.3 | 3.8 | 183 | 68 of 96 (71%) | 13% |
| TwoClocks | 0.7 | 2.1 | 12 | 92 of 96 (96%) | 0% |

In the 74 nights without a jump, one straight line leaves 3.0 ms (median of the 95 % errors) and TwoClocks 2.1 ms. In the 22 nights with a jump it is 63 ms against 1.9 ms. So a straight line is good enough as long as nothing happens; the difference is made by the nights in which a clock jumps or bends.

3 nights (sub-38, sub-61, sub-67) have a time map but no test: one of the two electrodes of the headband had no contact, so there is no other side of the head. For all methods they count as nights that did not reach 10 ms.

Every jump that was found. Left and right are the sizes that each side of the head shows on its own:

| night | at hour | jump (ms) | left | right | what happened there |
|---|---|---|---|---|---|
| sub-12 | 4.38 | -130 | -130 | -130 | the sleep lab's recording paused for 185 s |
| sub-16 | 1.32 | -134 | -134 | -134 | the sleep lab's recording paused for 130 s |
| sub-17 | 4.90 | -165 | -165 | -165 | the sleep lab's recording paused for 151 s |
| sub-28 | 0.84 | -80 | -81 | -79 | the headband was silent for 675 s |
| sub-34 | 0.75 | -142 | -141 | -141 | the sleep lab's recording paused for 223 s |
| sub-34 | 4.45 | -151 | -151 | -151 | the sleep lab's recording paused for 229 s |
| sub-35 | 4.52 | -107 | -107 | -108 | the sleep lab's recording paused for 272 s |
| sub-39 | 1.56 | -93 | -93 | -93 | the sleep lab's recording paused for 183 s |
| sub-42 | 5.41 | -175 | -175 | -175 | the sleep lab's recording paused for 798 s |
| sub-43 | 3.97 | -160 | -160 | -160 | the sleep lab's recording paused for 438 s |
| sub-47 | 0.22 | -118 | -118 | not seen | the sleep lab's recording paused for 382 s |
| sub-48 | 0.21 | -164 | -166 | -165 | the sleep lab's recording paused for 13 s |
| sub-50 | 0.31 | -154 | -154 | -154 | the sleep lab's recording paused for 10 s |
| sub-50 | 2.82 | -149 | -150 | -149 | the sleep lab's recording paused for 313 s |
| sub-53 | 3.54 | -90 | -90 | -90 | the sleep lab's recording paused for 247 s |
| sub-54 | 3.04 | -156 | -156 | -156 | the sleep lab's recording paused for 176 s |
| sub-59 | 0.72 | -135 | -134 | -135 | the sleep lab's recording paused for 134 s |
| sub-63 | 0.86 | -117 | -117 | -118 | the sleep lab's recording paused for 102 s |
| sub-64 | 4.68 | -124 | -125 | -124 | the sleep lab's recording paused for 130 s |
| sub-66 | 7.31 | -196 | -196 | -195 | the sleep lab's recording paused for 123 s |
| sub-68 | 6.15 | -191 | -191 | -191 | the sleep lab's recording paused for 202 s |
| sub-73 | 3.50 | -101 | -101 | -101 | the sleep lab's recording paused for 144 s |
| sub-90 | 4.35 | -136 | -136 | -136 | the sleep lab's recording paused for 152 s |
| sub-99 | 5.89 | -91 | -91 | -91 | the sleep lab's recording paused for 236 s |

### An independent witness: the pulse

*Added after the plan, without a criterion. Its settings were fixed on the design nights before the test nights were opened.*

![Jumps in the EEG and in the pulse](figures/pulse.png)

Both devices also measure the pulse, with light at the forehead and at the finger. This needs no electrode and no brain signal. For 13 of the 24 jumps, both pulse sensors exist and have a usable signal before and after it. In 13 of 13 (100%) of them the pulse waves jump in the same direction as the EEG. The size differs by 19 ms (median); on average the clock jumps by -128 ms in the EEG and by -138 ms in the pulse. In one more place (sub-34, hour 0.75) the search took the neighbouring heart beat, about a second away (-1404 ms), so this place says nothing. At 55 places without a clock jump, the pulse changes by 11 ms (median): the time from the heart to the finger depends on the position of the body, so the pulse can confirm a jump, but it cannot measure it as well as the EEG.

## Q2. Clock errors that are known exactly

136 breaks were built into 95 nights. 132 of them have enough signal on both sides to be seen, 72 without any trace in the file. Found: 128 of 132 (97%), without a trace: 69 of 72 (96%).
The place is off by 0.1 s and the size by 0.6 ms (medians). The smallest of them changed the clock by 7 ms.

| | nights with 10 ms or better | middle night (95 % error) | no answer |
|---|---|---|---|
| best single shift | 0 of 95 (0%) | 5 s | 21 |
| one straight line (Luna's method) | 11 of 95 (12%) | 3 s | 18 |
| TwoClocks | 92 of 95 (97%) | 0.8 ms | 2 |

The two simple methods got the true start for free. They were not made for breaks or wrong sampling rates; this table shows why a tool that says nothing about them is a risk.

Missed: +14976 ms, -62 ms, +68 ms, +82 ms.

## Q3. Recordings that do not belong together

288 pairs of a headband and a sleep lab recording from different nights, 34 of them from the same person: 0 accepted. With 95 % confidence, the true rate is below 1.0%. None of the real pairs was refused.

## Q4. Other devices, another signal

ECG of four devices from 9 people. 27 of 27 pairs were aligned without any time stamp. Compared with the alignment that the authors made and checked by hand:

| person | device | true rate / rate in the header | drift (ppm) | constant (ms) | 95 % of the recording (ms) |
|---|---|---|---|---|---|
| x002 | FAROS | 1 | 383 to 435 | +3.7 | 0.5 |
| x002 | HX | 1 | 79 | +0.2 | 0.0 |
| x002 | SOT | 1 | 27 | +25.0 | 0.5 |
| x003 | FAROS | 1 | 227 to 356 | -0.1 | 1.1 |
| x003 | HX | 1 | 79 | -3.5 | 0.7 |
| x003 | SOT | 1 | 27 | +0.0 | 0.7 |
| x004 | FAROS | 1.024 | 289 to 353 | +0.0 | 3.4 |
| x004 | HX | 1.024 | 42 | -3.0 | 0.9 |
| x004 | SOT | 1.024 | -11 | +13.2 | 1.3 |
| x006 | FAROS | 1.024 | 177 to 291 | -0.3 | 3.2 |
| x006 | HX | 1.024 | 40 | -5.6 | 0.1 |
| x006 | SOT | 1.024 | -11 | +9.9 | 0.0 |
| x007 | FAROS | 1.024 | 196 to 277 | +0.3 | 0.6 |
| x007 | HX | 1.024 | 41 | -2.2 | 0.3 |
| x007 | SOT | 1.024 | -11 | +2.8 | 0.2 |
| x009 | FAROS | 1.024 | 200 to 308 | +0.1 | 0.6 |
| x009 | HX | 1.024 | 40 | -6.0 | 0.2 |
| x009 | SOT | 1.024 | -11 | +10.6 | 0.7 |
| x010 | FAROS | 1.024 | 332 to 372 | -0.1 | 0.7 |
| x010 | HX | 1.024 | 41 | -4.0 | 0.1 |
| x010 | SOT | 1.024 | -11 | +0.2 | 0.2 |
| x011 | FAROS | 1.024 | 199 to 323 | -0.1 | 0.4 |
| x011 | HX | 1.024 | 40 | -4.4 | 0.1 |
| x011 | SOT | 1.024 | -11 | +15.6 | 0.9 |
| x013 | FAROS | 1.024 | 202 to 273 | +0.0 | 2.5 |
| x013 | HX | 1.024 | 41 | -4.7 | 0.2 |
| x013 | SOT | 1.024 | -10 | +5.7 | 0.9 |

The constant comes from the different places of the electrodes. The header of the NeXus file states a wrong sampling rate for 7 of the people (x004, x006, x007, x009, x010, x011, x013); it was found and corrected automatically.
Loops over three devices, which must add up to zero: 36 loops, 95 % error 1.1 ms in the middle loop and 6.1 ms in the worst.

## Q5. Mistakes in deliveries

| mistake that was built in | check | found | what the site reads |
|---|---|---|---|
| upload broke off | F1 | 96 of 96 (100%) | The file ends after 5:55 h, but it should be 8:55 h long. The upload probably broke off. Please send the file again. |
| name and birth date in the header | F2 | 96 of 96 (100%) | The header of the file contains text that could be a name or a birth date. Please remove it and send the file again. We do not keep this copy. |
| channel missing | F3 | 96 of 96 (100%) | The channel PSG_F4 is missing. Please use the agreed channel names, or tell us which channel it is. |
| channel has another name | F3 | 96 of 96 (100%) | The channel HB_1 is missing. Please use the agreed channel names, or tell us which channel it is. |
| wrong sampling rate in the header | F4 | 96 of 96 (100%) | The header says 256 samples per second, but compared with the sleep lab the device recorded 250. We used the true rate. Please correct the export settings before the next night. |
| values in millivolts, header says microvolts | F5 | 91 of 91 (100%) | The signal is about 0.0179 microvolts large. Brain signals have about 10 to 100. It fits if all values are multiplied by 1000. Please check the unit in the export settings. |
| headband of another night | F6 | 96 of 96 (100%) | The two recordings do not show the same night: the headband's brain signals appear nowhere in the recording of the sleep lab. Please check whether files of two nights were mixed up. |
| left and right exchanged | F7 | 92 of 95 (97%) | Left and right look exchanged: each headband channel fits the other side of the head better. The sleep lab's other electrodes (PSG_C3 and PSG_C4) say that the mistake is in the recording of the headband. Please check where each electrode was placed. We keep the night, but do not exchange the channels without your answer. |
| one channel upside down | F8 | 96 of 96 (100%) | One of these two channels is upside down (plus and minus exchanged). We turned the headband's channel. Please check the order of the electrodes in the export settings. |
| 2 to 30 seconds lost without a trace | F9 | 95 of 96 (99%) | The clocks jump by 13.8 seconds. The file does not show any break there. We corrected it. |
| pause with a wrong length (50 to 500 ms) | F9 | 96 of 96 (100%) | The clocks jump by 395 milliseconds. The device was silent there for 192 seconds. We corrected it. |
| start time one hour off (daylight saving) | F10 | 96 of 96 (100%) | One of the two start times is wrong by 60 minutes. This looks like daylight saving time. The signals gave us the right position. Please set the clock of the device or of the computer. |
| same night delivered under a second name | F11 | 96 of 96 (100%) | We already have this recording, under the name another-night. Please tell us which name is right. |
| recording ends after 2 to 3.5 hours | F12 | 95 of 95 (100%) | The recording is only 3.4 hours long. We agreed on at least 4. Please tell us why it ended early. |
| last part of the night not scored | S1 | 96 of 96 (100%) | There are scores for 922 epochs, but the recording has 1070. Please send the scores for the whole night. |
| scores with other codes (REM = 5) | S2 | 96 of 96 (100%) | The scores contain codes that we do not know: '5'. Please export the scores with the agreed codes (0 = W, 1 = N1, 2 = N2, 3 = N3, 4 = REM, 8 = PSG disconnected). |
| scores 1 to 20 minutes late or early | S3 | 94 of 96 (98%) | The scores are 30 epochs (15.0 minutes) too late, compared with the brain signals. Please check at which moment the scoring was started. |
| scores of another night | S4 | 93 of 93 (100%) | The scores do not follow the changes of the brain signals. They may belong to another night. Please check the name of the score file. |
| electrode falls off (noise or silence) | Q1 | 85 of 85 (100%) | Only 38% of the night has a good signal. The main reason: silent. The longest bad part is from 3:23 h to 8:55 h. Please check the battery, the radio connection and the plugs. |
| mains hum (cable next to the bed) | Q1 | 85 of 85 (100%) | Only 3% of the night has a good signal. The main reason: mains hum. The longest bad part is from 4:28 h to 6:25 h. Please check the ground electrode, and keep chargers and cables away from the bed. |
| typing error in the list of people | P1 | 95 of 95 (100%) | The age is missing or impossible for this study (allowed: 18 to 90 years). Please correct the list. |

The untouched nights: 34 of 96 have at least one message.

| check | messages | what must be true |
|---|---|---|
| F12 | 2 | The night is long enough. |
| F5 | 5 | The signals have the size of brain signals, so the unit in the header is right. |
| F7 | 1 | Left is left and right is right on both devices. |
| F9 | 24 | The clocks of both devices agree during the whole night. Drift and jumps are measured and removed. |
| P1 | 1 | The sleeper is in the list of people, with a possible age and sex. |
| Q1 | 15 | Every channel of a pair has a good signal for most of the night. |
| S4 | 3 | The scores follow the brain signals of this night. |

What stands behind these messages, and which of them are wrong, is in [FINDINGS.md](FINDINGS.md).

<details><summary>All messages about the untouched nights</summary>

| night | check | where | message |
|---|---|---|---|
| sub-8 | F12 | reference | The recording is only 3.4 hours long. We agreed on at least 4. |
| sub-8 | F12 | device | The recording is only 3.4 hours long. We agreed on at least 4. |
| sub-8 | S4 | scores | The scores do not follow the changes of the brain signals. They may belong to another night. |
| sub-11 | Q1 | HB_1 | Only 37% of the night has a good signal. The main reason: mains hum. The longest bad part is from 5:28 h to 8:12 h. |
| sub-12 | F9 | device, 4:22 h | The clocks jump by 130 milliseconds. The sleep lab's recording paused there for 185 seconds. We corrected it. |
| sub-13 | Q1 | HB_1 | Only 45% of the night has a good signal. The main reason: silent. The longest bad part is from 3:46 h to 8:18 h. |
| sub-13 | Q1 | HB_2 | Only 45% of the night has a good signal. The main reason: silent. The longest bad part is from 3:46 h to 8:18 h. |
| sub-16 | F9 | device, 1:19 h | The clocks jump by 134 milliseconds. The sleep lab's recording paused there for 130 seconds. We corrected it. |
| sub-16 | P1 | people | The age is missing or impossible for this study (allowed: 18 to 90 years). |
| sub-17 | F9 | device, 4:54 h | The clocks jump by 165 milliseconds. The sleep lab's recording paused there for 151 seconds. We corrected it. |
| sub-17 | S4 | scores | The scores do not follow the changes of the brain signals. They may belong to another night. |
| sub-28 | F9 | device, 0:50 h | The clocks jump by 80 milliseconds. The device was silent there for 675 seconds. We corrected it. |
| sub-34 | F9 | device, 0:44 h | The clocks jump by 142 milliseconds. The sleep lab's recording paused there for 223 seconds. We corrected it. |
| sub-34 | F9 | device, 4:26 h | The clocks jump by 151 milliseconds. The sleep lab's recording paused there for 229 seconds. We corrected it. |
| sub-35 | F9 | device, 4:31 h | The clocks jump by 107 milliseconds. The sleep lab's recording paused there for 272 seconds. We corrected it. |
| sub-38 | F5 | HB_1 | The signal is about 0.535 microvolts large. Brain signals have about 10 to 100. It fits if all values are multiplied by 1000. |
| sub-38 | Q1 | PSG_F3 | Only 68% of the night has a good signal. The main reason: mains hum. |
| sub-38 | Q1 | HB_1 | Only 9% of the night has a good signal. The main reason: too weak. The longest bad part is from 0:37 h to 2:45 h. |
| sub-39 | F9 | device, 1:33 h | The clocks jump by 93 milliseconds. The sleep lab's recording paused there for 183 seconds. We corrected it. |
| sub-42 | F9 | device, 5:24 h | The clocks jump by 175 milliseconds. The sleep lab's recording paused there for 798 seconds. We corrected it. |
| sub-43 | F9 | device, 3:57 h | The clocks jump by 160 milliseconds. The sleep lab's recording paused there for 438 seconds. We corrected it. |
| sub-47 | F9 | device, 0:13 h | The clocks jump by 118 milliseconds. The sleep lab's recording paused there for 382 seconds. We corrected it. |
| sub-47 | Q1 | PSG_F3 | Only 39% of the night has a good signal. The main reason: mains hum. The longest bad part is from 4:07 h to 4:41 h. |
| sub-47 | Q1 | PSG_F4 | Only 46% of the night has a good signal. The main reason: mains hum. The longest bad part is from 2:37 h to 3:21 h. |
| sub-48 | F9 | device, 0:12 h | The clocks jump by 164 milliseconds. The sleep lab's recording paused there for 13 seconds. We corrected it. |
| sub-50 | F9 | device, 0:18 h | The clocks jump by 154 milliseconds. The sleep lab's recording paused there for 10 seconds. We corrected it. |
| sub-50 | F9 | device, 2:49 h | The clocks jump by 149 milliseconds. The sleep lab's recording paused there for 313 seconds. We corrected it. |
| sub-53 | F9 | device, 3:32 h | The clocks jump by 90 milliseconds. The sleep lab's recording paused there for 247 seconds. We corrected it. |
| sub-54 | F9 | device, 3:02 h | The clocks jump by 156 milliseconds. The sleep lab's recording paused there for 176 seconds. We corrected it. |
| sub-57 | Q1 | HB_1 | Only 27% of the night has a good signal. The main reason: silent. The longest bad part is from 5:17 h to 6:51 h. |
| sub-59 | F9 | device, 0:43 h | The clocks jump by 135 milliseconds. The sleep lab's recording paused there for 134 seconds. We corrected it. |
| sub-61 | F5 | HB_1 | The signal is about 0.359 microvolts large. Brain signals have about 10 to 100. It fits if all values are multiplied by 1000. |
| sub-61 | Q1 | HB_1 | Only 5% of the night has a good signal. The main reason: too weak. The longest bad part is from 2:38 h to 4:43 h. |
| sub-63 | F9 | device, 0:51 h | The clocks jump by 117 milliseconds. The sleep lab's recording paused there for 102 seconds. We corrected it. |
| sub-64 | F9 | device, 4:40 h | The clocks jump by 124 milliseconds. The sleep lab's recording paused there for 130 seconds. We corrected it. |
| sub-65 | F5 | HB_1 | The signal is about 0.43 microvolts large. Brain signals have about 10 to 100. It fits if all values are multiplied by 1000. |
| sub-65 | Q1 | HB_1 | Only 29% of the night has a good signal. The main reason: too weak. The longest bad part is from 1:06 h to 2:51 h. |
| sub-66 | F9 | device, 7:18 h | The clocks jump by 196 milliseconds. The sleep lab's recording paused there for 123 seconds. We corrected it. |
| sub-67 | F5 | HB_2 | The signal is about 0.546 microvolts large. Brain signals have about 10 to 100. It fits if all values are multiplied by 1000. |
| sub-67 | Q1 | HB_2 | Only 5% of the night has a good signal. The main reason: too weak. The longest bad part is from 0:25 h to 7:42 h. |
| sub-68 | F9 | device, 6:08 h | The clocks jump by 191 milliseconds. The sleep lab's recording paused there for 202 seconds. We corrected it. |
| sub-73 | F9 | device, 3:29 h | The clocks jump by 101 milliseconds. The sleep lab's recording paused there for 144 seconds. We corrected it. |
| sub-75 | F5 | HB_1 | The signal is about 0.617 microvolts large. Brain signals have about 10 to 100. It fits if all values are multiplied by 1000. |
| sub-75 | Q1 | HB_1 | Only 34% of the night has a good signal. The main reason: too weak. The longest bad part is from 3:16 h to 5:36 h. |
| sub-87 | Q1 | HB_1 | Only 67% of the night has a good signal. The main reason: too weak. The longest bad part is from 6:32 h to 7:58 h. |
| sub-87 | Q1 | HB_2 | Only 59% of the night has a good signal. The main reason: too weak. The longest bad part is from 5:21 h to 6:32 h. |
| sub-90 | F9 | device, 4:20 h | The clocks jump by 136 milliseconds. The sleep lab's recording paused there for 152 seconds. We corrected it. |
| sub-94 | F7 | both | Left and right look exchanged: each headband channel fits the other side of the head better. The sleep lab's other electrodes (PSG_C3 and PSG_C4) say that the mistake is in the recording of the sleep lab. |
| sub-99 | F9 | device, 5:53 h | The clocks jump by 91 milliseconds. The sleep lab's recording paused there for 236 seconds. We corrected it. |
| sub-99 | Q1 | PSG_F4 | Only 32% of the night has a good signal. The main reason: mains hum. The longest bad part is from 4:15 h to 6:13 h. |
| sub-121 | S4 | scores | The scores do not follow the changes of the brain signals. They may belong to another night. |

</details>

## Q6. Does the headband alone know when its signal is bad?

Of 10,399 bad epochs (the sleep lab sees another signal), 72.4% are found (58.2% to 83.8%). Of 152,362 good epochs, 0.63% are called bad (0.34% to 1.05%). Without the silent epochs, which are easy, 54% of the bad ones are found.

## Q7. Does it matter for somebody who uses the data?

![Similarity before and after](figures/use.png)

Similarity of headband and sleep lab at the same moment of the files, medians over 93 nights:

| band | as published | repaired | gain, 95 % interval | epochs above 0.5, before and after |
|---|---|---|---|---|
| spindle band | -0.01 | 0.85 | 0.80 to 0.88 | 31% and 97% |
| slow waves | 0.77 | 0.84 | 0.06 to 0.08 | 87% and 93% |
| 0.5 to 30 Hz | 0.58 | 0.84 | 0.20 to 0.26 | 64% and 94% |

A linear model that predicts the sleep lab's F3 and F4 from the headband explains 54.5% of the signal of an unseen person if it was trained on the published files, and 65.7% if it was trained on the repaired files (gain 9.5 points, 8.3 to 10.3; better in 92 of 93 nights). Both were tested on repaired nights.

## Q8. How should a budget for scoring be spent?

![Agreement against cost](figures/budget.png)

55 nights with five experts each. Quality is the agreement with an expert whose scores were not used.

| way of scoring | scored epochs per epoch | kappa | 95 % interval |
|---|---|---|---|
| computer alone | 0.00 | 0.714 | 0.684 to 0.742 |
| one expert | 1.00 | 0.665 | 0.635 to 0.694 |
| one expert, second look at random epochs | 1.24 | 0.673 | 0.644 to 0.702 |
| one expert, second look where the computer disagrees | 1.19 | 0.723 | 0.696 to 0.748 |
| two experts, a third decides | 2.22 | 0.701 | 0.670 to 0.730 |
| three experts | 3.00 | 0.701 | 0.670 to 0.730 |

Differences in kappa, second look where the computer disagrees minus the other way:

- against one: +0.057 (+0.052 to +0.063)
- against random places: +0.049 (+0.045 to +0.054)
- against two and a third: +0.022 (+0.016 to +0.028)
- against three: +0.022 (+0.016 to +0.028)

Keep in mind: the computer program (SimpleSleepNet) learned from other nights of the same five experts, so it knows what they agree on, and it was made for these recordings. This is also why it agrees better with an unseen expert than a single expert does. With new experts or a new device it will disagree more often, and the second look will cost more.

## Q9. Odd score files

Files that were moved by 2 to 40 epochs: found with the exact number of epochs in 50 of 52 (96%), noticed in 52. Files of another night: found in 51 of 52 (98%).

Of the 275 untouched files, 11 do not fit the other four:

| night | file | kappa with the others | what it looks like |
|---|---|---|---|
| 18482adf | expert 3 | 0.38 | does not fit |
| 4b72b905 | expert 3 | 0.39 | does not fit |
| 4b72b905 | expert 4 | 0.38 | does not fit |
| 4b72b905 | expert 5 | 0.39 | does not fit |
| 90aef91a | expert 1 | 0.30 | does not fit |
| a79d1f0e | expert 2 | 0.33 | does not fit |
| a79d1f0e | expert 5 | 0.38 | does not fit |
| c11c730f | expert 1 | 0.36 | does not fit |
| cebd3520 | expert 1 | 0.39 | does not fit |
| cebd3520 | expert 2 | 0.33 | does not fit |
| cebd3520 | expert 4 | 0.26 | does not fit |

## Q10. Example of a device validation

See [VALIDATION.md](VALIDATION.md).
