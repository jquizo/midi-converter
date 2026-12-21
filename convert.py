"""Convert sheet music to MIDI.

    python convert.py "Song.pdf" [--tempo 100] [--force]
    python convert.py "output\\Song\\Song.mxl"     (after fixing it in MuseScore)

Run `python convert.py --help` for all options.
"""

import sys

from sheet2midi.cli import main

if __name__ == "__main__":
    sys.exit(main())
