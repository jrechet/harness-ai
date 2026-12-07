"""From a skill to a flow: what `flow check --strict`, `flow replay` and the `intake` template guarantee.

- `--strict` refuses a key the format does not read, which plain `flow check` ignores without a word: a
  `when` written on a step is never evaluated, a `command` never run.
- `flow replay` plays a recorded sequence of events on a team's own definition and stops at the first
  event whose answer is not the one the sequence expects: the tests of a team's state machine.
- `intake` is the shape of a ticket taken from a tracker: read it, assign it, check its type, ask its
  owner a question, then work."""
from __future__ import annotations

import contextlib
import copy
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from tests import flow_fixture_files as files  # noqa: E402
from harness import main as harness_main  # noqa: E402
from harnesslib import flow, flow_place  # noqa: E402

COST = {"dollars": 0.5, "minutes": 2}


def ev(number: int, kind: str, cost: dict | None = COST, at: tuple | None = None) -> dict:
    event = {"id": f"T-1:{number}:{kind}", "type": kind}
    if cost is not None:
        event["payload"] = dict(cost)
    if at:
        event["at"] = {"state": at[0], "visit": at[1]}
    return event


class InAFolder(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def path(self, name: str, content) -> str:
        full = os.path.join(self.tmp.name, name)
        with open(full, "w", encoding="utf-8") as fh:
            fh.write(content if isinstance(content, str) else json.dumps(content))
        return full

    def run_flow(self, *args: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = harness_main(["flow", *args])
        return code, out.getvalue(), err.getvalue()


class StrictCheckTests(InAFolder):
    def with_key(self, where: str, key: str, value="x") -> dict:
        definition = flow.new("intake")
        target = definition
        for part in where.split("."):
            target = target[int(part)] if part.isdigit() else target[part]
        target[key] = value
        return definition

    def test_plain_check_still_ignores_a_key_it_does_not_read_and_strict_refuses_it(self):
        path = self.path("flow.json", self.with_key("states.type_check", "when", "issuetype == 'Story'"))
        self.assertEqual(self.run_flow("check", path)[0], 0)
        code, out, _ = self.run_flow("check", path, "--strict", "--format", "json")
        self.assertEqual(code, 1)
        problems = json.loads(out)["problems"]
        self.assertEqual([(p["code"], p["where"]) for p in problems], [("unknown_key", "states.type_check.when")])
        self.assertIn('"when"', problems[0]["message"])
        self.assertIn("never evaluated", problems[0]["message"])

    def test_every_level_of_the_file_is_read(self):
        for where, key, expected in (("", "owner", "owner"), ("states.assign", "command", "states.assign.command"),
                                     ("states.type_check.on.right_type", "if", "states.type_check.on.right_type.if"),
                                     ("states.assign.writes.0", "who", "states.assign.writes[0].who"),
                                     ("budget", "tokens", "budget.tokens")):
            with self.subTest(key=key):
                definition = self.with_key(where, key) if where else {**flow.new("intake"), key: "x"}
                self.assertEqual([(p["code"], p["where"]) for p in flow.unknown_keys(definition)],
                                 [("unknown_key", expected)])

    def test_a_key_close_to_one_the_format_reads_is_named(self):
        definition = self.with_key("states.answer", "deadline_hour", 48)
        self.assertIn('Did you mean "deadline_hours"?', flow.unknown_keys(definition)[0]["message"])
        definition = self.with_key("states.answer", "question", "Go?")
        self.assertNotIn("Did you mean", flow.unknown_keys(definition)[0]["message"])

    def test_every_shipped_definition_passes_strict(self):
        definitions = {f"template:{kind}": flow.new(kind) for kind in flow.TEMPLATES}
        definitions.update({name: files.read_json(path) for name, path in files.definition_files().items()})
        for name, definition in definitions.items():
            with self.subTest(definition=name):
                self.assertEqual(flow.unknown_keys(definition), [])

    def test_strict_adds_nothing_to_a_file_that_is_not_a_flow_and_never_raises(self):
        for value in (None, [], "x", {}, {"states": 3}, {"states": {"a": 3}}, {"states": {"a": {"on": 4}}},
                      {"states": {"a": {"writes": [3, {"what": "w", "key": "k-{ticket}", "z": 1}]}}}):
            with self.subTest(value=repr(value)[:40]):
                self.assertIsInstance(flow.unknown_keys(value), list)
        path = self.path("list.json", "[]")
        code, out, _ = self.run_flow("check", path, "--strict", "--format", "json")
        self.assertEqual((code, [p["code"] for p in json.loads(out)["problems"]]), (1, ["malformed"]))

    def test_the_unknown_keys_come_after_the_other_problems(self):
        definition = self.with_key("states.assign", "command", "jira assign")
        del definition["budget"]
        codes = [p["code"] for p in flow.check(definition) + flow.unknown_keys(definition)]
        self.assertEqual(codes[-1], "unknown_key")
        path = self.path("flow.json", definition)
        problems = json.loads(self.run_flow("check", path, "--strict", "--format", "json")[1])["problems"]
        self.assertEqual([p["code"] for p in problems], codes)


def read_bytes(path: str) -> bytes:
    with open(path, "rb") as handle:
        return handle.read()


DEPTH = 600   # json reads it; a recursive copy or comparison of it does not fit in the default stack


class ReplayTests(InAFolder):
    def flow_file(self, definition: dict | None = None) -> str:
        return self.path("flow.json", definition or flow.new("intake"))

    def happy(self) -> dict:
        return {"about": "A story, the owner says go, the checks pass at the second round.", "start": "new",
                "events": [
                    {"event": ev(1, "ticket_read"), "expect": {"outcome": "moved", "reason": None, "state": "assign"}},
                    {"event": ev(2, "assigned"), "expect": {"outcome": "moved", "reason": None, "state": "type_check"}},
                    {"event": ev(3, "right_type"), "expect": {"outcome": "moved", "reason": None, "state": "question"}},
                    {"event": ev(4, "question_posted"), "expect": {"outcome": "moved", "reason": None, "state": "answer"}},
                    {"event": ev(5, "go", None), "expect": {"outcome": "moved", "reason": None, "state": "work"}},
                    {"event": ev(6, "work_written"), "expect": {"outcome": "moved", "reason": None, "state": "checks"}},
                    {"event": ev(7, "checks_failed"), "expect": {"outcome": "moved", "reason": None, "state": "work",
                                                                  "visits": {"work": 2}}},
                    {"event": ev(8, "work_written"), "expect": {"outcome": "moved", "reason": None, "state": "checks"}},
                    {"event": ev(9, "checks_passed"), "expect": {"outcome": "moved", "reason": None,
                                                                  "state": "draft_pr"}},
                    {"event": ev(10, "pr_opened"), "expect": {"outcome": "done", "reason": "stop_point",
                                                               "state": "done",
                                                               "spent": {"dollars": 4.5, "minutes": 18}}}]}

    def test_a_sequence_that_holds_passes_event_by_event(self):
        code, out, _ = self.run_flow("replay", self.flow_file(), self.path("seq.json", self.happy()))
        self.assertEqual(code, 0, out)
        self.assertIn("10 events, each answered as expected", out)
        self.assertIn("1. ticket_read: moved to assign", out)

    def test_the_first_event_answered_otherwise_is_named_with_what_was_expected_and_what_came(self):
        sequence = self.happy()
        sequence["events"][2]["event"] = ev(3, "wrong_type")
        code, out, _ = self.run_flow("replay", self.flow_file(), self.path("seq.json", sequence))
        self.assertEqual(code, 1)
        self.assertIn("Event 3 (wrong_type)", out)
        self.assertIn('state: expected "question", got "stopped"', out)
        self.assertIn('reason: expected null, got "wrong_type"', out)
        self.assertIn("The 7 events after it were not played.", out)
        document = json.loads(self.run_flow("replay", self.flow_file(), self.path("seq.json", sequence),
                                            "--format", "json")[1])
        self.assertEqual((document["passed"], document["failed_at"], len(document["events"])), (False, 3, 3))

    def test_each_expected_field_is_compared_when_it_is_written(self):
        for field, value, said in (("visits", {"work": 1}, "visits of work: expected 1, got 2"),
                                   ("spent", {"dollars": 1, "minutes": 1}, "spent: expected"),
                                   ("remaining", {"dollars": 0, "minutes": 0}, "remaining: expected"),
                                   ("over_budget", True, "over_budget: expected true, got false"),
                                   ("seen", [], "seen: expected [], got")):
            with self.subTest(field=field):
                sequence = self.happy()
                sequence["events"][6]["expect"][field] = value
                code, out, _ = self.run_flow("replay", self.flow_file(), self.path("seq.json", sequence))
                self.assertEqual(code, 1, out)
                self.assertIn(said, out)

    def test_a_refused_or_repeated_event_must_leave_the_run_as_it_was(self):
        sequence = self.happy()
        sequence["events"][1:] = [
            {"event": ev(1, "ticket_read"), "expect": {"outcome": "duplicate", "reason": "already_seen",
                                                       "state": "assign"}},
            {"event": ev(2, "go"), "expect": {"outcome": "refused", "reason": "event_not_expected", "state": "assign"}}]
        code, out, _ = self.run_flow("replay", self.flow_file(), self.path("seq.json", sequence))
        self.assertEqual(code, 0, out)

    def test_a_value_of_another_json_type_is_another_value(self):
        # 0 is not false, 1 is not true, "1" is not 1: what a reader of the file sees, the comparison sees.
        for field, value, said in (("over_budget", 0, "over_budget: expected 0, got false"),
                                   ("visits", {"assign": True}, "visits of assign: expected true, got 1"),
                                   ("visits", {"assign": "1"}, 'visits of assign: expected "1", got 1'),
                                   ("spent", {"dollars": 0.5, "minutes": True}, "spent: expected")):
            sequence = self.happy()
            sequence["events"] = sequence["events"][:1]
            sequence["events"][0]["expect"][field] = value
            with self.subTest(field=field, value=value):
                code, out, _ = self.run_flow("replay", self.flow_file(), self.path("seq.json", sequence))
                self.assertEqual(code, 1, out)
                self.assertIn(said, out)
        sequence = self.happy()
        sequence["events"] = sequence["events"][:1]
        sequence["events"][0]["expect"].update(spent={"dollars": 0.5, "minutes": 2.0}, over_budget=False)
        self.assertEqual(self.run_flow("replay", self.flow_file(), self.path("seq.json", sequence))[0], 0)

    def test_visits_must_name_steps_of_the_flow(self):
        for visits, said in ((None, '"visits"'), ({"wrok": 0}, '"wrok"')):
            sequence = self.happy()
            sequence["events"][0]["expect"]["visits"] = visits
            with self.subTest(visits=visits):
                code, out, err = self.run_flow("replay", self.flow_file(), self.path("seq.json", sequence))
                self.assertEqual((code, out), (2, ""), err)
                self.assertIn(said, err)

    def test_a_key_of_the_start_run_that_no_run_has_does_not_fail_a_repeated_event(self):
        run = {"state": "assign", "visits": {"intake": 1, "assign": 1}, "spent": {"dollars": 0, "minutes": 1},
               "seen": ["T-1:1:ticket_read"], "reason": None, "note": "saved by hand"}
        sequence = {"start": run, "events": [
            {"event": ev(1, "ticket_read"), "expect": {"outcome": "duplicate", "state": "assign"}},
            {"event": ev(9, "nonsense"), "expect": {"outcome": "refused", "state": "assign"}}]}
        code, out, _ = self.run_flow("replay", self.flow_file(), self.path("seq.json", sequence))
        self.assertEqual(code, 0, out)

    def test_a_start_run_nested_too_deep_is_refused_not_crashed(self):
        run = ('{"state": "assign", "visits": {"intake": 1, "assign": 1}, "spent": {"dollars": 0, "minutes": 1}, '
               '"seen": [], "reason": null, "note": ' + '{"x": ' * DEPTH + "{}" + "}" * DEPTH + "}")
        event = json.dumps({"event": ev(2, "assigned"), "expect": {"outcome": "moved", "state": "type_check"}})
        path = os.path.join(self.tmp.name, "seq.json")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write('{"start": ' + run + ', "events": [' + event + "]}")
        with open(path, encoding="utf-8") as handle:
            json.load(handle)
        code, out, err = self.run_flow("replay", self.flow_file(), path)
        self.assertEqual((code, out), (2, ""), err)
        self.assertNotIn("Traceback", err)

    def test_a_number_json_cannot_write_is_still_equal_to_itself_and_is_never_printed(self):
        # NaN is read by Python's json, never written by flow next: a run that holds one is left as it was,
        # and the JSON answer refuses to print what is not JSON.
        path = os.path.join(self.tmp.name, "seq.json")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write('{"start": {"state": "done", "visits": {}, "spent": {"dollars": NaN, "minutes": 0}, '
                         '"seen": [], "reason": "approved"}, "events": [{"event": {"id": "x1", "type": "go"}, '
                         '"expect": {"outcome": "refused", "reason": "run_ended", "state": "done"}}]}')
        code, out, _ = self.run_flow("replay", self.flow_file(), path)
        self.assertEqual(code, 0, out)
        code, out, err = self.run_flow("replay", self.flow_file(), path, "--format", "json")
        self.assertEqual((code, out), (2, ""), err)
        self.assertIn("NaN", err)

    def test_a_sequence_can_start_from_a_saved_run(self):
        run = {"state": "answer", "visits": {"intake": 1, "assign": 1, "type_check": 1, "question": 1, "answer": 1},
               "spent": {"dollars": 2, "minutes": 8}, "seen": ["a", "b", "c", "d"], "reason": None}
        sequence = {"start": run, "events": [
            {"event": ev(1, "deadline_passed", None, ("answer", 1)),
             "expect": {"outcome": "stopped", "reason": "deadline_passed", "state": "stopped"}}]}
        self.assertEqual(self.run_flow("replay", self.flow_file(), self.path("seq.json", sequence))[0], 0)

    def test_every_recorded_sequence_of_the_fixtures_replays_as_its_answer_key_says(self):
        for name, path in files.sequence_files().items():
            sequence = files.read_json(path)
            definition = files.sequence_definition(sequence, flow.new)
            mine = {key: value for key, value in sequence.items() if key not in ("definition", "override")}
            mine["events"] = [{"event": s["event"], "expect": s["expect"]} for s in sequence["events"]]
            with self.subTest(sequence=name):
                code, out, _ = self.run_flow("replay", self.flow_file(definition), self.path("seq.json", mine))
                self.assertEqual(code, 0, out)

    def test_a_sequence_it_cannot_read_is_refused_with_what_to_change(self):
        good = self.happy()
        for change, said in (
                (lambda s: s.update(definition="template:feature"), 'the key "definition"'),
                (lambda s: s.update(override={}), 'the key "override"'),
                (lambda s: s.pop("events"), '"events"'),
                (lambda s: s.update(events=[]), '"events"'),
                (lambda s: s.update(start="old"), '"start"'),
                (lambda s: s["events"][0].pop("expect"), "event 1"),
                (lambda s: s["events"][0]["expect"].pop("state"), '"state"'),
                (lambda s: s["events"][0]["expect"].update(staet="assign"), '"staet"'),
                (lambda s: s["events"][0].update(expected={}), '"expected"'),
                (lambda s: s.update(colour="red"), '"colour"')):
            sequence = copy.deepcopy(good)
            change(sequence)
            with self.subTest(said=said):
                code, out, err = self.run_flow("replay", self.flow_file(), self.path("seq.json", sequence))
                self.assertEqual((code, out), (2, ""), err)
                self.assertIn(said, err)

    def test_a_definition_that_does_not_hold_is_not_played(self):
        definition = flow.new("intake")
        del definition["budget"]
        code, out, _ = self.run_flow("replay", self.flow_file(definition), self.path("seq.json", self.happy()))
        self.assertEqual(code, 2)
        self.assertIn("budget", out)

    def test_nothing_is_written_and_the_files_are_left_as_they_were(self):
        flow_path, seq_path = self.flow_file(), self.path("seq.json", self.happy())
        before = {p: read_bytes(p) for p in (flow_path, seq_path)}
        self.run_flow("replay", flow_path, seq_path)
        self.assertEqual({p: read_bytes(p) for p in before}, before)
        self.assertEqual(sorted(os.listdir(self.tmp.name)), ["flow.json", "seq.json"])


class IntakeTemplateTests(InAFolder):
    def test_it_is_written_by_flow_new_and_holds_strictly(self):
        cwd = os.getcwd()
        self.addCleanup(os.chdir, cwd)
        os.chdir(self.tmp.name)
        self.assertEqual(self.run_flow("new", "intake")[0], 0)
        path = os.path.join(".harness", "flow", "intake.json")
        self.assertEqual(flow.load_definition(path), flow.new("intake"))
        self.assertEqual(self.run_flow("check", path, "--strict")[0], 0)

    def test_it_has_the_steps_of_a_ticket_taken_from_a_tracker_in_order(self):
        definition = flow.new("intake")
        self.assertEqual([(name, state["type"]) for name, state in definition["states"].items()],
                         [("intake", "code"), ("assign", "code"), ("type_check", "code"), ("question", "agent"),
                          ("answer", "gate"), ("work", "agent"), ("checks", "code"), ("draft_pr", "code"),
                          ("review", "gate")])
        self.assertEqual(definition["states"]["type_check"]["on"],
                         {"right_type": {"to": "question"}, "wrong_type": {"to": "stopped", "reason": "wrong_type"}})
        self.assertEqual(definition["states"]["answer"]["shows"], "the question")

    def test_only_the_judges_of_its_two_gates_are_left_to_the_team(self):
        definition = flow.new("intake")
        self.assertEqual(flow_place.waiting(definition), ["answer", "review"])
        for gate in ("answer", "review"):
            definition["states"][gate]["can_judge"] = "yes"
        self.assertTrue(flow_place.place(definition)["passed"])

    def test_it_says_where_a_run_stops_and_what_is_only_described(self):
        self.assertEqual(flow.stop_steps(flow.new("intake")), ["draft_pr"])
        self.assertEqual(flow.beyond_stop(flow.new("intake")), ["review"])
        code, out, err = self.run_flow("new", "intake", "--out", os.path.join(self.tmp.name, "i.json"))
        self.assertEqual(code, 0, err)
        line = [row for row in out.splitlines() if row.startswith("- draft_pr")][0]
        self.assertIn("a run stops here on purpose", line)


if __name__ == "__main__":
    unittest.main()
