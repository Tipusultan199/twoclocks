# Reads a data set that TwoClocks wrote with the original package of the Onda format.
# Run by .github/workflows/onda.yml:  julia tests/onda.jl demo/curated

using Arrow, Onda, Statistics, Tables, Test, TimeSpans, UUIDs

const NIGHTS = UUID("6f0b1c0e-7a52-4c39-9d3e-2f1f5f0a7c11")  # the same as SPACE in src/twoclocks/onda.py
folder = ARGS[1]
signals = Onda.validate_signals(Arrow.Table(joinpath(folder, "onda.signals.arrow")))
notes = Onda.validate_annotations(Arrow.Table(joinpath(folder, "onda.annotations.arrow")))

function signal(night, device)
    id = uuid5(NIGHTS, night)
    row = only(r for r in Tables.rows(signals) if r.recording == id && r.sensor_label == device)
    return Onda.load(joinpath(folder, row.file_path), row.file_format, SamplesInfoV2(row))
end

@testset "a data set of TwoClocks in Julia" begin
    @test length(unique(signals.recording)) == 8  # twelve nights were delivered, four were stopped
    @testset "$night" for night in ("night-03", "night-06")  # a clock jump, and a wrong sampling rate
        lab, band = signal(night, "reference"), signal(night, "device")
        @test TimeSpans.duration(lab) == TimeSpans.duration(band)
        a, b = vec(lab["psg_f3", :].data), vec(band["hb_1", :].data)
        for part in Iterators.partition(eachindex(a), cld(length(a), 6))  # one clock from the first to the last minute
            seen = [i for i in part if abs(b[i]) > 0 && b[i] > -3276]
            @test cor(a[seen], b[seen]) > 0.97
        end
    end
    jumps = [n for n in Tables.rows(notes) if n.kind == "clock jump"]
    @test [n.recording for n in jumps] == [uuid5(NIGHTS, "night-03")]
    stages = [n.value for n in Tables.rows(notes) if n.kind == "sleep stage" && n.recording == uuid5(NIGHTS, "night-01")]
    @test length(stages) == 240 && issubset(stages, ["W", "N1", "N2", "N3", "REM"])
end
