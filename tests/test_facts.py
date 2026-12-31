import subprocess

import pytest

from bugsplain.cli import main


def git(*args, day="2026-01-02T10:00:00"):
    subprocess.run(["git", "-c", "user.name=A", "-c", "user.email=a@example.com", "-c", "commit.gpgsign=false", *args],
                   check=True, capture_output=True, env={"PATH": "/usr/bin:/bin:/opt/homebrew/bin", "GIT_COMMITTER_DATE": day, "GIT_AUTHOR_DATE": day})


@pytest.fixture
def project(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    git("init", "-q")
    return tmp_path


def commit(project, number, day="2026-01-02T10:00:00"):
    (project / f"{number}.txt").write_text("one\ntwo\n")
    git("add", f"{number}.txt")
    git("commit", "-qm", f"Change number {number}", day=day)


def test_every_commit_is_listed_and_counted(project, capsys):
    commit(project, 0, day="2025-12-01T10:00:00")
    for number in range(1, 13):
        commit(project, number)
    assert main(["progress", "--since", "2026-01-01"]) == 0
    out = capsys.readouterr().out
    assert "12 commits since 2026-01-01, 12 files, 24 lines added, 0 removed" in out
    assert all(f"Change number {n}\n" in out for n in range(1, 13)) and "Change number 0" not in out


def test_a_very_long_night_still_has_the_right_count(project, capsys, monkeypatch):
    monkeypatch.setattr("bugsplain.facts.MOST", 3)
    for number in range(5):
        commit(project, number)
    main(["progress", "--since", "2026-01-01"])
    out = capsys.readouterr().out
    assert "5 commits" in out and out.count("Change number") == 3 and "2 older ones are not listed" in out


def test_notes_and_roadmap(project, capsys):
    commit(project, 1)
    (project / "ROADMAP.md").write_text("# Plan\n- [x] Login\n  - [X] Tokens\n- [ ] Search\n* [ ] Export\n")
    (project / ".bugsplain").mkdir()
    (project / ".bugsplain" / "progress.md").write_text("01:10 problem: search is slow\n")
    main(["progress", "--since", "2026-01-01"])
    out = capsys.readouterr().out
    assert "ROADMAP.md: 2 of 4 done" in out and "[ ] Search" in out and "[x] Login" in out
    assert "01:10 problem: search is slow" in out


def test_nothing_to_report_is_said(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GIT_CEILING_DIRECTORIES", str(tmp_path.parent))
    assert main(["progress"]) == 0
    out = capsys.readouterr().out
    assert "not a git repository" in out and "no notes" in out and "no roadmap" in out
    git("init", "-q")
    main(["progress"])
    assert "0 commits since 24 hours ago" in capsys.readouterr().out
