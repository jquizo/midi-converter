"""Run Audiveris (the optical music recognition engine) in batch mode.

Audiveris reads a PDF and exports MusicXML (.mxl). A score with several
movements is exported as one file per movement: "<name>.mvt1.mxl", ...
"""

from __future__ import annotations

import os
import re
import shutil
import subprocess
from pathlib import Path

DEFAULT_AUDIVERIS = Path(r"C:\Program Files\Audiveris\Audiveris.exe")
ENV_VAR = "AUDIVERIS_PATH"
DEFAULT_TIMEOUT = 15 * 60  # seconds; a 2-page piano score takes about 70 s
CONSOLE_LOG = "audiveris-console.txt"


class AudiverisError(Exception):
    """Audiveris ran but did not produce usable output."""


class AudiverisNotFoundError(AudiverisError):
    """Audiveris.exe could not be found."""


def find_audiveris(explicit: Path | None = None) -> Path:
    """Locate Audiveris.exe: the given path, else AUDIVERIS_PATH, else the default install."""
    if explicit is not None:
        candidate, how = Path(explicit), "the path given"
    elif os.environ.get(ENV_VAR):
        candidate, how = Path(os.environ[ENV_VAR]), f"the {ENV_VAR} setting"
    else:
        candidate, how = DEFAULT_AUDIVERIS, "the default install location"
    if not candidate.is_file():
        raise AudiverisNotFoundError(
            f"Audiveris not found at {candidate} ({how}). "
            f"Install it, or point to it with --audiveris or the {ENV_VAR} environment variable."
        )
    return candidate


def natural_key(path: Path) -> list:
    """Sort "mvt2" before "mvt10"."""
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", path.name)]


def run_audiveris(
    pdf: Path,
    work_dir: Path,
    *,
    exe: Path,
    timeout: int = DEFAULT_TIMEOUT,
) -> list[Path]:
    """Recognise `pdf` into `work_dir` and return the exported .mxl file(s).

    `work_dir` is emptied first, so old results can't be mistaken for new ones.
    Audiveris' console output is saved there as audiveris-console.txt.
    """
    pdf, work_dir = Path(pdf), Path(work_dir)
    if not pdf.is_file():
        raise FileNotFoundError(f"File not found: {pdf}")

    if work_dir.exists():
        shutil.rmtree(work_dir)
    work_dir.mkdir(parents=True)

    cmd = [str(exe), "-batch", "-transcribe", "-export", "-output", str(work_dir), "--", str(pdf)]
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout
        )
    except subprocess.TimeoutExpired as exc:
        raise AudiverisError(
            f"Audiveris took longer than {timeout / 60:g} minutes on {pdf.name} and was stopped."
        ) from exc

    log = work_dir / CONSOLE_LOG
    log.write_text(f"{result.stdout or ''}\n--- stderr ---\n{result.stderr or ''}", encoding="utf-8")

    if result.returncode != 0:
        raise AudiverisError(
            f"Audiveris failed on {pdf.name} (exit code {result.returncode}). See {log}"
        )

    outputs = sorted(work_dir.glob("*.mxl"), key=natural_key)
    if not outputs:
        raise AudiverisError(
            f"Audiveris finished but produced no MusicXML for {pdf.name}. "
            f"The PDF may not contain recognisable sheet music. See {log}"
        )
    return outputs
