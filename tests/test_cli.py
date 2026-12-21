"""Tests for the convert.py command line (Audiveris is faked)."""

from pathlib import Path

import pytest

from scores import make_musicxml
from sheet2midi import cli
from sheet2midi.omr import AudiverisError


@pytest.fixture
def fake_audiveris(monkeypatch, tmp_path):
    """Fake Audiveris: records calls and 'exports' tiny .mxl files."""
    calls = []
    state = {"movements": 1, "error": None}

    def fake_find(explicit=None):
        return Path("Audiveris.exe")

    def fake_run(pdf, work_dir, *, exe):
        calls.append(Path(pdf))
        if state["error"]:
            raise AudiverisError(state["error"])
        work_dir = Path(work_dir)
        if state["movements"] == 1:
            return [make_musicxml(work_dir, name=f"{Path(pdf).stem}.mxl", bars=2)]
        return [
            make_musicxml(work_dir, name=f"{Path(pdf).stem}.mvt{i}.mxl")
            for i in range(1, state["movements"] + 1)
        ]

    monkeypatch.setattr(cli, "find_audiveris", fake_find)
    monkeypatch.setattr(cli, "run_audiveris", fake_run)
    return calls, state


@pytest.fixture
def pdf(tmp_path) -> Path:
    p = tmp_path / "My Song.pdf"
    p.write_bytes(b"%PDF-1.4")
    return p


def run(*args) -> int:
    return cli.main([str(a) for a in args])


# --- MusicXML input ----------------------------------------------------------

def test_musicxml_input_writes_midi_alongside(tmp_path, capsys):
    mxl = make_musicxml(tmp_path, name="Fixed.mxl")
    assert run(mxl) == 0
    assert (tmp_path / "Fixed.mid").is_file()
    out = capsys.readouterr().out
    assert "Tempo: 120 (default" in out
    assert "--tempo" in out  # warning suggests the option


def test_tempo_option_is_used_and_reported(tmp_path, capsys):
    mxl = make_musicxml(tmp_path, name="Fixed.musicxml", bpm=80)
    assert run(mxl, "--tempo", 100) == 0
    assert "Tempo: 100 (from --tempo)" in capsys.readouterr().out


def test_score_tempo_reported(tmp_path, capsys):
    assert run(make_musicxml(tmp_path, bpm=90)) == 0
    assert "Tempo: 90 (from the score)" in capsys.readouterr().out


@pytest.mark.parametrize("bad", ["0", "-5", "fast"])
def test_bad_tempo_is_rejected(tmp_path, bad):
    with pytest.raises(SystemExit) as exc:
        run(make_musicxml(tmp_path), "--tempo", bad)
    assert exc.value.code == 2


def test_bars_to_check_are_reported(tmp_path, capsys):
    run(make_musicxml(tmp_path, bars=4, overfull_bar=2))
    assert "Bars to check: 2" in capsys.readouterr().out


# --- PDF input -----------------------------------------------------------------

def test_pdf_input_makes_mxl_and_midi_in_output_folder(tmp_path, pdf, fake_audiveris):
    calls, _ = fake_audiveris
    out_root = tmp_path / "output"
    assert run(pdf, "--output", out_root) == 0
    song = out_root / "My Song"
    assert (song / "My Song.mxl").is_file()
    assert (song / "My Song.mid").is_file()
    assert calls == [pdf]


def test_existing_mxl_is_reused_not_overwritten(tmp_path, pdf, fake_audiveris, capsys):
    calls, _ = fake_audiveris
    out_root = tmp_path / "output"
    corrected = make_musicxml(out_root / "My Song", name="My Song.mxl", bars=3)
    before = corrected.read_bytes()
    assert run(pdf, "--output", out_root) == 0
    assert calls == []  # Audiveris not run
    assert corrected.read_bytes() == before
    assert "--force" in capsys.readouterr().out


def test_force_rereads_the_pdf(tmp_path, pdf, fake_audiveris):
    calls, _ = fake_audiveris
    out_root = tmp_path / "output"
    make_musicxml(out_root / "My Song", name="My Song.mxl", bars=3)
    assert run(pdf, "--output", out_root, "--force") == 0
    assert calls == [pdf]


def test_each_movement_gets_its_own_midi(tmp_path, pdf, fake_audiveris):
    _, state = fake_audiveris
    state["movements"] = 2
    out_root = tmp_path / "output"
    assert run(pdf, "--output", out_root) == 0
    song = out_root / "My Song"
    assert (song / "My Song.mvt1.mid").is_file()
    assert (song / "My Song.mvt2.mid").is_file()


def test_audiveris_error_is_reported(tmp_path, pdf, fake_audiveris, capsys):
    _, state = fake_audiveris
    state["error"] = "Audiveris took too long"
    assert run(pdf, "--output", tmp_path / "output") == 1
    assert "Audiveris took too long" in capsys.readouterr().err


# --- bad input -------------------------------------------------------------------

def test_missing_file_is_reported(tmp_path, capsys):
    assert run(tmp_path / "nope.pdf") == 1
    assert "not found" in capsys.readouterr().err.lower()


def test_unsupported_file_type_is_reported(tmp_path, capsys):
    txt = tmp_path / "notes.txt"
    txt.write_text("hello")
    assert run(txt) == 1
    assert "pdf" in capsys.readouterr().err.lower()
