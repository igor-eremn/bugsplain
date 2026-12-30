import os
import shutil
from pathlib import Path

import pytest

from bugsplain.trace.cpp.instrument import trace

FIXTURES = Path(__file__).parent / "fixtures"
TESTS = {
    "reorder_list": ("[1,2,3,4,5]", "[1,5,2,4,3]"),
    "undo_history": ('["bold","type","open"], "paste", 4', '["paste","bold","type","open"]'),
    "merge_sorted": ("[1,3,5,7], [2,4]", "[1,2,3,4,5,7]"),
    "trap_water": ("[0,0,5,0,3]", "3"),
}


@pytest.fixture
def traced(tmp_path, monkeypatch, tmp_path_factory):
    """Gives a test its own copy of a trace, with the fix if there is one. Every test run traces a file only once,
    also when several workers share the run."""
    monkeypatch.chdir(tmp_path)
    base = tmp_path_factory.getbasetemp()
    shared = (base.parent if "PYTEST_XDIST_WORKER" in os.environ else base) / "traced"

    def get(name):
        if not (shared / name).exists():
            fresh = tmp_path / "fresh"
            trace(FIXTURES / f"{name}.cpp", *TESTS[name], fresh)
            if (FIXTURES / f"{name}_fixed.cpp").exists():
                trace(FIXTURES / f"{name}_fixed.cpp", *TESTS[name], fresh / "fixed", fix=True)
            shared.mkdir(exist_ok=True)
            try:
                fresh.rename(shared / name)
            except OSError:  # another worker was faster
                shutil.rmtree(fresh)
        folder = tmp_path / ".bugsplain" / name
        shutil.copytree(shared / name, folder)
        return folder

    return get
