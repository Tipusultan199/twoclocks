"""The checks of docs/TRANSFER_SPEC.md: quiet for a good night, and loud for every mistake."""

import numpy as np
import pytest

from twoclocks import delivery, edf, faults


def checks(findings):
    return {f.check for f in findings}


def test_a_good_night_has_no_message(good, other):
    assert delivery.inspect(good) == [] and delivery.inspect(other) == []


@pytest.mark.parametrize("name", list(faults.FAULTS))
def test_every_mistake_is_found(good, other, name):
    check, build = faults.FAULTS[name]
    found = delivery.inspect(build(good, np.random.default_rng(11), other))
    assert check in checks(found), [f.what for f in found]
    for f in found:
        assert f.level in delivery.LEVELS and f.what[-1] in ".?"
        assert f.level == "fixed" or f.do, "a message that is not solved must say what to do"


def test_a_mistake_does_not_change_the_night_itself(good, other):
    before = good.copy()
    for _, build in faults.FAULTS.values():
        build(good, np.random.default_rng(1), other)
    assert before.stages is good.stages and before.channels is good.channels and delivery.inspect(good) == []


@pytest.mark.parametrize("late,word", [(6, "too late"), (-6, "too early")])
def test_the_direction_of_late_scores_is_right(good, late, word):
    y = good.stages
    n = good.copy(stages=["0"] * late + y[:-late] if late > 0 else y[-late:] + ["0"] * -late)
    (f,) = delivery.inspect(n)
    assert f.check == "S3" and "6 epochs (3.0 minutes) " + word in f.what


def test_a_message_never_repeats_a_name(good):
    n = good.copy(patient={"device": "MCH-1 F 02-MAR-1971 Doe_Jane"})
    (f,) = delivery.inspect(n)
    assert f.check == "F2" and not {"doe", "jane", "1971"} & set(f.what.lower().replace(".", " ").split())


def test_the_name_of_the_channel_that_was_probably_meant(good):
    labels = {**good.labels, "device": ["HB-1", "HB_2"]}
    parts = {**good.channels, "device": {"HB_2": good.channels["device"]["HB_2"]}}
    found = delivery.inspect(good.copy(labels=labels, channels=parts))
    assert "Is it the one called HB-1?" in found[0].what


def test_one_electrode_without_contact_is_not_a_wrong_unit(good):
    def weak(c):
        noise = np.random.default_rng(0).normal(0, 0.4, len(c.data)).astype(np.float32)
        return edf.Channel(noise, c.rate, c.unit, c.limits)

    found = delivery.inspect(faults.with_device(good, weak, "HB_2").copy(map=good.map, cross=good.cross))
    assert "F5" not in checks(found) and any(
        f.check == "Q1" and f.where == "HB_2" and "too weak" in f.what for f in found
    ), found


def test_missing_files(tmp_path, spec):
    found = delivery.inspect(delivery.read_night(tmp_path, "night-77", spec))
    expected = [("F1", "reference"), ("F1", "device"), ("S1", "scores"), ("P1", "people")]
    assert [(f.check, f.where) for f in found] == expected


def test_which_device_has_the_sides_exchanged(good):
    def swap(parts, a, b):
        return {**parts, a: parts[b], b: parts[a]}

    band = good.copy(
        channels={**good.channels, "device": swap(good.channels["device"], "HB_1", "HB_2")},
        words=swap(good.words, "HB_1", "HB_2"),
    )
    lab = good.copy(
        channels={**good.channels, "reference": swap(good.channels["reference"], "PSG_F3", "PSG_F4")},
        words=swap(good.words, "PSG_F3", "PSG_F4"),
    )
    assert "recording of the headband" in delivery.inspect(band)[0].what
    assert "recording of the sleep lab" in delivery.inspect(lab)[0].what


def test_what_was_measured_is_forgotten_only_where_it_changed(good):
    assert good.copy(stages=["0"]).fit is None and good.copy(stages=["0"]).map is good.map
    new = good.copy(channels={**good.channels, "device": dict(good.channels["device"])})
    assert new.map is None and new.cross is None and new.signs is good.signs
    assert good.copy(channels={**good.channels, "reference": dict(good.channels["reference"])}).signs is None


def test_the_document_names_every_check(spec):
    text = delivery.describe(spec)
    for number, (level, sentence, _) in delivery.CHECKS.items():
        assert f"| {number} | {sentence} | {level} |" in text
    for name, (check, _) in faults.FAULTS.items():
        assert check in delivery.CHECKS, name
