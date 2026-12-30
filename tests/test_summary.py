from bugsplain.trace.summary import summary


def step(number, line, vars, links, arrays=None):
    refs = {k: {"ref": v} if isinstance(v, str) and v[0] in "ni" else v for k, v in vars.items()}
    return {"step": number, "line": line, "vars": refs, "arrays": arrays or {},
            "heap": {n: {"val": val, "next": to} for n, (val, to) in links.items()}}


def test_only_changes_are_written():
    steps = [
        step(1, 2, {"head": "n1"}, {"n1": (5, "n2"), "n2": (7, None)}, {"h": [0, 0, 5]}),
        step(2, 3, {"head": "n1", "prev": None, "i": 0}, {"n1": (5, "n2"), "n2": (7, None)}, {"h": [0, 0, 5]}),
        step(3, 4, {"head": "n1", "prev": "invalid"}, {"n1": (5, None)}, {"h": [0, 9, 5]}),
        step(4, 5, {"head": "n1", "prev": "invalid"}, {"n1": (6, None)}, {"h": [0]}),
        step(5, 6, {"head": "n1", "prev": "invalid"}, {"n1": (6, None)}, {"h": [0]}),
    ]
    assert summary(steps).splitlines()[1:] == [
        "1 L2 head=n1 n1(5)>n2 n2(7)>null h=[0,0,5]",
        "2 L3 prev=null i=0",
        "3 L4 prev=invalid -i n1>null -n2 h[1]=9",
        "4 L5 n1(6)>null h=[0]",
        "5 L6",
    ]


def test_a_long_trace_shows_its_start_and_end():
    steps = [step(i, 1, {"i": i}, {}) for i in range(1, 2001)]
    lines = summary(steps).splitlines()
    assert len(lines) == 62
    assert lines[1] == "1 L1 i=1" and lines[-1] == "2000 L1 i=2000"
    assert "31 to 1970" in lines[31]


def test_a_range_starts_with_the_full_state():
    steps = [step(i, 1, {"i": i, "fixed": 3}, {}) for i in range(1, 2001)]
    lines = summary(steps, 100, 102).splitlines()
    assert lines[1:] == ["100 L1 i=100 fixed=3", "101 L1 i=101", "102 L1 i=102"]


def test_a_huge_value_is_cut():
    lines = summary([step(1, 1, {}, {}, {"h": list(range(5000))})]).splitlines()
    assert len(lines[1]) < 320 and lines[1].endswith("…")
