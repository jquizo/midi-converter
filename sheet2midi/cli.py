"""Command line: python convert.py <file> [--tempo BPM] [--force] [--output FOLDER] [--audiveris PATH]"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from music21.exceptions21 import Music21Exception

from .midi import Summary, apply_tempo, load_score, summarise, write_midi
from .omr import AudiverisError, find_audiveris, natural_key, run_audiveris

MUSICXML_SUFFIXES = {".mxl", ".musicxml", ".xml"}
WORK_FOLDER = "audiveris"  # holds Audiveris' .omr project and logs, inside each song folder

TEMPO_SOURCES = {
    "option": "from --tempo",
    "score": "from the score",
    "default": "default",
}


def _tempo(text: str) -> float:
    try:
        value = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"must be a number, got '{text}'") from None
    if value <= 0:
        raise argparse.ArgumentTypeError(f"must be above 0, got {text}")
    return value


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="convert.py",
        description="Convert a sheet music PDF, or a corrected MusicXML file, to MIDI.",
    )
    parser.add_argument("input", type=Path, help="a .pdf, .mxl or .musicxml file")
    parser.add_argument("--tempo", type=_tempo, metavar="BPM",
                        help="crotchet beats per minute; overrides any tempo in the score")
    parser.add_argument("--force", action="store_true",
                        help="re-read the PDF even if its MusicXML already exists "
                             "(this overwrites any corrections you made)")
    parser.add_argument("--output", type=Path, default=Path("output"), metavar="FOLDER",
                        help="where results from a PDF go (default: output)")
    parser.add_argument("--audiveris", type=Path, metavar="PATH",
                        help="location of Audiveris.exe, if not the default install")
    return parser


def _recognise(pdf: Path, out_root: Path, force: bool, audiveris: Path | None) -> list[Path]:
    """Return the MusicXML file(s) for `pdf`, running Audiveris only when needed."""
    song_dir = out_root / pdf.stem
    existing = sorted(song_dir.glob("*.mxl"), key=natural_key)
    if existing and not force:
        print(f"Using the existing MusicXML in {song_dir}")
        print("  (add --force to re-read the PDF; this overwrites any corrections)")
        return existing

    exe = find_audiveris(audiveris)
    print(f'Reading "{pdf.name}" with Audiveris. This takes about a minute per 2 pages...')
    produced = run_audiveris(pdf, song_dir / WORK_FOLDER, exe=exe)

    for old in existing:  # --force: clear the previous results only once the new ones exist
        old.unlink()
    results = []
    for mxl in produced:
        target = song_dir / mxl.name
        mxl.replace(target)
        results.append(target)
    return results


def _report(mxl: Path, midi: Path, s: Summary) -> None:
    print(f"\nMusicXML: {mxl}")
    print(f"MIDI:     {midi}")
    print(f"  Parts: {s.parts} | Bars: {s.measures} | Notes: {s.notes}")
    print(f"  Key: {s.key} | Time: {s.time_signature}")
    print(f"  Tempo: {s.tempo.bpm:g} ({TEMPO_SOURCES[s.tempo.source]})")
    if s.bars_to_check:
        bars = ", ".join(str(b) for b in s.bars_to_check)
        print(f"  Bars to check: {bars}")
        print("    (their beats don't add up: listen to these first; a short first bar may be a genuine pickup)")
    if s.tempo.source == "default":
        print("Warning: no tempo found in the score, so 120 was used. Add --tempo BPM to change it.")


def _convert(mxl: Path, bpm: float | None) -> None:
    score = load_score(mxl)
    choice = apply_tempo(score, bpm)
    midi = write_midi(score, mxl.with_suffix(".mid"))
    _report(mxl, midi, summarise(score, choice))


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    source: Path = args.input
    try:
        if not source.is_file():
            raise FileNotFoundError(f"File not found: {source}")
        suffix = source.suffix.lower()
        if suffix == ".pdf":
            mxls = _recognise(source, args.output, args.force, args.audiveris)
        elif suffix in MUSICXML_SUFFIXES:
            mxls = [source]
        else:
            raise ValueError(f"Unsupported file type '{source.suffix}'. Use a .pdf, .mxl or .musicxml file.")

        for mxl in mxls:
            _convert(mxl, args.tempo)
    except (FileNotFoundError, ValueError, AudiverisError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    except Music21Exception as exc:
        print(f"Error: could not read the MusicXML: {exc}", file=sys.stderr)
        return 1

    if source.suffix.lower() == ".pdf":
        print("\nIf the MIDI sounds wrong, fix the .mxl in MuseScore Studio, save it, then run:")
        print(f'  python convert.py "{mxls[0]}"')
    return 0
