"""Tiny made-up scores for tests (no copyright issues)."""

from pathlib import Path

from music21 import key, meter, note, stream, tempo


def _part(pitches: list[str], bpm: float | None = None, bars: int = 1) -> stream.Part:
    part = stream.Part()
    for number in range(1, bars + 1):
        measure = stream.Measure(number=number)
        if number == 1:
            measure.append(key.KeySignature(2))
            measure.append(meter.TimeSignature("4/4"))
            if bpm is not None:
                measure.insert(0, tempo.MetronomeMark(number=bpm))
        for p in pitches:
            measure.append(note.Note(p, quarterLength=1))
        part.append(measure)
    return part


def make_musicxml(
    folder: Path,
    bpm: float | None = None,
    two_staves: bool = False,
    name: str = "tiny.musicxml",
    overfull_bar: int | None = None,
    bars: int = 1,
) -> Path:
    """Write a small D major score and return its path.

    Use a name ending in .mxl for compressed MusicXML (what Audiveris exports).
    `overfull_bar` (1-based) gets an extra crotchet, like an OMR rhythm mistake.
    """
    score = stream.Score()
    upper = _part(["D5", "F#5", "A5", "D6"], bpm, bars)
    if overfull_bar is not None:
        upper.getElementsByClass(stream.Measure)[overfull_bar - 1].append(note.Note("E5"))
    score.insert(0, upper)
    if two_staves:
        score.insert(0, _part(["D3", "A3", "D3", "A3"], bars=bars))
    path = Path(folder) / name
    path.parent.mkdir(parents=True, exist_ok=True)
    score.write("mxl" if path.suffix == ".mxl" else "musicxml", fp=str(path))
    return path
