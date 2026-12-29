# TwoClocks

**Two devices record the same night, each with its own clock. TwoClocks puts them on one clock, checks what a site delivers, and says when it cannot.**

[![tests](https://github.com/Tipusultan199/twoclocks/actions/workflows/tests.yml/badge.svg)](https://github.com/Tipusultan199/twoclocks/actions/workflows/tests.yml)
[![Onda in Julia](https://github.com/Tipusultan199/twoclocks/actions/workflows/onda.yml/badge.svg)](https://github.com/Tipusultan199/twoclocks/actions/workflows/onda.yml)

![One night of the public BOAS data, before and after](docs/figures/night.png)

To test a wearable EEG device, people sleep with two devices at once: the wearable and the recorder of a sleep lab. Experts score the lab's recording, and their labels are used for the wearable.
This works only if a second in one file is the same second in the other, and if every file is what its name says. Both go wrong without an error message. The algorithm just learns less, or the wrong thing.

TwoClocks is the step between the upload of a site and the data set of an algorithm team:

1. **Check** a delivery and tell the site in plain words what to do, while the person and the device are still there.
2. **Align** the recordings by their signals alone. Drift and sudden jumps of a clock are measured and removed. Recordings that do not belong together are refused.
3. **Organize the scoring**: hand out nights under random codes, check that the scores belong to this night and start at the right epoch, and see early which expert reads a stage differently.
4. **Store** everything in the open [Onda](https://github.com/beacon-biosignals/Onda.jl) format, with a record of where each night comes from, and show the state of the study on one page.

## Results

Questions, limits and success criteria were [fixed in a plan](docs/ANALYSIS_PLAN.md) before the test recordings were opened. **10 of 12 criteria were met.**
The two others: the headband alone notices 72 % of its bad signals (the goal was 80 %), and the example of a device validation fails for deep sleep (N3).
Two numbers had to be calculated again because of two mistakes in the evaluation; the plan shows [what was wrong, and both results](docs/ANALYSIS_PLAN.md#after-the-results-were-opened-two-mistakes-in-the-evaluation).

<!-- results: written by `twoclocks report` -->
| | the files as published, or the task | TwoClocks |
|---|---|---|
| Two recordings of the same night with the same start time | In a typical night (median), the clocks are up to **77 ms** apart for 95 % of the time. In 22 of 96 nights a clock jumps | **2.1 ms**, and 10 ms or better in 92 of 96 nights (one straight line: 68) |
| Clock errors that I built in | 132 breaks of 20 ms to 60 s, drift, wrong sampling rates | **128 of 132** breaks found, 2 false alarms in 95 nights |
| Recordings of different nights | 288 wrong pairs, 34 of them from the same person | **0** accepted |
| Four other devices, ECG instead of EEG | files without a common start time, some with a wrong sampling rate in the header | **27 of 27** aligned without help, at most 3.4 ms away from the authors' own alignment |
| Mistakes in deliveries | 21 kinds, from a broken upload to exchanged electrodes | each kind found in **97% to 100%** of the nights |
| Bad signals, judged by the headband alone | truth: does the sleep lab see the same signal? | **72%** found, 0.6% false alarms |
| Similarity of both devices in the band of sleep spindles | −0.01 in the published files | **0.85** after the repair |
| Money for expert scoring | two experts and a third: kappa 0.70 for 2.2 scored epochs per epoch | kappa **0.72** for **1.2**: a second expert only where a computer disagrees |
<!-- end of results -->

All numbers are in [docs/RESULTS.md](docs/RESULTS.md).

**A finding for everybody who uses these data:** the sleep lab's recordings have 28 pauses of more than a minute, and at every one of them the clock jumps by 81 to 305 milliseconds. The files show the pause, but not the jump.
More about this, about exchanged electrodes, and about messages that were wrong: [docs/FINDINGS.md](docs/FINDINGS.md). The corrections for all 128 nights are a small table: [corrections/](corrections/).

![What each method leaves](docs/figures/errors.png)

## What people get

The **site** gets a letter, night by night:

> **night-10: we have a question**
>
> The scores are 5 epochs (2.5 minutes) too late, compared with the brain signals. Please check at which moment the scoring was started. (S3)

The **study team** gets a page that opens in every browser, without a server. This is the public BOAS data; [docs/demo.html](docs/demo.html) is the same page with made-up nights, to download and try:

![Dashboard with the public BOAS nights](docs/figures/dashboard.png)

The **algorithm team** gets a folder with samples and two Arrow tables, which `Onda.jl` reads directly ([checked in Julia](tests/onda.jl) after every change).

## Try it

```bash
git clone https://github.com/Tipusultan199/twoclocks && cd twoclocks
pip install -e .
twoclocks demo
```

This writes twelve made-up nights, nine of them with a mistake that happens in real studies, checks them, and builds `demo/curated/dashboard.html`. It takes less than a minute and needs no download.
Two mistakes are corrected automatically, three lead to a question to the site, and four nights are stopped.

With your own two recordings (EDF), name one or more pairs of channels that see the same source:

```bash
twoclocks align lab.edf headband.edf --pair "F3" "HB_1" --pair "F4" "HB_2" --save headband_on_lab_clock.edf
```

For the night in the picture above, it prints:

```text
Same recording: 95 of 96 pieces of the device were found at matching places of the reference.
The device started 0.034 s before the reference.
The device's clock runs 3.7 ppm slow: 121 ms over the whole recording.
Jump at 7.31 h: -196 ms (the reference was silent for 123 s).
93% of the recording could be compared; single half-minute windows scatter by 0.5 ms.
```

Or in Python:

```python
from twoclocks import clock, edf

lab, band = edf.read("lab.edf", ["F3"]).channels["F3"], edf.read("headband.edf", ["HB_1"]).channels["HB_1"]
m = clock.align([(lab, band)])
if m.same:
    on_lab_clock = clock.repair(band, m, seconds=len(lab.data) / lab.rate)
```

<details><summary>More commands</summary>

| command | what it does |
|---|---|
| `twoclocks inspect data/boas --spec specs/boas.yaml --out curated` | checks delivered nights, writes the data set, letters, register and dashboard |
| `twoclocks tasks demo/site --spec demo/agreement.yaml --experts anna ben chris --out round-1` | a folder for every expert with coded files and empty tables; some nights are secretly scored twice |
| `twoclocks scorers round-1` | collects the answers and compares the experts ([example](docs/SCORING_REPORT.md)) |
| `twoclocks docs` | writes the [transfer specification](docs/TRANSFER_SPEC.md) from the agreement file and the checks |
| `twoclocks study`, `twoclocks report` | repeat the study and write its tables and figures |

The study needs [BOAS](https://openneuro.org/datasets/ds005555) (about 36 GB for the four files per night that are used), the [ECG recordings](https://physionet.org/content/simultaneous-measurements/1.0.2/) and the
[Dreem scores](https://github.com/Dreem-Organization/dreem-learning-evaluation) in `data/boas`, `data/five` and `data/dreem`.

</details>

## Documents

| | |
|---|---|
| [METHODS.md](docs/METHODS.md) | how it works, and the reason for each decision |
| [ANALYSIS_PLAN.md](docs/ANALYSIS_PLAN.md) → [RESULTS.md](docs/RESULTS.md) | ten questions with criteria, and the answers |
| [FINDINGS.md](docs/FINDINGS.md) | what the checks found in the public data, and where they were wrong |
| [TRANSFER_SPEC.md](docs/TRANSFER_SPEC.md) | what a site has to send; written from the same file that the checks read |
| [SCORING_GUIDE.md](docs/SCORING_GUIDE.md), [SCORING_REPORT.md](docs/SCORING_REPORT.md) | training text for experts with limits for acceptance, and a report on their agreement |
| [VALIDATION.md](docs/VALIDATION.md) | example of a device validation with criteria that were fixed first |
| [DATA_MANAGEMENT_PLAN.md](docs/DATA_MANAGEMENT_PLAN.md), [REQUIREMENTS.md](docs/REQUIREMENTS.md) | who does what, and requirement → risk → test → evidence |
| [corrections/](corrections/) | the clock corrections for all 128 BOAS nights as a table, ready to use |

## Limits

- It needs one pair of channels that see the same source, such as two forehead electrodes or two ECGs. It cannot compare an EEG with a motion sensor.
- It was tested on 96 nights of adults without severe illness and on the ECG of nine people. Seizures, strong medication or children may look different.
- All nights come from one study with one kind of headband. Other sites and devices make other mistakes.
- It is a research project, not a medical device. The documents show how it would fit into a quality system; nobody has audited them.

## Data and thanks

[BOAS](https://openneuro.org/datasets/ds005555) (López-Larraz et al., CC0), [simultaneous measurements](https://physionet.org/content/simultaneous-measurements/1.0.2/) (PhysioNet, CC BY 4.0) and the
[Dreem scores](https://github.com/Dreem-Organization/dreem-learning-evaluation) (MIT). This repository contains no recording. Without people who share their data openly, none of this could be tested.
The comparison method follows [Luna](https://zzz-luna.org/luna/vignettes/insert/), whose documentation describes the open problem better than I could.

MIT licence. To cite: [CITATION.cff](CITATION.cff).
