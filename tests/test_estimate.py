import re

import pytest

from bugsplain import estimate
from bugsplain.cli import main


def test_what_each_option_changes(traced):
    folder = traced("undo_history")
    full, short, review = (estimate.tokens(folder, **o) for o in ({}, {"short": True}, {"review": True}))
    for low, high in (full["added"], short["added"], review["added"]):
        assert 0 < low < high
    assert short["added"][0] < full["added"][0] < review["added"][0]
    assert short["added"][1] < full["added"][1] < review["added"][1]


@pytest.mark.parametrize("name, added, written, reread", [
    ("undo_history", 5686, 2978, 278_699),
    ("reorder_list", 7046, 3782, 319_989),
])
def test_real_sessions_are_inside_the_estimate(name, added, written, reread, traced):
    """Measured on 2026-12-30: Claude Code 2.1.306 with Sonnet 5.5, in a new chat that held 29,400 tokens."""
    guess = estimate.tokens(traced(name), used=29_400)
    for key, real in (("added", added), ("written", written), ("reread", reread)):
        low, high = guess[key]
        assert low < real < high
    assert guess["added"][0] > added / 2 and guess["written"][0] > written / 2


def test_more_code_and_steps_cost_more(traced):
    small, large = estimate.tokens(traced("undo_history")), estimate.tokens(traced("reorder_list"))
    assert small["read"][0] < large["read"][0]


def test_a_fuller_chat_is_reread_at_every_step(traced):
    folder = traced("undo_history")
    fresh, full = estimate.tokens(folder), estimate.tokens(folder, used=100_000)
    assert fresh["added"] == full["added"]
    assert full["reread"][0] - fresh["reread"][0] == 100_000 * estimate.REQUESTS[0]


def test_the_table(traced, capsys):
    traced("undo_history")
    assert main(["estimate", "undo_history"]) == 0
    out = capsys.readouterr().out
    assert "%" not in out and "$" not in out
    for option in ("--short", "--review-stills", "--no-voice"):
        assert option in out

    main(["estimate", "undo_history", "--window", "200000", "--price", "3", "15", "0.3"])
    row = next(line for line in capsys.readouterr().out.splitlines() if line.startswith("full video"))
    assert re.search(r"\d+k-\d+k +\d+-\d+% +\$\d+\.\d\d-\d+\.\d\d", row)


def test_a_chat_that_is_too_full(traced, capsys):
    traced("undo_history")
    main(["estimate", "undo_history", "--window", "200000", "--used", "10000"])
    assert "new chat" not in capsys.readouterr().out
    main(["estimate", "undo_history", "--window", "200000", "--used", "199000"])
    assert "new chat" in capsys.readouterr().out


def test_a_topic_has_no_recorded_run(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["estimate", "last-night"]) == 0
    out = capsys.readouterr().out
    assert "no recorded run" in out and "full video" in out
    low, high = estimate.tokens(tmp_path / ".bugsplain" / "last-night")["added"]
    assert 2000 < low < high < 40_000


def test_wrong_numbers(traced, capsys):
    traced("undo_history")
    assert main(["estimate", "undo_history", "--window", "0"]) == 2
    assert main(["estimate", "undo_history", "--window", "1000", "--used", "2000"]) == 2
    assert main(["estimate", "undo_history", "--price", "3", "-15", "0.3"]) == 2
