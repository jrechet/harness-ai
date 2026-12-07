#!/usr/bin/env python3
"""Line coverage of the two command lines, as an lcov report, with the standard library only.

    python3 scripts/ci/coverage.py --out <report.lcov> -- <the command that runs the tests>
    python3 scripts/ci/coverage.py --hits <folder> -- <command>     several commands, one folder…
    python3 scripts/ci/coverage.py --from <folder> --out <report.lcov>   …then one report

It measures the repository of the current folder, wherever the script sits, and runs the command there, with
a `sitecustomize` placed first on PYTHONPATH: every Python process the tests start,
the command itself and the subprocesses that keep the environment, records the lines of `cli/` and
`plugins/ai-sdlc/cli/` it executes, through `sys.monitoring` (Python 3.12 and later), which stops watching a
line once it has run, so the suite is barely slower. Then it writes one lcov report: every executable line of
those files, executed or not, with paths relative to the repository. The tests are not measured.

What it cannot see, said here and in the report's first line: a subprocess started with `python3 -I` or
with an environment that drops PYTHONPATH runs unmeasured, so a line only such a process executes is counted
as never executed. Exit code: the command's own."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile

# The repository measured is the current folder, never the one this script sits in: the CI runs the target
# branch's copy of the script (GATES_FROM) on the pull request's code, and must measure the latter.
ROOT = os.getcwd()
MEASURED = ("cli", os.path.join("plugins", "ai-sdlc", "cli"))
SKIP_PARTS = {"tests", "__pycache__"}

SITECUSTOMIZE = r'''
import atexit, json, os, sys
_out = os.environ.get("HARNESS_COVERAGE_DIR")
_roots = tuple(p + os.sep for p in os.environ.get("HARNESS_COVERAGE_ROOTS", "").split(os.pathsep) if p)
if _out and _roots and hasattr(sys, "monitoring"):
    _mon = sys.monitoring
    _tool = _mon.COVERAGE_ID
    _hits = {}
    def _line(code, number):
        name = code.co_filename
        if name.startswith(_roots) and os.sep + "tests" + os.sep not in name:
            _hits.setdefault(name, set()).add(number)
        return _mon.DISABLE
    try:
        _mon.use_tool_id(_tool, "harness-coverage")
        _mon.register_callback(_tool, _mon.events.LINE, _line)
        _mon.set_events(_tool, _mon.events.LINE)
    except ValueError:
        _hits = None
    def _write():
        if _hits:
            # a name no other process can take, even one that reuses this process id: never overwritten
            path = os.path.join(_out, "%d-%s.json" % (os.getpid(), os.urandom(6).hex()))
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump({k: sorted(v) for k, v in _hits.items()}, fh)
    if _hits is not None:
        atexit.register(_write)
'''


def executable_lines(path: str) -> set[int]:
    """The lines of a file that hold code, from its compiled code objects."""
    with open(path, encoding="utf-8") as fh:
        source = fh.read()
    lines: set[int] = set()
    todo = [compile(source, path, "exec")]
    while todo:
        code = todo.pop()
        lines.update(line for _, _, line in code.co_lines() if line)
        todo += [c for c in code.co_consts if hasattr(c, "co_lines")]
    return lines


def measured_files(root: str) -> list[str]:
    found = []
    for base in MEASURED:
        for folder, dirs, files in os.walk(os.path.join(root, base)):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_PARTS)
            found += [os.path.join(folder, f) for f in sorted(files) if f.endswith(".py")]
    return found


def lcov(root: str, hits: dict[str, set[int]], note: str) -> str:
    out = [f"TN:{note}"]
    for path in measured_files(root):
        try:
            lines = executable_lines(path)
        except (SyntaxError, UnicodeError, OSError):
            continue
        done = hits.get(os.path.realpath(path), set()) | hits.get(path, set())
        out.append("SF:" + os.path.relpath(path, root).replace(os.sep, "/"))
        out += [f"DA:{n},{1 if n in done else 0}" for n in sorted(lines)]
        out += [f"LH:{len(lines & done)}", f"LF:{len(lines)}", "end_of_record"]
    return "\n".join(out) + "\n"


def run_measured(command: list[str], hits_dir: str, root: str | None = None) -> int:
    """Runs the command with every Python process it starts recording its lines into `hits_dir`."""
    if not hasattr(sys, "monitoring"):
        print("coverage: Python 3.12 or later is needed (sys.monitoring); the command runs unmeasured", file=sys.stderr)
        return subprocess.run(command, cwd=root or ROOT).returncode
    root = root or ROOT
    os.makedirs(hits_dir, exist_ok=True)
    with tempfile.TemporaryDirectory() as site:
        with open(os.path.join(site, "sitecustomize.py"), "w", encoding="utf-8") as fh:
            fh.write(SITECUSTOMIZE)
        roots = [os.path.realpath(os.path.join(root, base)) for base in MEASURED]
        env = {**os.environ, "HARNESS_COVERAGE_DIR": os.path.abspath(hits_dir), "HARNESS_COVERAGE_ROOTS": os.pathsep.join(roots),
               "PYTHONPATH": os.pathsep.join([site] + [x for x in [os.environ.get("PYTHONPATH")] if x])}
        return subprocess.run(command, cwd=root, env=env).returncode


def write_report(hits_dir: str, out: str, root: str | None = None) -> int:
    """The lcov report of every record in `hits_dir`; the number of processes it read."""
    hits: dict[str, set[int]] = {}
    files = sorted(os.listdir(hits_dir)) if os.path.isdir(hits_dir) else []
    for name in files:
        try:
            with open(os.path.join(hits_dir, name), encoding="utf-8") as fh:
                for path, lines in json.load(fh).items():
                    hits.setdefault(path, set()).update(lines)
        except (OSError, ValueError, AttributeError):
            continue
    note = (f"harness-ai, {len(files)} process(es) measured; a subprocess started with -I or without PYTHONPATH "
            "runs unmeasured")
    os.makedirs(os.path.dirname(os.path.abspath(out)) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        fh.write(lcov(root or ROOT, hits, note))
    return len(files)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", help="where to write the lcov report")
    p.add_argument("--hits", help="the folder the processes write their lines to; with a command and no --out, no report yet")
    p.add_argument("--from", dest="source", help="write the report from this folder of records, without running anything")
    p.add_argument("command", nargs=argparse.REMAINDER, help="after --: the command that runs the tests")
    args = p.parse_args(argv)
    command = args.command[1:] if args.command[:1] == ["--"] else args.command
    if args.source:
        if command or not args.out:
            p.error("--from writes a report: give --out and no command")
        count = write_report(args.source, args.out)
        if not count:
            # every line would read "never executed": a report that would fail the gate on what was not measured
            os.remove(args.out)
            print("coverage: no process was measured, no report is written", file=sys.stderr)
            return 1
        print(f"coverage: {count} process(es) read, report written to {args.out}", file=sys.stderr)
        return 0
    if not command:
        p.error("give the command that runs the tests after --")
    if not args.out and not args.hits:
        p.error("give --out, --hits, or both")
    with tempfile.TemporaryDirectory() as tmp:
        hits_dir = args.hits or os.path.join(tmp, "hits")
        code = run_measured(command, hits_dir)
        if args.out:
            count = write_report(hits_dir, args.out)
            if not count:
                os.remove(args.out)
                print("coverage: no process was measured, no report is written", file=sys.stderr)
            else:
                print(f"coverage: {count} process(es) measured, report written to {args.out}", file=sys.stderr)
    return code


if __name__ == "__main__":
    sys.exit(main())
