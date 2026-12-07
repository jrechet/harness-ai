"""scripts/ci/coverage.py: the lines of the two command lines the tests execute, as an lcov report, with the
standard library only; subprocesses that keep the environment are measured too."""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
SCRIPT = os.path.join(ROOT, "scripts", "ci", "coverage.py")
_spec = importlib.util.spec_from_file_location("harness_ci_coverage", SCRIPT)   # by its path: never a package of that name
collector = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(collector)

HAS_MONITORING = hasattr(sys, "monitoring")
# A file of the CLI and a line of it that only runs when the function is called.
TARGET = "cli/harnesslib/audit_report.py"
CALL = ("import sys; sys.path.insert(0, 'cli'); from harnesslib import audit_report; "
        "audit_report.health_score({'elements': [{'priority': 'P1'}]})")


def records(report: str) -> dict[str, dict[int, int]]:
    out: dict[str, dict[int, int]] = {}
    current = None
    for line in report.splitlines():
        if line.startswith("SF:"):
            current = out.setdefault(line[3:], {})
        elif line.startswith("DA:") and current is not None:
            number, count = line[3:].split(",")
            current[int(number)] = int(count)
    return out


class ExecutableLinesTests(unittest.TestCase):
    def test_every_line_with_code_is_listed_and_no_blank_or_comment(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = os.path.join(tmp, "m.py")
            with open(path, "w", encoding="utf-8") as fh:
                fh.write("import os\n\n# a comment\ndef f(x):\n    if x:\n        return 1\n    return 2\n\nclass C:\n    y = 3\n")
            lines = collector.executable_lines(path)
        self.assertTrue({1, 4, 5, 6, 7, 9, 10} <= lines, lines)
        self.assertFalse({2, 3, 8} & lines)

    def test_the_tests_are_not_measured(self):
        files = [os.path.relpath(p, ROOT) for p in collector.measured_files(ROOT)]
        self.assertIn(os.path.join("cli", "harness.py"), files)
        self.assertIn(os.path.join("plugins", "ai-sdlc", "cli", "ai_sdlc.py"), files)
        self.assertFalse([f for f in files if os.sep + "tests" + os.sep in f])


class MeasureTests(unittest.TestCase):
    """On Python 3.12 and later, what the collector records; before, that it runs the command unmeasured.
    Nothing is skipped: the pull-request gates refuse a skipped test, and the CI runs 3.12."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.out = os.path.join(self.tmp.name, "report.lcov")
        if not HAS_MONITORING:
            self.assert_runs_unmeasured()

    def assert_runs_unmeasured(self):
        done = self.run_script("--out", self.out, "--", sys.executable, "-c", "raise SystemExit(3)")
        self.assertEqual(done.returncode, 3)
        self.assertIn("runs unmeasured", done.stderr)
        self.assertFalse(os.path.exists(self.out))

    def run_script(self, *argv: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, SCRIPT, *argv], cwd=ROOT, capture_output=True, text=True, timeout=120)

    def test_a_line_run_in_a_subprocess_is_counted_and_a_line_never_run_is_listed_at_zero(self):
        if not HAS_MONITORING:
            return                   # checked in setUp: unmeasured, no report
        done = self.run_script("--out", self.out, "--", sys.executable, "-c", f"import subprocess, sys; subprocess.run([sys.executable, '-c', {CALL!r}], check=True)")
        self.assertEqual(done.returncode, 0, done.stderr)
        with open(self.out, encoding="utf-8") as fh:
            report = fh.read()
        self.assertTrue(report.startswith("TN:harness-ai, "), report[:80])
        target = records(report)[TARGET]
        start = next(n for n, line in enumerate(open(os.path.join(ROOT, TARGET), encoding="utf-8"), 1) if line.startswith("def health_score"))
        self.assertGreater(sum(target[n] for n in target if start < n < start + 8), 0, "the function's body ran in the subprocess")
        self.assertIn(0, target.values(), "lines no test ran are in the report, at zero")
        self.assertFalse([p for p in records(report) if "/tests/" in p])

    def test_several_commands_write_to_one_folder_then_one_report(self):
        if not HAS_MONITORING:
            return                   # checked in setUp: unmeasured, no report
        hits = os.path.join(self.tmp.name, "hits")
        self.assertEqual(self.run_script("--hits", hits, "--", sys.executable, "-c", "print(1)").returncode, 0)
        self.assertEqual(self.run_script("--hits", hits, "--", sys.executable, "-c", CALL).returncode, 0)
        done = self.run_script("--from", hits, "--out", self.out)
        self.assertEqual(done.returncode, 0, done.stderr)
        with open(self.out, encoding="utf-8") as fh:
            self.assertTrue(any(records(fh.read())[TARGET].values()))

    def test_a_copy_of_the_script_elsewhere_measures_and_runs_in_the_current_folder(self):
        """The CI runs the target branch's copy of the script (GATES_FROM) on the pull request's code."""
        if not HAS_MONITORING:
            return                   # checked in setUp: unmeasured, no report
        import shutil
        elsewhere = os.path.join(self.tmp.name, "base-branch", "scripts", "ci")
        os.makedirs(elsewhere)
        shutil.copy(SCRIPT, elsewhere)
        where = os.path.join(self.tmp.name, "cwd.txt")
        done = subprocess.run([sys.executable, os.path.join(elsewhere, "coverage.py"), "--out", self.out, "--", sys.executable, "-c",
                               f"import os; open({where!r}, 'w').write(os.getcwd()); {CALL}"],
                              cwd=ROOT, capture_output=True, text=True, timeout=120)
        self.assertEqual(done.returncode, 0, done.stderr)
        with open(where, encoding="utf-8") as fh:
            self.assertEqual(os.path.realpath(fh.read()), os.path.realpath(ROOT))
        with open(self.out, encoding="utf-8") as fh:
            self.assertTrue(any(records(fh.read())[TARGET].values()), "the lines of the current folder's code are the ones recorded")

    def test_nothing_measured_writes_no_report(self):
        if not HAS_MONITORING:
            return                   # checked in setUp: unmeasured, no report
        hits = os.path.join(self.tmp.name, "empty")
        os.makedirs(hits)
        done = self.run_script("--from", hits, "--out", self.out)
        self.assertEqual(done.returncode, 1)
        self.assertFalse(os.path.exists(self.out))
        self.assertIn("no process was measured", done.stderr)
        isolated = self.run_script("--out", self.out, "--", sys.executable, "-I", "-c", CALL)
        self.assertEqual(isolated.returncode, 0, "the command's own exit code")
        self.assertFalse(os.path.exists(self.out), "a run that measured nothing leaves no report that would fail the gate")

    def test_the_command_s_exit_code_is_kept(self):
        self.assertEqual(self.run_script("--out", self.out, "--", sys.executable, "-c", "raise SystemExit(3)").returncode, 3)

    def test_a_report_the_coverage_gate_reads(self):
        if not HAS_MONITORING:
            return                   # checked in setUp: unmeasured, no report
        self.run_script("--out", self.out, "--", sys.executable, "-c", CALL)
        # read by the gate's own reader, in a process of its own: this suite imports nothing of the plugin
        reader = ("import sys; sys.path.insert(0, 'plugins/ai-sdlc/cli'); from aisdlclib import qa; "
                  "print(sorted(k for k, v in qa.read_coverage(sys.argv[1]).items() if any(v.values())))")
        done = subprocess.run([sys.executable, "-c", reader, self.out], cwd=ROOT, capture_output=True, text=True, timeout=60)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertIn("audit_report.py", done.stdout)


class UsageTests(unittest.TestCase):
    def test_what_is_missing_is_said(self):
        for argv in ([], ["--hits", "x"], ["--from", "x"], ["--from", "x", "--out", "y", "--", "ls"]):
            with self.subTest(argv=argv):
                done = subprocess.run([sys.executable, SCRIPT, *argv], cwd=ROOT, capture_output=True, text=True, timeout=60)
                self.assertEqual(done.returncode, 2, done.stderr)


if __name__ == "__main__":
    unittest.main()
