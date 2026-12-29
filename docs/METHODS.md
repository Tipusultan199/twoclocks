# How TwoClocks works, and why it was built this way

## The problem

Every recorder has its own clock. A usual quartz clock is wrong by 5 to 50 parts per million, that is 0.15 to 1.5 seconds in a night of eight hours.
Devices also pause: a plug comes loose, a person walks to the bathroom, a radio connection breaks. After a pause the clock often continues at a wrong place.
So two files that start at the same time do not stay together. For sleep stages of 30 seconds this hardly matters. For everything that happens in
milliseconds it does: sleep spindles, eye movements, training a model on one device with the labels or signals of the other.

## The time map

A time map says for every moment of the device which moment of the reference belongs to it:
`reference time = device time + shift + drift × (time since the start of the piece)`. It is found in three steps ([clock.py](../src/twoclocks/clock.py)).

1. **Anchors.** Short pieces of the device's recording (30 seconds) are searched in the *whole* recording of the reference. No time stamp is used.
   If at least four pieces agree on one shift, both files show the same night. If not, TwoClocks tries other sampling rates (250 instead of 256, for example),
   and then it refuses: "not the same recording".
2. **Windows.** Every half minute is compared again near its anchors, to a fraction of a sample. All pairs of channels are combined; a pair counts more if it is more similar.
3. **Pieces.** The shifts of the whole night are described with as few straight lines as possible. Where two lines do not meet, the clock jumped.
   If a device was silent at this place, the jump belongs to the end of the silence. If not, its place is found sample by sample.

| decision | reason |
|---|---|
| Only 8 to 30 Hz is compared. | Slow waves pass the input filters of two devices with different delays. With them, the clock seems to move whenever a person falls into deep sleep. |
| Straight lines, not a flexible curve. | A quartz clock at constant temperature is a straight line. A flexible curve would follow the signal instead of the clock and hide the jumps. |
| One drift before and after a jump, unless the data clearly say otherwise. | It is still the same quartz. This makes the size of a jump exact, also when it happens early in the night. |
| Jumps below 10 ms are not reported (5 ms if a device was silent). | Brain waves travel across the head. Between two electrodes a few centimeters apart, the shift changes by 2 to 5 ms from sleep stage to sleep stage. Nobody can tell this from a clock. |
| Windows that fit better upside down are left out. | They come from another source at this moment, usually from an artifact. |
| Four agreeing anchors are needed. | In 96 wrong pairs of the design data, never more than two agreed. In right pairs at least 16 did. |

**What it cannot do.** It needs at least one pair of channels that see the same source, such as two forehead electrodes or two ECGs. It cannot compare an EEG with a motion sensor.
A constant difference of about a millisecond between two electrodes cannot be told from the clock. While one device is silent, nobody can say what its clock did; only the sum is known afterwards.

## The checks

[TRANSFER_SPEC.md](TRANSFER_SPEC.md) is what a site has to send. It is written by the program from the agreement file ([specs/boas.yaml](../specs/boas.yaml)) and from the checks
([delivery.py](../src/twoclocks/delivery.py)), so the text and the checks cannot drift apart. Some checks need the time map:

- **Left and right.** Each headband electrode should be more similar to the lab's electrode on the same side. If the crossed pairs fit better, somebody exchanged the electrodes.
  The lab's own neighbours (F3 with C3, F4 with C4) then show which of the two devices is wrong. TwoClocks asks; it never exchanges channels on its own.
- **Bad signal.** Six simple rules for every 30 seconds, from the signal of this channel alone, so a site can use them while the person is still there ([quality.py](../src/twoclocks/quality.py)).
  They do not notice everything: a loose reference electrode changes all channels of a device in the same way, and one channel alone looks fine ([FINDINGS.md](FINDINGS.md#bad-signals-that-the-headband-did-not-notice)).
- **Scores at the right place.** The power of the signals in five frequency bands changes with the sleep stage. The score file is moved step by step along the night.
  Only at the right place every short awakening fits, so only the right place gives a sharp peak ([scores.py](../src/twoclocks/scores.py)). This works without a trained model and for any coding of the stages.

A new check is one small function. Its first sentence appears in the transfer specification by itself, and its message in the letter to the site:

```python
@check("Q2", "ask")
def head_was_still(n: Night) -> Iterator[Finding]:
    """The sleeper did not move all night long."""
    if share_of_movement(n) > 0.5:
        yield Finding("Q2", "ask", "device", "The headband moved in more than half of the night.", "Please check the size of the headband.")
```

Another study with other devices needs another agreement file, not other code: channel names, rates, pairs, codes and limits are all in [specs/](../specs/boas.yaml).

## Scoring with a small budget

Experts disagree in about one of five epochs. The usual answer is three experts for everything. TwoClocks asks a second expert only where a computer program disagrees with the first.
The final stage always comes from a human: the second expert's stage is used only if the computer supports it, otherwise the first one stays.
In the study this was better than three experts for everything, at 40 % of the cost ([RESULTS.md](RESULTS.md#q8-how-should-a-budget-for-scoring-be-spent)). The program had learned from other nights of the same experts, so a new study has to check this first.

## How the numbers are made

- The questions, limits and criteria were fixed in [ANALYSIS_PLAN.md](ANALYSIS_PLAN.md) and committed before the test recordings were opened.
- People, not nights, are drawn for the confidence intervals, because two nights of one person are alike.
- A time map from the left side of the head is tested on the right side, and the other way round. So no window is used for both.
- Known errors are built into real recordings, not into simulated ones. Only the tests and the demo use made-up nights ([fake.py](../src/twoclocks/fake.py)).
- [results.json](results.json), the tables and the figures are written by one command from the stored answers. No result is typed by hand, and a test compares the documents with the file.

## The comparison with one straight line

[Luna](https://zzz-luna.org/luna/vignettes/insert/) is a widely used and very good toolbox for sleep data. Its command INSERT fits one straight line through windows of five minutes.
I wrote this method again from its source with the default settings ([baselines.py](../src/twoclocks/baselines.py)); it has more options than I tested.
As long as no clock jumps, one line is nearly as good as TwoClocks. Luna's documentation is open about the rest: the command corrects a start offset and a constant drift,
but not gaps or jumps. For them it advises to look at the plots, split the recording and correct the parts, "but not in a single, automated manner". This missing step is what TwoClocks adds,
together with the refusal of wrong pairs.
