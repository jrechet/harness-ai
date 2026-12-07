"""`harness review`: what is there and what is wrong, level by level. It writes nothing in the repository,
gives each measured finding the priority of one table, and refuses a reader's finding whose level,
priority or evidence does not hold."""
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
from harnesslib import maturity, review  # noqa: E402

AGENTS = """# demo

Mode: **assistance**.

## Rules
- Run the tests before a commit. Enforced by: `tools/check.py`. [2026-01]
- Never edit the generated client. (unverified) [2026-01]

## Forbidden
- Pushing to main.
"""
SKILL = "---\nname: release\ndescription: >\n  Prepares a release.\n  Use when a version must ship.\n---\n\n# Release\n\nRun the script.\n"


def write(root: str, rel: str, content: str) -> None:
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(content)


def snapshot(root: str) -> dict[str, str]:
    seen = {}
    for folder, _, files in os.walk(root):
        for name in files:
            with open(os.path.join(folder, name), encoding="utf-8") as fh:
                seen[os.path.relpath(os.path.join(folder, name), root)] = fh.read()
    return seen


class ReviewCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = os.path.join(self.tmp.name, "demo")
        os.makedirs(self.repo)

    def tearDown(self):
        self.tmp.cleanup()

    def full(self):
        write(self.repo, "AGENTS.md", AGENTS)
        write(self.repo, "CLAUDE.md", "@AGENTS.md\n")
        write(self.repo, "tools/check.py", "print('ok')\n")
        write(self.repo, ".claude/skills/release/SKILL.md", SKILL)
        write(self.repo, ".claude/agents/reviewer.md", "---\nname: reviewer\ndescription: Reads a diff.\n---\nBody\n")
        write(self.repo, ".claude/commands/ship.md", "Ship it.\n")
        write(self.repo, ".claude/settings.json", json.dumps({"hooks": {"Stop": []}}))
        write(self.repo, ".github/workflows/ci.yml", "on: push\njobs:\n  test:\n    runs-on: x\n")
        write(self.repo, "fixtures/sample/AGENTS.md", "# not this repository's\n")
        write(self.repo, "node_modules/x/SKILL.md", "x\n")

    def findings(self, *items) -> str:
        path = os.path.join(self.tmp.name, "findings.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({"findings": list(items)}, fh)
        return path

    def run_cli(self, *argv) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = harness_main(["review", *argv])
        return code, out.getvalue(), err.getvalue()


class InventoryTests(ReviewCase):
    def test_every_kind_of_artifact_is_counted_where_it_sits(self):
        self.full()
        kinds = review.inventory(self.repo)["kinds"]
        self.assertEqual({k: [e["path"] for e in v] for k, v in kinds.items() if v}, {
            "instructions": ["AGENTS.md", "CLAUDE.md"], "skills": [".claude/skills/release/SKILL.md"],
            "agents": [".claude/agents/reviewer.md"], "commands": [".claude/commands/ship.md"],
            "hooks": [".claude/settings.json"], "workflows": [".github/workflows/ci.yml"]})

    def test_sample_projects_and_vendored_code_are_left_out_and_named(self):
        self.full()
        inv = review.inventory(self.repo)
        self.assertEqual(inv["skipped"], ["fixtures", "node_modules"])

    def test_a_script_written_in_tsx_or_jsx_is_a_script_of_the_skill(self):
        # A skill whose only code is a .tsx file was listed "without script": told it guarantees nothing in code.
        self.full()
        write(self.repo, ".claude/skills/release/scripts/panel.tsx", "export const x = 1\n")
        write(self.repo, ".claude/skills/release/scripts/old.jsx", "export const y = 1\n")
        write(self.repo, ".claude/skills/release/notes.txt", "tsx and jsx are named here\n")
        release = review.inventory(self.repo)["kinds"]["skills"][0]
        self.assertEqual((release["files"], release["scripts"]), (4, 2))

    def test_a_skill_says_what_its_folder_holds_and_families_are_summed(self):
        self.full()
        write(self.repo, ".claude/skills/release/scripts/bump.py", "print(1)\n")
        write(self.repo, ".claude/skills/release/references/steps.md", "one\ntwo\n")
        write(self.repo, "plugins/x/skills/talk/SKILL.md", "---\nname: talk\ndescription: Talks.\n---\nTalk.\n")
        write(self.repo, "evals/case/skills/fake/SKILL.md", "x\n")
        inv = review.inventory(self.repo)
        release = inv["kinds"]["skills"][0]
        self.assertEqual((release["files"], release["scripts"], release["prose_lines"]), (3, 1, len(SKILL.splitlines()) + 2))
        self.assertEqual(inv["skill_families"]["plugins/x/skills"], {"skills": 1, "prose_lines": 5, "scripts": 0, "without_script": 1})
        self.assertEqual(len(inv["kinds"]["skills"]), 2, "a skill under evals/ is a test sample, not the setup")
        text = "\n".join(review.render_inventory(inv))
        self.assertIn("1 of 2 skill(s) carry no script of their own", text)
        self.assertIn("| `plugins/x/skills/` | 1 | 5 | 0 | 1 |", text)

    def test_a_folded_description_is_read_and_a_missing_one_is_named(self):
        self.full()
        inv = review.inventory(self.repo)
        self.assertEqual(inv["kinds"]["skills"][0]["description"], "Prepares a release. Use when a version must ship.")
        self.assertEqual(inv["kinds"]["skills"][0]["name"], "release")
        self.assertEqual(inv["always_read"]["undescribed"], [".claude/commands/ship.md"])
        self.assertEqual(inv["always_read"]["instruction_lines"], len(AGENTS.splitlines()) + 1)

    def test_a_skill_named_like_an_output_folder_is_still_a_skill(self):
        for name in ("build", "test", "dist", "evals"):
            write(self.repo, f".claude/skills/{name}/SKILL.md", f"---\nname: {name}\ndescription: x\n---\n")
        write(self.repo, "skills/tests/SKILL.md", "x\n")
        write(self.repo, ".claude/commands/test/run.md", "x\n")
        write(self.repo, "build/skills/copy/SKILL.md", "x\n")
        write(self.repo, "skills/real/SKILL.md", "x\n")
        write(self.repo, "skills/real/evals/fixtures/sample/AGENTS.md", "# a sample\n")
        write(self.repo, "skills/real/tests/data/.claude/skills/inner/SKILL.md", "x\n")
        write(self.repo, ".claude/worktrees/w/AGENTS.md", "# a copy\n")
        inv = review.inventory(self.repo)
        self.assertEqual(inv["kinds"]["instructions"], [], "a sample project under a skill, or a worktree, is not the setup")
        self.assertEqual([e["path"] for e in inv["kinds"]["skills"]],
                         [f".claude/skills/{n}/SKILL.md" for n in ("build", "dist", "evals", "test")]
                         + ["skills/real/SKILL.md", "skills/tests/SKILL.md"])
        self.assertEqual([e["path"] for e in inv["kinds"]["commands"]], [".claude/commands/test/run.md"])
        self.assertEqual(inv["skipped"], [".claude/worktrees", "build", "skills/real/evals", "skills/real/tests"])

    def test_a_linked_instruction_file_is_listed_and_counted_once(self):
        write(self.repo, "AGENTS.md", "one\ntwo\n")
        os.symlink("AGENTS.md", os.path.join(self.repo, "CLAUDE.md"))
        inv = review.inventory(self.repo)
        self.assertEqual(len(inv["kinds"]["instructions"]), 2)
        self.assertEqual(inv["always_read"]["instruction_lines"], 2)
        text = "\n".join(review.render_inventory(inv))
        self.assertIn("| instruction files | 2 | 2 |", text)
        self.assertIn("`CLAUDE.md` (a link to another file, counted once)", text)

    def test_a_settings_file_without_hooks_is_not_a_hook(self):
        write(self.repo, ".claude/settings.json", json.dumps({"permissions": {}}))
        self.assertEqual(review.inventory(self.repo)["kinds"]["hooks"], [])

    def test_paths_are_classified_by_where_they_sit(self):
        for rel, kind in {"plugins/x/skills/a/SKILL.md": "skills", "agents/dev.md": "agents", "AGENTS.md": "instructions",
                          "agents/README.md": None, "docs/agents/gates.json": None, "docs/agents/sofia.md": None,
                          "packages/agents/CHANGELOG.md": None, ".github/instructions/api.instructions.md": "rules",
                          ".opencode/agent/build.md": "agents", ".gemini/commands/plan.toml": "commands",
                          ".githooks/pre-commit": "hooks", ".claude/hooks/guard.sh": "hooks", ".cursor/rules/style.mdc": "rules",
                          ".github/copilot-instructions.md": "instructions", "prompts/plan.md": "prompts",
                          "x/hooks/hooks.json": "hooks", ".mcp.json": "mcp", ".gitlab-ci.yml": "workflows",
                          ".forgejo/workflows/ci.yml": "workflows", "docs/workflows/notes.yml": None,
                          "p/.claude-plugin/plugin.json": "plugins", "src/main.py": None}.items():
            with self.subTest(path=rel):
                self.assertEqual(review.kind_of(rel), kind)

    def test_the_inventory_alone_prints_no_finding(self):
        self.full()
        code, out, _ = self.run_cli("--inventory", self.repo)
        self.assertEqual(code, 0)
        self.assertIn("| skills | 1 |", out)
        self.assertIn("release — `.claude/skills/release/SKILL.md`", out)
        self.assertNotIn("What is wrong", out)


class MeasuredFindingsTests(ReviewCase):
    def test_a_repository_with_nothing_has_one_finding_and_three_levels_not_measured(self):
        data, problems = review.build(self.repo)
        self.assertEqual(problems, [])
        found = [f for lvl in data["levels"] for f in lvl["findings"]]
        self.assertEqual([(f["id"], f["check"]) for f in found], [("1.P1.a", "L1.source"), ("3.P1.a", "L3.ci")])
        text = review.render(data)
        self.assertEqual(text.count(review.NOT_MEASURABLE[1:]), 3)
        self.assertIn("[measured: check L3.ci]\n  - fix: set up a minimal CI that runs the project's checks\nThe other checks of this level: nothing", text)
        self.assertIn("### Level 1 — Framed: not there at all (0 of 5)", text)

    def test_every_check_of_the_ladder_has_a_priority(self):
        ids = {c["id"] for num in (1, 2, 3, 4) for c in maturity.LEVEL_CHECKS[num](maturity_facts())}
        self.assertEqual(ids - set(review.CHECK_PRIORITY), set())
        self.assertEqual(set(review.CHECK_PRIORITY) - ids, set())

    def test_what_nobody_looked_at_is_not_called_a_defect(self):
        self.full()
        data, _ = review.build(self.repo)
        by_check = {f["check"]: f for lvl in data["levels"] for f in lvl["findings"]}
        self.assertEqual((by_check["L3.audit"]["priority"], by_check["L4.cut_the_agent"]["priority"]), ("P3", "P2"))
        self.assertIn("nobody has checked yet", by_check["L4.cut_the_agent"]["title"])

    def test_an_audit_with_an_urgent_finding_makes_a_p1(self):
        self.full()
        write(self.repo, ".harness/audit.json", json.dumps({
            "audit": {"date": "2026-01-02", "cut_the_agent_test": {"passed": False, "leaked_steps": 1}},
            "elements": [{"id": "x", "path": "AGENTS.md", "verdict": "PUSH_DOWN", "priority": "P1"}],
            "process_leaks": [{"rule": "r"}]}))
        data, _ = review.build(self.repo)
        by_check = {f["check"]: f for lvl in data["levels"] for f in lvl["findings"]}
        self.assertEqual(by_check["L3.audit"]["priority"], "P1")
        self.assertIn("1 urgent finding(s) open", by_check["L3.audit"]["title"])
        self.assertEqual(by_check["L4.cut_the_agent"]["priority"], "P1")

    def test_a_check_set_aside_is_not_a_finding(self):
        self.full()
        before = {f["check"] for lvl in review.build(self.repo)[0]["levels"] for f in lvl["findings"]}
        self.assertIn("L2.maintenance", before)
        write(self.repo, ".harness/config.json", json.dumps({"ignored_checks": {"L2.maintenance": {"reason": "no", "date": "2026-01-01"}}}))
        after = {f["check"] for lvl in review.build(self.repo)[0]["levels"] for f in lvl["findings"]}
        self.assertNotIn("L2.maintenance", after)

    def test_a_rule_enforced_by_a_missing_file_is_a_p1_with_its_line(self):
        self.full()
        os.remove(os.path.join(self.repo, "tools/check.py"))
        data, _ = review.build(self.repo)
        dangling = [f for f in data["levels"][0]["findings"] if f["check"] == "dangling"]
        self.assertEqual([(f["priority"], f["evidence"]) for f in dangling], [("P1", ["AGENTS.md:6"])])

    def test_what_only_time_brings_is_listed_apart_without_a_priority(self):
        self.full()
        write(self.repo, ".harness/harvest.json", json.dumps({"harvest": {"date": "2026-01-02"}, "signals": []}))
        data, _ = review.build(self.repo)
        waiting = [w["check"] for lvl in data["levels"] for w in lvl["waiting"]]
        if "L2.signal" in waiting:      # the harvest file was counted: the signal then only comes with time
            self.assertNotIn("L2.signal", [f["check"] for f in data["levels"][1]["findings"]])
        self.assertIn("L4.clean_prs", waiting)
        self.assertIn("comes with time, nothing to write", review.render(data, level=4))

    def test_the_review_writes_nothing_in_the_repository(self):
        self.full()
        before = snapshot(self.repo)
        for argv in ([self.repo], [self.repo, "--format", "json"], [self.repo, "--level", "2"], ["--inventory", self.repo]):
            self.assertEqual(self.run_cli(*argv)[0], 0)
        self.assertEqual(snapshot(self.repo), before)


def maturity_facts() -> dict:
    from harnesslib import facts
    with tempfile.TemporaryDirectory() as empty:
        return facts.collect(empty)


class ReadFindingsTests(ReviewCase):
    GOOD = {"level": 3, "priority": "P1", "title": "The generated client is only protected by a sentence",
            "evidence": ["AGENTS.md:7"], "why": "an agent edits it and the next build overwrites the fix", "fix": "a CI check"}

    def test_a_proven_finding_is_filed_under_its_level_with_a_handle(self):
        self.full()
        data, problems = review.build(self.repo, self.findings(self.GOOD))
        self.assertEqual(problems, [])
        mine = [f for f in data["levels"][2]["findings"] if f["source"] == "read"]
        self.assertEqual([(f["id"], f["evidence"]) for f in mine], [("3.P1.a", ["AGENTS.md:7"])])
        text = review.render(data)
        self.assertIn("**3.P1.a** The generated client is only protected by a sentence — AGENTS.md:7 [read]", text)
        self.assertIn("why it matters: an agent edits it", text)

    def test_a_finding_is_refused_for_each_thing_it_lacks(self):
        self.full()
        cases = {"level": ({"level": 5}, "`level` must be"), "bool level": ({"level": True}, "`level` must be"),
                 "priority": ({"priority": "high"}, "`priority` must be"), "title": ({"title": " "}, "`title` must be"),
                 "why": ({"why": ""}, "`why` must say"), "no evidence": ({"evidence": []}, "`evidence` must list"),
                 "missing file": ({"evidence": ["nope.md:1"]}, "does not exist"),
                 "line past the end": ({"evidence": ["AGENTS.md:999"]}, "names line 999"),
                 "outside": ({"evidence": ["../other/AGENTS.md"]}, "not a path inside the repository"),
                 "absolute": ({"evidence": ["/etc/passwd"]}, "not a path inside the repository"),
                 "not a string": ({"evidence": [3]}, "must be a path"),
                 "too many": ({"evidence": ["AGENTS.md:1"] * 7}, "keep at most 6"),
                 "float level": ({"level": 2.0}, "`level` must be"),
                 "the repository itself": ({"evidence": ["."]}, "not a path inside the repository"),
                 "a folder with a line": ({"evidence": ["tools:3"]}, "gives a line number to a folder"),
                 "a range past the end": ({"evidence": ["AGENTS.md:2-99999"]}, "names line 99999"),
                 "a newline": ({"evidence": ["AGENTS.md\nfoo"]}, "on one line"),
                 "the git folder": ({"evidence": [".git/config"]}, "not a path inside the repository"),
                 "two-line title": ({"title": "a\rb"}, "`title` must be")}
        for name, (change, said) in cases.items():
            with self.subTest(case=name):
                kept, problems = review.check_findings({"findings": [{**self.GOOD, **change}]}, self.repo)
                self.assertEqual(kept, [])
                self.assertIn(said, " ".join(problems))

    def test_the_command_and_the_grader_count_the_same_number_of_evidences(self):
        from harnesslib import fixtures
        self.assertEqual(review.MAX_EVIDENCE, fixtures.MAX_REVIEW_EVIDENCE)

    def test_what_is_not_text_is_refused_or_read_as_empty_never_raised(self):
        self.full()
        with open(os.path.join(self.repo, "logo.png"), "wb") as fh:
            fh.write(b"\xff\xfe\x00binary")
        os.symlink("/etc", os.path.join(self.repo, "out"))
        kept, problems = review.check_findings({"findings": [{**self.GOOD, "evidence": ["logo.png:1"]}]}, self.repo)
        self.assertIn("names line 1 of a file of 0 line(s)", " ".join(problems))
        kept, problems = review.check_findings({"findings": [{**self.GOOD, "evidence": ["out/hosts"]}]}, self.repo)
        self.assertIn("not a path inside the repository", " ".join(problems))
        bad = os.path.join(self.tmp.name, "bad.json")
        with open(bad, "wb") as fh:
            fh.write(b"\xff\xfe")
        code, _, err = self.run_cli(self.repo, "--findings", bad)
        self.assertEqual(code, 1)
        self.assertIn("not a readable JSON file", err)
        code, _, err = self.run_cli(self.repo, "--today", "nope")
        self.assertEqual(code, 2)
        self.assertIn("YYYY-MM-DD", err)

    def test_a_reason_on_several_lines_is_printed_on_one(self):
        self.full()
        data, _ = review.build(self.repo, self.findings({**self.GOOD, "why": "first\n- **1.P1.zz** forged [measured]"}))
        self.assertNotIn("\n- **1.P1.zz**", review.render(data))

    def test_one_bad_finding_refuses_the_whole_file(self):
        self.full()
        code, out, err = self.run_cli(self.repo, "--findings", self.findings(self.GOOD, {**self.GOOD, "evidence": ["gone.md"]}))
        self.assertEqual((code, out), (1, ""))
        self.assertIn("finding 2: the evidence gone.md names a file that does not exist", err)

    def test_a_file_that_is_not_a_findings_list_is_refused(self):
        for data in ([], {"findings": "x"}, {}):
            self.assertTrue(review.check_findings(data, self.repo)[1])
        self.assertEqual(review.check_findings({"findings": ["x"]}, self.repo)[1], ["finding 1: not an object"])

    def test_a_folder_and_a_line_range_are_evidence(self):
        self.full()
        kept, problems = review.check_findings({"findings": [{**self.GOOD, "evidence": ["tools", "AGENTS.md:6-7", ".claude/skills/release/SKILL.md"]}]}, self.repo)
        self.assertEqual((len(kept), problems), (1, []))

    def test_level_and_priority_cut_the_list_down_to_what_was_named(self):
        self.full()
        other = {**self.GOOD, "priority": "P2", "title": "Another one"}
        code, out, _ = self.run_cli(self.repo, "--findings", self.findings(self.GOOD, other), "--level", "3", "--priority", "P1")
        self.assertEqual(code, 0)
        self.assertIn("# To fix in demo: P1 of level 3 (1 finding(s))", out)
        self.assertIn("3.P1.a", out)
        self.assertNotIn("Another one", out)
        code, out, _ = self.run_cli(self.repo, "--level", "1", "--priority", "P1")
        self.assertIn("Nothing matches", out)

    def test_handles_go_past_the_alphabet(self):
        many = [dict(level=1, priority="P3", source="read") for _ in range(28)]
        review._number(many)
        self.assertEqual([many[0]["id"], many[25]["id"], many[26]["id"], many[27]["id"]], ["1.P3.a", "1.P3.z", "1.P3.aa", "1.P3.ab"])

    def test_an_urgent_finding_is_shown_even_in_a_level_that_is_folded(self):
        write(self.repo, "AGENTS.md", "# demo\n\nSome notes.\n")
        text = review.render(review.build(self.repo)[0])
        block = text.split("### Level 3")[1].split("### Level 4")[0]
        self.assertIn("**3.P1.a** there is no CI", block)
        self.assertIn("other thing(s) missing, none urgent", block)

    def test_a_check_set_aside_is_not_counted_as_in_place(self):
        write(self.repo, "AGENTS.md", "# demo\n\nSome notes.\n")
        write(self.repo, ".harness/config.json", json.dumps({"ignored_checks": {"L2.maintenance": {"reason": "no", "date": "2026-01-01"}}}))
        text = review.render(review.build(self.repo)[0])
        self.assertIn("### Level 2 — Looped: not there at all (0 of 4, 1 set aside by you)", text)

    def test_a_measured_finding_names_the_check_the_ignore_command_takes(self):
        write(self.repo, "AGENTS.md", "# demo\n\nSome notes.\n")
        self.assertIn("[measured: check L1.mode]", review.render(review.build(self.repo)[0]))

    def test_a_level_with_nothing_in_place_takes_one_line_unless_asked(self):
        write(self.repo, "AGENTS.md", "# demo\n\nSome notes.\n")
        data, _ = review.build(self.repo)
        text = review.render(data)
        self.assertIn("### Level 4 — Delegated: not there at all (0 of 5)\n4 thing(s) missing, none urgent", text)
        self.assertIn("**4.P2.a**", review.render(data, level=4))
        self.assertNotIn("### Level 1", review.render(data, level=4))

    def test_the_closing_lines_name_the_ways_out(self):
        self.full()
        text = review.render(review.build(self.repo)[0])
        for said in ("\"fix ", "guide me through the whole setup", "`harness-init`", "`harness-audit`", "Nothing is written"):
            self.assertIn(said, text)

    def test_the_json_carries_the_schema_and_the_selection(self):
        self.full()
        code, out, _ = self.run_cli(self.repo, "--format", "json", "--priority", "P2")
        data = json.loads(out)
        self.assertEqual((code, data["schema"]), (0, "harness-review/1"))
        self.assertTrue(data["selected"])
        self.assertTrue(all(f["priority"] == "P2" for f in data["selected"]))

    def test_a_path_that_is_not_a_folder_is_refused(self):
        code, _, err = self.run_cli(os.path.join(self.tmp.name, "absent"))
        self.assertEqual(code, 2)
        self.assertIn("is not a folder", err)


if __name__ == "__main__":
    unittest.main()
