# What to send us: Paired nights, sleep lab (PSG) and EEG headband

<!-- Written by `twoclocks docs`. Please change specs/ or the checks, not this file. -->

Version 1. Every night is recorded by two devices at the same time, and the sleep lab's recording is scored by experts.

## The files of one night

| what | file name |
|---|---|
| recording of the sleep lab (EDF) | `NIGHT/eeg/NIGHT_task-Sleep_acq-psg_eeg.edf` |
| recording of the headband (EDF) | `NIGHT/eeg/NIGHT_task-Sleep_acq-headband_eeg.edf` |
| sleep stages from the expert (table with tabs) | `NIGHT/eeg/NIGHT_task-Sleep_acq-psg_events.tsv` |
| list of people (one table for the whole study) | `participants.tsv` |

`NIGHT` is the code of the night. Please never write a name or a birth date into a file or a file name.

## Channels

| device | samples per second | must be there | welcome |
|---|---|---|---|
| Micromed PSG, electrodes placed by a technician | 256 | PSG_F3, PSG_F4, PSG_EOG or PSG_EOGL, PSG_EMG | PSG_C3, PSG_C4, PSG_O1, PSG_O2, PSG_EOGR, PSG_THER, PSG_CAN, PSG_THOR, PSG_ABD, PSG_PULSE, PSG_BEAT, PSG_SPO2 |
| Bitbrain EEG headband, put on by the sleeper | 256 | HB_1, HB_2 | HB_IMU_1, HB_IMU_2, HB_IMU_3, HB_IMU_4, HB_IMU_5, HB_IMU_6, HB_PULSE |

These electrodes sit next to each other, so we compare them: PSG_F3 with HB_1, PSG_F4 with HB_2.

## Sleep stages

One row for every 30 seconds, in the column `stage_hum`: 0 = W, 1 = N1, 2 = N2, 3 = N3, 4 = REM, 8 = PSG disconnected.

## List of people

One row per night: `participant_id`, age (18 to 90 years) and sex (F, M).

## What we check when a night arrives

You get an answer within minutes, while the person and the device are still there. There are three kinds of answers:

- **stop**: The night cannot be used before the site has corrected it.
- **ask**: The night can be used in part, or after an answer of the site.
- **fixed**: Corrected automatically; the correction is stored with the night.

| check | what must be true | if not |
|---|---|---|
| F1 | Both recordings are there and complete: the file is as long as its header says. | stop |
| F2 | The file header holds no name and no birth date, only the code of the night. | stop |
| F3 | All needed channels are there, with the agreed names. | stop |
| F4 | The sampling rate is the agreed one, and it is also true: it was compared with the other device. | fixed |
| F5 | The signals have the size of brain signals, so the unit in the header is right. | ask |
| F6 | Both devices recorded the same person in the same night. | stop |
| F7 | Left is left and right is right on both devices. | ask |
| F8 | No channel is upside down. | fixed |
| F9 | The clocks of both devices agree during the whole night. Drift and jumps are measured and removed. | fixed |
| F10 | The start times in both files are right: their difference is the one that the signals show. | ask |
| F11 | This recording was not delivered before under another name. | stop |
| F12 | The night is long enough. | ask |
| S1 | The scores cover the whole recording of the sleep lab. | ask |
| S2 | Only the agreed codes are used for the sleep stages. | stop |
| S3 | The scores start at the same moment as the recording. | ask |
| S4 | The scores follow the brain signals of this night. | ask |
| Q1 | Every channel of a pair has a good signal for most of the night. | ask |
| P1 | The sleeper is in the list of people, with a possible age and sex. | ask |

## Limits

- A night has at least 4 hours.
- Each compared channel has a good signal for at least 70% of the night.
- Start times in the files are right to 60 seconds.
- Scores start at the right epoch; from 2 epochs on we ask.
- If 60 seconds or more are missing inside a recording, we ask what happened.

## What a good signal is

For every 30 seconds each channel gets one word, from its own signal:

| word | meaning | what helps |
|---|---|---|
| silent | the signal does not change at all | Please check the battery, the radio connection and the plugs. |
| clipped | the signal hits the end of the device's range | Please check whether the electrode sits firmly. |
| too weak | smaller than any brain signal | Please check whether the electrode touches the skin. |
| too strong | larger than any brain signal | Please check whether the electrode sits firmly. |
| mains hum | strong hum from the electric power line | Please check the ground electrode, and keep chargers and cables away from the bed. |
| noisy | fast noise, mostly from muscles or a loose contact | Please check the contact of the electrode; a tense forehead can also be the reason. |
