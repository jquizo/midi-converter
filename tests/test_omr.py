"""Tests for the Audiveris wrapper.

Unit tests fake the Audiveris process so they run in milliseconds.
The one real run is marked "slow" and only runs when SHEET2MIDI_TEST_PDF
points at a PDF (score PDFs are kept out of Git for copyright reasons):

    $env:SHEET2MIDI_TEST_PDF = "C:\\path\\to\\score.pdf"; pytest -m slow
"""

import os
import subprocess
from pathlib import Path

import pytest

from sheet2midi import omr
from sheet2midi.omr import (
    AudiverisError,
    AudiverisNotFoundError,
    find_audiveris,
    run_audiveris,
)


@pytest.fixture
def fake_exe(tmp_path) -> Path:
    exe = tmp_path / "Audiveris.exe"
    exe.write_bytes(b"")
    return exe


@pytest.fixture
def pdf(tmp_path) -> Path:
    p = tmp_path / "My Song.pdf"
    p.write_bytes(b"%PDF-1.4")
    return p


def fake_run(monkeypatch, *, returncode=0, outputs=("My Song.mxl",), timeout=False):
    """Replace subprocess.run with a fake Audiveris; return the list of calls."""
    calls = []

    def runner(cmd, **kwargs):
        calls.append((cmd, kwargs))
        if timeout:
            raise subprocess.TimeoutExpired(cmd, kwargs.get("timeout"))
        out_dir = Path(cmd[cmd.index("-output") + 1])
        for name in outputs:
            (out_dir / name).write_bytes(b"PK")
        return subprocess.CompletedProcess(cmd, returncode, stdout="INFO done", stderr="")

    monkeypatch.setattr(omr.subprocess, "run", runner)
    return calls


# --- finding Audiveris -------------------------------------------------------

def test_find_uses_explicit_path(fake_exe):
    assert find_audiveris(fake_exe) == fake_exe


def test_find_uses_env_var(monkeypatch, fake_exe):
    monkeypatch.setenv("AUDIVERIS_PATH", str(fake_exe))
    assert find_audiveris() == fake_exe


def test_find_falls_back_to_default(monkeypatch, fake_exe):
    monkeypatch.delenv("AUDIVERIS_PATH", raising=False)
    monkeypatch.setattr(omr, "DEFAULT_AUDIVERIS", fake_exe)
    assert find_audiveris() == fake_exe


def test_find_reports_missing_audiveris(monkeypatch, tmp_path):
    missing = tmp_path / "nowhere" / "Audiveris.exe"
    with pytest.raises(AudiverisNotFoundError, match="nowhere"):
        find_audiveris(missing)


# --- running Audiveris -------------------------------------------------------

def test_run_builds_batch_command(monkeypatch, fake_exe, pdf, tmp_path):
    calls = fake_run(monkeypatch)
    work = tmp_path / "work"
    run_audiveris(pdf, work, exe=fake_exe)
    cmd, kwargs = calls[0]
    assert cmd == [str(fake_exe), "-batch", "-transcribe", "-export",
                   "-output", str(work), "--", str(pdf)]
    assert kwargs["timeout"] == omr.DEFAULT_TIMEOUT


def test_run_returns_exported_musicxml(monkeypatch, fake_exe, pdf, tmp_path):
    fake_run(monkeypatch)
    result = run_audiveris(pdf, tmp_path / "work", exe=fake_exe)
    assert result == [tmp_path / "work" / "My Song.mxl"]


def test_run_returns_every_movement_in_order(monkeypatch, fake_exe, pdf, tmp_path):
    fake_run(monkeypatch, outputs=("My Song.mvt2.mxl", "My Song.mvt1.mxl"))
    result = run_audiveris(pdf, tmp_path / "work", exe=fake_exe)
    assert [p.name for p in result] == ["My Song.mvt1.mxl", "My Song.mvt2.mxl"]


def test_run_saves_console_output(monkeypatch, fake_exe, pdf, tmp_path):
    fake_run(monkeypatch)
    run_audiveris(pdf, tmp_path / "work", exe=fake_exe)
    assert "INFO done" in (tmp_path / "work" / omr.CONSOLE_LOG).read_text()


def test_run_clears_old_work_folder(monkeypatch, fake_exe, pdf, tmp_path):
    work = tmp_path / "work"
    work.mkdir()
    (work / "My Song.mvt9.mxl").write_bytes(b"old")
    fake_run(monkeypatch)
    assert [p.name for p in run_audiveris(pdf, work, exe=fake_exe)] == ["My Song.mxl"]


def test_run_reports_no_output(monkeypatch, fake_exe, pdf, tmp_path):
    fake_run(monkeypatch, outputs=())
    with pytest.raises(AudiverisError, match="no MusicXML"):
        run_audiveris(pdf, tmp_path / "work", exe=fake_exe)


def test_run_reports_failure_exit_code(monkeypatch, fake_exe, pdf, tmp_path):
    fake_run(monkeypatch, returncode=1, outputs=())
    with pytest.raises(AudiverisError, match="exit code 1"):
        run_audiveris(pdf, tmp_path / "work", exe=fake_exe)


def test_run_reports_timeout(monkeypatch, fake_exe, pdf, tmp_path):
    fake_run(monkeypatch, timeout=True)
    with pytest.raises(AudiverisError, match="minutes"):
        run_audiveris(pdf, tmp_path / "work", exe=fake_exe, timeout=120)


def test_run_reports_missing_pdf(fake_exe, tmp_path):
    with pytest.raises(FileNotFoundError):
        run_audiveris(tmp_path / "missing.pdf", tmp_path / "work", exe=fake_exe)


# --- real Audiveris (slow, opt-in) -------------------------------------------

@pytest.mark.slow
def test_real_audiveris_produces_musicxml(tmp_path):
    test_pdf = os.environ.get("SHEET2MIDI_TEST_PDF")
    if not test_pdf or not Path(test_pdf).is_file():
        pytest.skip("Set SHEET2MIDI_TEST_PDF to a score PDF to run this test")
    result = run_audiveris(Path(test_pdf), tmp_path / "work", exe=find_audiveris())
    assert result and all(p.suffix == ".mxl" and p.stat().st_size > 0 for p in result)
