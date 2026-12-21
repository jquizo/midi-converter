"""MusicXML -> MIDI conversion, tempo handling and a short summary report."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from music21 import converter, key, meter, stream, tempo

DEFAULT_TEMPO = 120


@dataclass(frozen=True)
class TempoChoice:
    """The tempo written to the MIDI file and where it came from."""

    bpm: float
    source: str  # "option" (--tempo), "score" (recognised mark) or "default"


@dataclass(frozen=True)
class Summary:
    parts: int
    measures: int
    notes: int
    key: str
    time_signature: str
    tempo: TempoChoice
    bars_to_check: list[int]  # 1-based bar positions whose beats don't add up


def load_score(path: Path) -> stream.Score:
    """Read a MusicXML file (.mxl or .musicxml) into a music21 score."""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"File not found: {path}")
    score = converter.parse(str(path))
    if not isinstance(score, stream.Score):
        raise ValueError(f"Expected a single score in {path.name}, got {type(score).__name__}")
    return score


def _metronome_marks(score: stream.Score) -> list[tempo.MetronomeMark]:
    return list(score.recurse().getElementsByClass(tempo.MetronomeMark))


def _insert_start_tempo(score: stream.Score, bpm: float) -> None:
    first_part = score.parts[0]
    first_measure = first_part.getElementsByClass(stream.Measure).first()
    (first_measure or first_part).insert(0, tempo.MetronomeMark(number=bpm))


def apply_tempo(score: stream.Score, bpm: float | None) -> TempoChoice:
    """Decide the tempo and make sure the score carries it.

    --tempo always wins and replaces every tempo mark in the score.
    Otherwise the first recognised mark is kept; failing that, 120 is used.
    """
    if bpm is not None:
        if bpm <= 0:
            raise ValueError(f"Tempo must be above 0, got {bpm}")
        for mark in _metronome_marks(score):
            mark.activeSite.remove(mark)
        _insert_start_tempo(score, bpm)
        return TempoChoice(bpm, "option")

    marks = [m for m in _metronome_marks(score) if m.getQuarterBPM()]
    if marks:
        first = min(marks, key=lambda m: m.getOffsetInHierarchy(score))
        return TempoChoice(first.getQuarterBPM(), "score")

    _insert_start_tempo(score, DEFAULT_TEMPO)
    return TempoChoice(DEFAULT_TEMPO, "default")


def write_midi(score: stream.Score, out_path: Path) -> Path:
    """Write the score as a MIDI file (one track per staff) and return its path."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    score.write("midi", fp=str(out_path))
    return out_path


def _key_name(score: stream.Score) -> str:
    sig = score.recurse().getElementsByClass(key.KeySignature).first()
    if sig is None:
        return "not found"
    major, minor = sig.asKey("major"), sig.asKey("minor")
    return f"{major.tonic.name} major or {minor.tonic.name} minor"


def _bars_to_check(score: stream.Score) -> list[int]:
    """Bar positions (counted from 1) where any staff is longer or shorter than
    its time signature allows: the usual sign of an OMR rhythm mistake.
    A genuine pickup (short first or last bar) also shows up here."""
    flagged: set[int] = set()
    for part in score.parts:
        for position, measure in enumerate(part.getElementsByClass(stream.Measure), start=1):
            if abs(measure.duration.quarterLength - measure.barDuration.quarterLength) > 0.01:
                flagged.add(position)
    return sorted(flagged)


def summarise(score: stream.Score, tempo_choice: TempoChoice) -> Summary:
    """Collect the figures printed after a conversion, to help spot mistakes."""
    time_sig = score.recurse().getElementsByClass(meter.TimeSignature).first()
    return Summary(
        parts=len(score.parts),
        measures=max((len(p.getElementsByClass(stream.Measure)) for p in score.parts), default=0),
        notes=sum(len(n.pitches) for n in score.recurse().notes),
        key=_key_name(score),
        time_signature=time_sig.ratioString if time_sig else "not found",
        tempo=tempo_choice,
        bars_to_check=_bars_to_check(score),
    )
