# Sheet music to MIDI converter: design

Approved: 21 December 2026

## Goal

`convert.py` turns a printed sheet-music PDF (Portable Document Format) into a MIDI (Musical Instrument Digital Interface) file. It also keeps the MusicXML in between, so recognition mistakes can be fixed when needed.

| Command | Result |
|---|---|
| `python convert.py "Song.pdf"` | Reads the score with Audiveris and saves `output\Song\Song.mxl` and `output\Song\Song.mid` |
| `python convert.py "output\Song\Song.mxl"` | Skips recognition and rebuilds the `.mid` from a corrected MusicXML file |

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
| 4. Report | Print pages, parts, bars, notes, tempo and key | Python |

## Rules

- Re-running on a PDF never overwrites an existing `.mxl` unless `--force` is given, so corrections are kept.
- The Audiveris path defaults as above and can be overridden.
- The script gives clear errors for: Audiveris not found, Audiveris produced no output, and Audiveris timing out.
- Python packages live in a virtual environment (`.venv`).
- Score PDFs and outputs are kept out of Git, because they are third-party copyright.
- Test score: "The Temple of Time [Remembrance]" (D major, 4/4, crotchet = 100, 2 pages). Automated checks cover key, tempo, time signature and a valid MIDI file.

## Early risks to check

| Risk | Check |
|---|---|
| PDF input in Audiveris batch mode isn't confirmed by its docs | Test it first. Fallback: convert the pages to images. |
| Python 3.14 is very new | Confirm music21 installs and runs |
| Detail lost on the way to MIDI (dynamics, grace notes) | Compare the output with the test score |

## Out of scope (for now)

- Web page (phase 2)
- Handwritten scores and phone photos
- Training our own recognition model
