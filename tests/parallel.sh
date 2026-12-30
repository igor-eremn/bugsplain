#!/bin/bash
# Runs the whole suite as independent parts at the same time. Fails if any part fails.
cd "$(dirname "$0")/.." || exit 1
logs=$(mktemp -d)
part() { .venv/bin/pytest -q "${@:2}" >"$logs/$1" 2>&1 & pids+=($!); }
slow="reorder or trap or step_is or uninitialized or endless"
part runner tests/test_runner.py
part trace-fixtures tests/test_trace.py -k "$slow"
part trace-rest tests/test_trace.py -k "not ($slow)"
part others tests --ignore tests/test_runner.py --ignore tests/test_trace.py
failed=0
for pid in "${pids[@]}"; do wait "$pid" || failed=1; done
tail -n 60 "$logs"/*
rm -r "$logs"
exit $failed
