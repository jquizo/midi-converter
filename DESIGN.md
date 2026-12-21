# Sheet music to MIDI converter: design

Approved: 21 December 2026

## Goal

`convert.py` turns a printed sheet-music PDF (Portable Document Format) into a MIDI (Musical Instrument Digital Interface) file. It also keeps the MusicXML in between, so recognition mistakes can be fixed when needed.

| Command | Result |
|---|---|
| `python convert.py "Song.pdf"` | Reads the score with Audiveris and saves `output\Song\Song.mxl` and `output\Song\Song.mid` |
| `python convert.py "output\Song\Song.mxl"` | Skips recognition and rebuilds the `.mid` from a corrected MusicXML file |
| `python convert.py "Song.pdf" --tempo 100` | Same as the first command, but sets the MIDI tempo to 100 crotchet beats per minute |

## Decisions

| Topic | Decision |
|---|---|
| Interface | Command-line script first. Local web page later (phase 2), reusing the same code. |
| Typical scores | Piano, multi-page, PDFs exported from notation software. Other instruments still work, with one MIDI track per part. |
| OMR (optical music recognition) engine | Audiveris 5.11 at `C:\Program Files\Audiveris\`, run in batch mode. It bundles its own Java. |
| Recognition mistakes | Optional review: the script always outputs `.mxl` and `.mid`. If the MIDI sounds wrong, fix the `.mxl` in MuseScore Studio and re-run the script on it. |

## Pipeline

| Stage | What happens | Tool |
|---|---|---|
| 1. Check input | Accept `.pdf`, `.mxl` or `.musicxml`. Give a clear error for a missing file or the wrong file type. | Python |
| 2. Recognise | Run Audiveris in batch mode to produce MusicXML. Skipped for MusicXML input. | Audiveris |
| 3. Convert | MusicXML to MIDI, keeping the tempo, the parts as tracks and dynamics where supported | music21 |
| 4. Report | Print parts, bars, notes, key, time signature and tempo (with its source), plus "Bars to check": bars whose beats don't add up, the usual sign of a recognition mistake | Python |

## Rules

- Tempo: `--tempo N` always wins. Without it, the script uses the score's tempo mark if one was recognised. Otherwise it uses 120 and prints a warning suggesting `--tempo`.
- Re-running on a PDF never overwrites an existing `.mxl` unless `--force` is given, so corrections are kept.
- The Audiveris path defaults as above and can be overridden.
- The script gives clear errors for: Audiveris not found, Audiveris produced no output, and Audiveris timing out.
- Python packages live in a virtual environment (`.venv`).
- Score PDFs and outputs are kept out of Git, because they are third-party copyright.
- Test score: "The Temple of Time [Remembrance]" (D major, 4/4, crotchet = 100, 2 pages). Automated checks cover key, tempo, time signature and a valid MIDI file.

## Early risks to check

| Risk | Check | Result (21 Dec 2026) |
|---|---|---|
| PDF input in Audiveris batch mode isn't confirmed by its docs | Test it first. Fallback: convert the pages to images. | ✅ Works. `Audiveris.exe -batch -transcribe -export -output <dir> -- <pdf>` took 70 seconds and produced `.mxl`, `.omr` and a log. |
| Python 3.14 is very new | Confirm music21 installs and runs | ✅ music21 10.5.2 round-trips MIDI correctly |
| Detail lost on the way to MIDI (dynamics, grace notes) | Compare the output with the test score | Partly checked. 56 bars, key, time signature and 23 dynamics recognised. The tempo mark was missed (hence `--tempo`). 14 bars have rhythm irregularities, and bar 1 was misread as a pickup bar, so numbering starts at 0. |

## Out of scope (for now)

- Web page (phase 2)
- Handwritten scores and phone photos
- Training our own recognition model
