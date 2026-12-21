"""Tests for MusicXML -> MIDI conversion, tempo handling and the summary."""

from pathlib import Path

import pytest
from music21 import converter, tempo

from scores import make_musicxml
from sheet2midi.midi import (
    DEFAULT_TEMPO,
    apply_tempo,
    load_score,
    summarise,
    write_midi,
)


def midi_tempos(path: Path) -> list[float]:
    back = converter.parse(str(path))
    return [m.number for m in back.recurse().getElementsByClass(tempo.MetronomeMark)]


# --- tempo -----------------------------------------------------------------

def test_tempo_option_overrides_score_tempo(tmp_path):
    score = load_score(make_musicxml(tmp_path, bpm=80))
    choice = apply_tempo(score, 100)
    assert (choice.bpm, choice.source) == (100, "option")
    out = write_midi(score, tmp_path / "out.mid")
    assert midi_tempos(out) == [100]


def test_score_tempo_used_when_no_option(tmp_path):
    score = load_score(make_musicxml(tmp_path, bpm=90))
    choice = apply_tempo(score, None)
    assert (choice.bpm, choice.source) == (90, "score")
    assert midi_tempos(write_midi(score, tmp_path / "out.mid")) == [90]


def test_default_tempo_when_score_has_none(tmp_path):
    score = load_score(make_musicxml(tmp_path))
    choice = apply_tempo(score, None)
    assert (choice.bpm, choice.source) == (DEFAULT_TEMPO, "default")
    assert midi_tempos(write_midi(score, tmp_path / "out.mid")) == [DEFAULT_TEMPO]


@pytest.mark.parametrize("bad", [0, -10])
def test_tempo_must_be_positive(tmp_path, bad):
    score = load_score(make_musicxml(tmp_path))
    with pytest.raises(ValueError):
        apply_tempo(score, bad)


# --- MIDI output -------------------------------------------------------------

def test_midi_keeps_notes(tmp_path):
    score = load_score(make_musicxml(tmp_path))
    apply_tempo(score, None)
    out = write_midi(score, tmp_path / "out.mid")
    back = converter.parse(str(out))
    assert [n.nameWithOctave for n in back.recurse().notes] == ["D5", "F#5", "A5", "D6"]


def test_each_staff_becomes_a_midi_track(tmp_path):
    score = load_score(make_musicxml(tmp_path, two_staves=True))
    apply_tempo(score, None)
    back = converter.parse(str(write_midi(score, tmp_path / "out.mid")))
    assert len(back.parts) == 2


def test_write_midi_creates_missing_folders(tmp_path):
    score = load_score(make_musicxml(tmp_path))
    out = write_midi(score, tmp_path / "new" / "folder" / "out.mid")
    assert out.exists() and out.stat().st_size > 0


# --- summary -----------------------------------------------------------------

def test_summary_reports_score_details(tmp_path):
    score = load_score(make_musicxml(tmp_path, two_staves=True))
    choice = apply_tempo(score, 100)
    s = summarise(score, choice)
    assert s.parts == 2
    assert s.measures == 1
    assert s.notes == 8
    assert s.key == "D major or B minor"
    assert s.time_signature == "4/4"
    assert s.tempo == choice
    assert s.bars_to_check == []


def test_summary_flags_bars_that_dont_add_up(tmp_path):
    score = load_score(make_musicxml(tmp_path, two_staves=True, bars=4, overfull_bar=3))
    s = summarise(score, apply_tempo(score, None))
    assert s.measures == 4
    assert s.bars_to_check == [3]


def test_load_score_reads_compressed_mxl(tmp_path):
    score = load_score(make_musicxml(tmp_path, name="tiny.mxl"))
    assert len(score.parts) == 1


def test_load_score_rejects_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_score(tmp_path / "nope.musicxml")
