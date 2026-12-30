from pathlib import Path

import pytest

from bugsplain import doctor
from bugsplain.cli import main

FIXTURES = Path(__file__).parent / "fixtures"


def test_trace_writes_into_a_folder_named_after_the_file(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    code = main(["trace", str(FIXTURES / "trap_water.cpp"), "--test", "[0,0,5,0,3]", "--expect", "3"])
    assert code == 0
    folder = tmp_path / ".bugsplain" / "trap_water"
    assert (folder / "trace.jsonl").exists() and (folder / ".gitignore").read_text() == "*\n"
    out = capsys.readouterr().out
    assert "expected 3" in out and "got 0" in out and ".bugsplain/trap_water/trace.jsonl" in out


def test_passing_test_is_reported_and_not_traced(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    main(["trace", str(FIXTURES / "correct.cpp"), "--test", "[1,2,3]", "--expect", "[1,3,2]"])
    assert "The test passes" in capsys.readouterr().out
    assert not (tmp_path / ".bugsplain" / "correct" / "trace.jsonl").exists()


def test_problems_are_one_message_without_a_stack_trace(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["trace", "missing.cpp", "--test", "1", "--expect", "1"]) == 2
    assert "No such file" in capsys.readouterr().err


def test_expected_output_is_required(capsys):
    with pytest.raises(SystemExit):
        main(["trace", "a.cpp", "--test", "1"])
    assert "--expect" in capsys.readouterr().err


@pytest.mark.parametrize("name", ["../x", "a/b", ".."])
def test_name_cannot_leave_the_output_folder(name, tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    source = str(FIXTURES / "trap_water.cpp")
    assert main(["run", source, "--test", "[1]", "--expect", "1", "--name", name]) == 2
    assert "--name" in capsys.readouterr().err
    assert list(tmp_path.iterdir()) == []


def test_doctor_says_how_to_fix_what_is_missing(tmp_path, monkeypatch, capsys):
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.setattr(doctor, "CACHE", tmp_path)
    monkeypatch.setattr(doctor, "FONT_FOLDERS", [tmp_path])
    assert main(["doctor"]) == 1
    out = capsys.readouterr().out
    for name in ("clang++", "ffmpeg", "text font", "code font", "voice model"):
        assert f"missing  {name}" in out
    assert "ok       Python" in out
    assert out.count("fix:") == 5


def test_doctor_finds_fonts_in_order(tmp_path, monkeypatch):
    monkeypatch.setattr(doctor, "FONT_FOLDERS", [tmp_path])
    for file in ("Menlo.ttc", "Arial.ttf", "InterTight-Regular.ttf", "JetBrainsMonoNerdFont-Regular.ttf"):
        (tmp_path / file).touch()
    assert doctor.find_font(doctor.TEXT_FONTS) == "Arial"
    assert doctor.find_font(doctor.CODE_FONTS) == "Menlo"
