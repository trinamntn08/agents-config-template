"""Time Codex task reporting on synthetic logs only. Run with python -B tools/benchmark_agent_usage.py."""

from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from statistics import median
import tempfile
from time import perf_counter
from unittest.mock import patch

import agent_usage
from test_codex_usage import event, meta, response


def write_log(home, folder, name, *records):
    path = home / folder / f"{name}.jsonl"
    path.parent.mkdir(exist_ok=True)
    path.write_text("".join(json.dumps(record) + "\n" for record in records), encoding="utf-8")


def create_tasks(home):
    # Each tuple fixes the session, duration in minutes and usage multiplier.
    for session, minutes, units in (("question", .5, 1), ("fix", 3, 2), ("review", 2, 3)):
        records = [meta(session), event(0, "task_started", turn_id=session),
                   response(minutes, "answer", session, units), event(minutes, "task_complete")]
        write_log(home, "sessions", session, *records)
        write_log(home, "archived_sessions", session, *records)
    write_log(home, "sessions", "worker", meta("worker", agent_role="core-developer", parent_thread_id="fix"),
              event(1, "task_started", turn_id="child", root_turn_id="fix"),
              response(2, "work", "worker"), event(2, "task_complete"))


def measure(home, session):
    inspected = 0
    read = agent_usage.read_codex_file

    def count(*args):
        nonlocal inspected
        inspected += 1
        return read(*args)

    with patch.object(agent_usage, "read_codex_file", count), redirect_stdout(StringIO()) as output:
        start = perf_counter()
        status = agent_usage.task_report(home, True, session)
        elapsed = (perf_counter() - start) * 1000
    if status:
        raise RuntimeError("Synthetic task report failed")
    rows = [" ".join(line.split()) for line in output.getvalue().splitlines()[2:]]
    return inspected, elapsed, rows


def main():
    expected = {
        "question": ["main session 30.0 2000 3000 1000"],
        "fix": ["main session 180.0 4000 6000 2000", "core-developer 60.0 2000 3000 1000"],
        "review": ["main session 120.0 6000 9000 3000"],
    }
    print("Task, files inspected, median of three reports, synthetic agent seconds/new/cached/output")
    with tempfile.TemporaryDirectory() as folder:
        home = Path(folder)
        create_tasks(home)
        for extra in (0, 1000):
            for i in range(extra):
                name = f"old-{i}"
                write_log(home, "sessions" if i % 2 else "archived_sessions", name, meta(name),
                          event(0, "task_started", turn_id=name), response(1, "answer", name))
            for session, want in expected.items():
                results = [measure(home, session) for _ in range(3)]
                if any(rows != want for _, _, rows in results):
                    raise RuntimeError(f"Incorrect attribution for {session}")
                ms = median(duration for _, duration, _ in results)
                print(f"{session}, {results[0][0]}, {ms:.2f} ms, {' / '.join(want)}")


if __name__ == "__main__":
    main()
