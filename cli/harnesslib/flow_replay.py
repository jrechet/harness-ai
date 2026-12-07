"""`flow replay`: plays a recorded sequence of events on a team's own definition, and stops at the first
event whose answer is not the one the sequence expects. These are the tests of a team's state machine.

A sequence is the format of fixtures/flow/sequences, without the keys that name another definition:

    {"about": "what this ticket shows", "start": "new" | <a run, as --save-run writes it>,
     "events": [{"event": <an event, as flow next reads it>,
                 "expect": {"outcome": "...", "reason": "..." | null, "state": "...",
                            "visits": {...}, "spent": {...}, "remaining": {...}, "over_budget": bool,
                            "seen": [...]}, "note": "..."}]}

`outcome` and `state` are needed; `reason` and the others are compared when they are written; `visits`
names only the steps it cares about. The definition is the file given, never one the sequence names.
Nothing is run, written or read from a clock: each event goes through `flow.next_state`, the same
function `flow next` calls."""
from __future__ import annotations

import copy
from typing import Any

from . import flow

SEQUENCE_KEYS = ("about", "start", "events")
ENTRY_KEYS = ("event", "expect", "note")
EXPECT_KEYS = ("outcome", "reason", "state", "visits", "spent", "remaining", "over_budget", "seen")
NEEDED = ("outcome", "state")
NAMES_ANOTHER = ("definition", "override")
UNCHANGED = ("duplicate", "refused")   # outcomes that must leave the run as it was given


def _entry_fault(number: int, entry: Any) -> str | None:
    if not isinstance(entry, dict):
        return f"event {number} of \"events\" is not an object with \"event\" and \"expect\""
    for key in entry:
        if key not in ENTRY_KEYS:
            return f'event {number} has the key "{key}", which a sequence does not read (it reads ' \
                   f'{", ".join(ENTRY_KEYS)})'
    expect = entry.get("expect")
    if "event" not in entry or not isinstance(expect, dict):
        return f'event {number} needs "event" and "expect", an object'
    for key in expect:
        if key not in EXPECT_KEYS:
            return f'the "expect" of event {number} has the key "{key}", which is not compared (the keys are ' \
                   f'{", ".join(EXPECT_KEYS)})'
    for key in NEEDED:
        if key not in expect:
            return f'the "expect" of event {number} needs "{key}"'
    visits = expect.get("visits")
    if visits is not None and not isinstance(visits, dict):
        return f'the "visits" of event {number} is not an object: step name → count'
    return None


def sequence_fault(sequence: Any) -> str | None:
    """Why a sequence cannot be played, in words; None when it can."""
    if not isinstance(sequence, dict):
        return "a sequence is one JSON object with \"start\" and \"events\""
    for key in sequence:
        if key in NAMES_ANOTHER:
            return f'the sequence has the key "{key}": replay plays the definition you give, never one the ' \
                   "sequence names. Remove the key, and apply what it changes to the definition file"
        if key not in SEQUENCE_KEYS:
            return f'the sequence has the key "{key}", which a sequence does not read (it reads ' \
                   f'{", ".join(SEQUENCE_KEYS)})'
    start = sequence.get("start")
    if start != "new" and not isinstance(start, dict):
        return '"start" must be "new" (the first event of a ticket) or a run, as flow next --save-run writes it'
    events = sequence.get("events")
    if not isinstance(events, list) or not events:
        return '"events" must be a list of at least one {"event": …, "expect": …}'
    for number, entry in enumerate(events, 1):
        fault = _entry_fault(number, entry)
        if fault:
            return fault
    return None


def differences(given_run: Any, answer: dict[str, Any], expect: dict[str, Any]) -> list[str]:
    """What the answer of `next_state` does not do that the sequence expects, one phrase each."""
    run, found = answer["run"], []

    def differ(what: str, wanted: Any, got: Any) -> None:
        if wanted != got:
            found.append(f"{what}: expected {wanted}, got {got}")

    differ("outcome", expect["outcome"], answer["outcome"])
    if "reason" in expect:
        differ("reason", expect["reason"], answer["reason"])
    differ("state", expect["state"], run.get("state") if isinstance(run, dict) else None)
    if answer["outcome"] in UNCHANGED and run != given_run:
        found.append(f"the run: a {answer['outcome']} event must leave it as it was, and it changed")
    visits = run.get("visits") if isinstance(run, dict) and isinstance(run.get("visits"), dict) else {}
    for state, count in (expect.get("visits") or {}).items():
        differ(f"visits of {state}", count, visits.get(state, 0))   # a step never entered may be absent
    for key in ("spent", "seen"):
        if key in expect:
            differ(key, expect[key], run.get(key) if isinstance(run, dict) else None)
    for key in ("remaining", "over_budget"):
        if key in expect:
            differ(key, expect[key], answer.get(key))
    return found


def replay(definition: dict[str, Any], sequence: dict[str, Any]) -> dict[str, Any]:
    """Each event of the sequence through `next_state`, in order, until the first that differs. The
    definition must hold (`flow.check` empty) and the sequence must be readable (`sequence_fault` None)."""
    run = flow.new_run(definition) if sequence["start"] == "new" else copy.deepcopy(sequence["start"])
    played, failed_at = [], None
    for number, entry in enumerate(sequence["events"], 1):
        given = copy.deepcopy(run)
        answer = flow.next_state(definition, run, entry["event"])
        found = differences(given, answer, entry["expect"])
        event = entry["event"] if isinstance(entry["event"], dict) else {}
        played.append({"number": number, "id": event.get("id"), "type": event.get("type"),
                       "outcome": answer["outcome"], "reason": answer["reason"],
                       "state": answer["run"].get("state") if isinstance(answer["run"], dict) else None,
                       "matched": not found, "differences": found})
        if found:
            failed_at = number
            break
        run = answer["run"]
    return {"passed": failed_at is None, "failed_at": failed_at, "count": len(sequence["events"]),
            "events": played, "run": run}


def render(result: dict[str, Any]) -> str:
    lines = []
    for event in result["events"]:
        if event["matched"]:
            where = f"moved to {event['state']}" if event["outcome"] == "moved" else \
                f"{event['outcome']} ({event['reason']})" if event["outcome"] in flow.ENDED else \
                f"{event['outcome']} ({event['reason']}), still at {event['state']}"
            lines.append(f"{event['number']}. {event['type']}: {where}")
            continue
        lines.append(f"Event {event['number']} ({event['type']}) is not answered as the sequence expects:")
        lines += [f"- {difference}" for difference in event["differences"]]
    if result["passed"]:
        count = result["count"]
        lines.append(f"{count} event{'s' if count != 1 else ''}, each answered as expected.")
    else:
        after = result["count"] - result["failed_at"]
        if after:
            lines.append(f"The {after} event{'s' if after != 1 else ''} after it {'were' if after != 1 else 'was'} "
                         "not played.")
    return "\n".join(lines) + "\n"
