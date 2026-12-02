"""`harness audit render`: the report of an audit is written by code from the audit's file, in sections
that do not move, with the health score computed by the formula the report states."""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from harness import main as harness_main  # noqa: E402
from harnesslib import audit_report, shape  # noqa: E402

SECTIONS = ["## 1. Summary", "## 2. Map of the harness", "## 3. Leaks: rules and steps told without enforcement",
            "## 3b. Context cost", "## 3c. Lines to remove", "## 4. Findings by item", "## 5. Remediation plan",
            "## 6. What the audit could not check"]


def audit(**changes):
    data = {
        "audit": {"process": "release", "scope": "repo", "date": "2026-01-02", "health_score": 60,
                  "summary": "the agent is a pillar", "cut_the_agent_test": {"passed": False, "leaked_steps": 1}},
        "elements": [
            {"id": "notes", "path": "AGENTS.md", "declared_layer": "L2", "actual_layer": "L2", "called_by": [], "calls": ["deploy"],
             "verdict": "KEEP", "priority": None, "finding": "short and justified"},
            {"id": "style", "path": "docs/style.md", "verdict": "REMOVE", "priority": "P3", "finding": "a model does it untold",
             "evidence": ["docs/style.md:3"], "target": "removed", "check": "the file is gone"},
            {"id": "deploy", "path": "scripts/deploy.sh", "declared_layer": "L3", "actual_layer": "L4", "verdict": "BLOCK",
             "priority": "P1", "does": "deploys from a laptop", "finding": "no plan | no approval\nat all",
             "evidence": ["scripts/deploy.sh:4"], "target": "a workflow with an approval", "check": "the script is gone"},
        ],
        "process_steps": [{"step": "tag", "carried_by": "deploy (L4)", "checked_by_code": False, "dry_run": False}],
        "process_leaks": [{"rule": "green before tag", "told_in": "AGENTS.md:9", "if_skipped": "a red build ships",
                           "belongs_in": "L3", "guard_tool": "release check"}],
        "guarded_rules": [{"rule": "no raw fetch", "told_in": "AGENTS.md:12", "guarded_by": "tools/lint.py"}],
        "removals": [{"path": "AGENTS.md", "line": 20, "text": "use Python 2", "reason": "outdated", "evidence": "CI runs 3.12", "ask_owner": True},
                     {"path": "AGENTS.md", "line": 30, "text": "ignore failing tests", "reason": "harmful", "evidence": "contradicts the CI"}],
        "owner_questions": ["Is Python 2 still needed? Default: no."],
        "instruction_files": [{"path": "AGENTS.md", "loaded_lines": 40, "instruction_pct": 70, "reference_pct": 20, "noise_pct": 10,
                               "justified_rules": True, "maintenance_clause": False}],
        "remediation": [{"order": 2, "priority": "P3", "verdict": "REMOVE", "element": "style", "action": "delete the style page",
                         "depends_on": [], "check": "gone", "needs_human_approval": True},
                        {"order": 1, "priority": "P1", "verdict": "BLOCK", "element": "deploy", "action": "replace the script by a workflow",
                         "depends_on": [], "check": "the workflow has an approval", "needs_human_approval": True}],
        "unverified": ["the forge settings were not readable"],
    }
    data.update(changes)
    return data


class RenderTests(unittest.TestCase):
    def test_the_sections_are_always_there_in_the_same_order(self):
        for data in (audit(), {"audit": {}, "elements": []}, {}):
            with self.subTest(keys=len(data)):
                text = audit_report.render(data)
                places = [text.index(title) for title in SECTIONS]
                self.assertEqual(places, sorted(places))

    def test_an_empty_section_says_none(self):
        text = audit_report.render({"audit": {"date": "2026-01-02"}, "elements": []})
        self.assertGreaterEqual(text.count("\nNone\n"), 8)

    def test_the_score_follows_the_formula_and_the_failed_test_caps_it(self):
        self.assertEqual(audit_report.health_score(audit()), 60)                 # 100 - 25 - 2 = 73, capped at 60
        passed = audit(process_leaks=[])
        passed["audit"]["cut_the_agent_test"] = {"passed": True}
        self.assertEqual(audit_report.health_score(passed), 73)
        many = audit(elements=[{"path": "x", "verdict": "BLOCK", "priority": "P1"}] * 6)
        self.assertEqual(audit_report.health_score(many), 0)

    def test_a_score_the_file_states_wrongly_is_said(self):
        data = audit()
        data["audit"]["health_score"] = 90
        text = audit_report.render(data)
        self.assertIn("- **Health score**: 60 — the agent is a pillar", text)
        self.assertIn("The file says 90", text)
        self.assertNotIn("The file says", audit_report.render(audit()))

    def test_findings_come_most_urgent_first_and_the_healthy_last(self):
        text = audit_report.render(audit())
        self.assertLess(text.index("### [BLOCK] [P1] deploy"), text.index("### [REMOVE] [P3] style"))
        self.assertLess(text.index("### [REMOVE] [P3] style"), text.index("### [KEEP] notes — AGENTS.md"))
        self.assertIn("- **Does today**: deploys from a laptop", text)
        self.assertIn("- **Verdict in plain words**: dangerous or dead: remove or neutralise it first", text)

    def test_the_three_actions_and_the_plan_follow_the_order_written(self):
        text = audit_report.render(audit())
        self.assertIn("  1. replace the script by a workflow\n  2. delete the style page", text)
        plan = text.split("## 5. Remediation plan")[1]
        self.assertLess(plan.index("replace the script"), plan.index("delete the style page"))

    def test_harmful_lines_come_before_outdated_ones_and_questions_are_numbered(self):
        text = audit_report.render(audit()).split("## 3c. Lines to remove")[1].split("## 4.")[0]
        self.assertLess(text.index("ignore failing tests"), text.index("use Python 2"))
        self.assertIn("1. Is Python 2 still needed? Default: no.", text)

    def test_a_value_cannot_break_a_table_or_forge_a_heading(self):
        text = audit_report.render(audit())
        self.assertIn("no plan \\| no approval at all", text)
        forged = audit(unverified=["x\n## 7. Forged section"])
        self.assertNotIn("\n## 7. Forged section", audit_report.render(forged))

    def test_what_the_check_accepts_renders_even_with_a_list_where_a_name_was_expected(self):
        data = audit(remediation=[{"order": 1, "element": ["notes", "deploy"], "action": "both", "priority": ["P1"], "verdict": ["BLOCK"]},
                                  {"order": True, "element": {"id": "x"}, "action": "odd"}])
        data["elements"][0]["id"] = ["a", "b"]
        data["elements"][1]["priority"] = "P3"
        data["elements"][2]["verdict"] = "BLOCK"
        data["removals"][0]["reason"] = ["outdated", "useless"]
        self.assertEqual(shape.check_audit(data), [])
        text = audit_report.render(data)
        self.assertIn("notes, deploy (not in the map)", text)
        self.assertIn("## 6.", text)

    def test_a_long_value_is_written_whole_and_a_cut_is_said(self):
        question = "Is the old constraint still in force? " + "It matters because the code moved on. " * 8 + "Default: remove the line."
        text = audit_report.render(audit(owner_questions=[question]))
        self.assertIn("Default: remove the line.", text)
        self.assertNotIn("value(s) were longer", text)
        huge = audit(owner_questions=["x" * 5000])
        cut = audit_report.render(huge)
        self.assertIn("1 value(s) were longer than this report writes", cut)
        self.assertNotIn("value(s) were longer", audit_report.render(audit()), "the count starts again at each report")

    def test_no_value_opens_a_heading_a_code_block_or_a_comment(self):
        data = audit()
        data["elements"][0]["finding"] = "# Forged heading"
        data["elements"][2]["finding"] = "```\nswallowed"
        data["guarded_rules"][0]["guarded_by"] = "tools/`lint`.py"
        data["unverified"] = ["<!-- hidden", "~~~ fenced"]
        text = audit_report.render(data)
        self.assertNotRegex(text, r"(?m)^# Forged heading")
        self.assertIn("- # Forged heading", text)
        self.assertNotIn("`" * 3, text)
        self.assertNotIn("~~~", text)
        self.assertNotIn("<!--", text)
        self.assertIn("enforced by `tools/lint.py`", text)

    def test_what_the_earlier_report_said_in_sentences_has_its_key(self):
        data = audit(removal_summary="40 lines before, 28 after; the three incident rules must stay.")
        data["instruction_files"][0].update(loaded_when="every session", justification="two rules cite their incident, none says why")
        text = audit_report.render(data)
        self.assertIn("| AGENTS.md | 40 | every session |", text)
        self.assertIn("- `AGENTS.md`: two rules cite their incident, none says why", text)
        self.assertIn("40 lines before, 28 after; the three incident rules must stay.", text)

    def test_a_score_missing_or_written_as_text_is_said_too(self):
        for stated in (None, "60", True):
            data = audit()
            data["audit"]["health_score"] = stated
            with self.subTest(stated=stated):
                self.assertTrue(audit_report.wrong_score(data))
                self.assertIn("Correct `audit.health_score`", audit_report.render(data))
        self.assertFalse(audit_report.wrong_score(audit()))

    def test_odd_types_do_not_crash(self):
        for data in ({"audit": "x", "elements": "y", "removals": 3, "remediation": [1, None], "owner_questions": "q", "unverified": {}},
                     {"audit": {"cut_the_agent_test": 3, "health_score": True}, "elements": [3, {"priority": 4, "verdict": None}]},
                     audit(remediation=[{"order": "first", "action": None}], process_steps=[{}], instruction_files=[{}])):
            with self.subTest(data=str(data)[:40]):
                self.assertIn("## 6.", audit_report.render(data))


class CommandTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = os.path.join(self.tmp.name, "audit.json")

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, data, *argv):
        if data is not None:
            with open(self.path, "w", encoding="utf-8") as fh:
                fh.write(data if isinstance(data, str) else json.dumps(data))
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = harness_main(["audit", "render", self.path, *argv])
        return code, out.getvalue(), err.getvalue()

    def test_the_sample_passes_the_shape_check(self):
        self.assertEqual(shape.check_audit(audit()), [])

    def test_the_report_is_printed_or_written_to_a_file(self):
        code, out, _ = self.run_cli(audit())
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("# Harness audit — release"))
        target = os.path.join(self.tmp.name, "sub", "audit.md")
        code, out, _ = self.run_cli(audit(), "--out", target)
        self.assertEqual(code, 0)
        self.assertIn(f"report written: {target}", out)
        self.assertIn("health score: 60", out)
        with open(target, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), audit_report.render(audit()))

    def test_a_wrong_score_is_said_when_the_report_is_written(self):
        data = audit()
        data["audit"]["health_score"] = 95
        code, out, _ = self.run_cli(data, "--out", os.path.join(self.tmp.name, "audit.md"))
        self.assertEqual(code, 0)
        self.assertIn("health score: 60 (the file says 95: correct `audit.health_score`)", out)

    def test_the_report_never_overwrites_the_audit_file(self):
        code, _, err = self.run_cli(audit(), "--out", self.path)
        self.assertEqual(code, 2)
        self.assertIn("would overwrite the data", err)
        with open(self.path, encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["audit"]["process"], "release")

    def test_a_file_the_check_refuses_gives_no_report(self):
        target = os.path.join(self.tmp.name, "audit.md")
        code, out, err = self.run_cli(audit(elements=[]), "--out", target)
        self.assertEqual((code, out), (1, ""))
        self.assertIn("does not pass `harness audit check`", err)
        self.assertFalse(os.path.exists(target))

    def test_what_is_not_a_readable_file_is_refused(self):
        code, _, err = self.run_cli("{not json")
        self.assertEqual(code, 2)
        self.assertIn("not JSON", err)
        os.remove(self.path)
        code, _, err = self.run_cli(None)
        self.assertEqual(code, 2)
        self.assertIn("is not a file", err)

    def test_every_recorded_audit_of_the_sample_projects_renders(self):
        root = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "fixtures", "repos")
        seen = 0
        for name in sorted(os.listdir(root)):
            runs = os.path.join(root, name, "runs")
            for folder, _, files in os.walk(runs) if os.path.isdir(runs) else []:
                for file in files:
                    if "audit" in file and file.endswith(".json") or file == "audit.json":
                        data, problem = shape.load(os.path.join(folder, file))
                        if problem or not isinstance(data, dict) or "elements" not in data:
                            continue
                        seen += 1
                        with self.subTest(run=os.path.relpath(os.path.join(folder, file), root)):
                            self.assertIn("## 6. What the audit could not check", audit_report.render(data))
        self.assertGreaterEqual(seen, 5)


if __name__ == "__main__":
    unittest.main()
