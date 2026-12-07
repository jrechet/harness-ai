# From a skill to a state machine: a Jira ticket, step by step

Date: 2026-12-07. This page is for a team that has a skill (a SKILL.md) that takes a ticket through a few steps, and wants the order of those steps held by code, in a real state machine, with the model doing only the steps that need judgement.

Short answer: harness-ai writes the state machine as a file, checks it before anything runs, replays recorded tickets on it, and says where each step belongs. It does not run it. Your own program receives each event (a Jira webhook, the end of a CI job, an answer), asks `harness flow next` what happens, and does the step itself. The part that runs steps is not built (section 6).

## 1. Why the order of steps leaves the skill

A skill is text: the model reads "check the ticket is a Story before you start" and usually does. Usually is the problem. Once the steps are a file a program reads, the order, the number of retries, the budget of one ticket and the questions to a person are held by that program, whatever the model does inside a step. The skill keeps what needs judgement: writing the question, doing the work.

The rule behind it is the one this repository applies to itself: what must be guaranteed goes into code, the text calls the code.

## 2. The example: from the sentences of a skill to the states of a flow

A skill a team could have, in six sentences:

> 1. Read the Jira ticket. 2. Assign it to the person on duty. 3. If it is not a Story, stop. 4. Ask the reporter the question the work depends on, and wait for the answer. 5. Do the work on a branch and run the checks. 6. Open a draft pull request.

Each sentence becomes one or two states. The template `intake` is that skill, already cut, with one step the skill leaves unsaid: a person reviews the pull request. A run stops on purpose once the draft pull request is open; the review is written down but not run, until the team moves the stop point later (`stop_at`).

| Sentence | State | Who does it | Events, and where they lead |
|---|---|---|---|
| 1 | `intake` | a program | `ticket_read` → `assign` · `not_eligible` → stopped |
| 2 | `assign` | a program | `assigned` → `type_check` |
| 3 | `type_check` | a program | `right_type` → `question` · `wrong_type` → stopped |
| 4 | `question` | an agent | `question_posted` → `answer` |
| 4 | `answer` | a person decides | `go` → `work` · `not_now` → stopped |
| 5 | `work` | an agent, at most 3 rounds, checks its facts first | `work_written` → `checks` · `premise_changed` → stopped |
| 5 | `checks` | a program | `checks_passed` → `draft_pr` · `checks_failed` → `work` |
| 6 | `draft_pr` | a program | `pr_opened` → `review`, and the run stops there on purpose |
| after | `review` | a person decides | `approved` → done · `changes_requested` → `work` |

Three translations every skill needs:

- **"If it is a Story" is two events, not a condition.** The format has no expressions. The program that reads the type sends `right_type` or `wrong_type`; the flow only says where each leads. A key such as `"when": "type == Story"` is ignored by the format: `flow check --strict` refuses it (section 3).
- **"Ask and wait" is an agent, then a gate.** The agent writes the question; the gate is the person who answers, with a deadline (72 hours) and what they are shown (the question). The answer reaches the flow as an event (`go`, `not_now`). Its text stays where it was written, on the ticket: the step `work` reads it there, and checks the ticket has not moved since.
- **A step after a wait checks its facts.** Between the question and the answer, someone may have changed the ticket. `work` has `checks_premise`: its first act is to look, and it can say `premise_changed`.

## 3. Write it and check it

```
python3 cli/harness.py flow new intake --out .harness/flow/intake.json
python3 cli/harness.py flow check --strict .harness/flow/intake.json
```

Edit the file with your names ([flow-format.md](flow-format.md), key by key): Jira in the sentences, the person on duty, who answers the question. `flow check` refuses a flow that could loop, wait or spend without end. `--strict` also refuses a key the format does not read, such as `when`, `command` or `if`: without it such a key is silently ignored, and a reader believes a condition is checked when nothing reads it. The skill `flow-map` does these steps with you, starting from your SKILL.md.

`flow place .harness/flow/intake.json` then says where each step lives: each gate (the answer, the review) waits until its judge says they can judge what they are shown (`can_judge`), a question the skill `flow-place` asks them.

## 4. Replay recorded tickets: the tests of your flow

A sequence is one ticket, event by event, with what each event must give. `flow replay` plays it on your file and stops at the first answer that differs.

```json
{"about": "a Bug sent to a flow that takes Stories: the run stops at the type check", "start": "new",
 "events": [
  {"event": {"id": "J-7:intake:1:ticket_read", "type": "ticket_read", "payload": {"dollars": 0, "minutes": 1}},
   "expect": {"outcome": "moved", "state": "assign"}},
  {"event": {"id": "J-7:assign:1:assigned", "type": "assigned", "payload": {"dollars": 0, "minutes": 1}},
   "expect": {"outcome": "moved", "state": "type_check"}},
  {"event": {"id": "J-7:type_check:1:wrong_type", "type": "wrong_type", "payload": {"dollars": 0, "minutes": 1}},
   "expect": {"outcome": "stopped", "reason": "wrong_type", "state": "stopped"}}]}
```

```
python3 cli/harness.py flow replay .harness/flow/intake.json .harness/flow/sequences/wrong-type.json
```

Exit 0: every event answered as expected. Exit 1: the first event that differs is named, with what was expected and what came. Exit 2: a file that cannot be read, or a flow `flow check` refuses. `outcome` and `state` are needed in each `expect`; `reason`, `visits`, `spent`, `remaining`, `over_budget` and `seen` are compared when written, as JSON values (`true` is not `1`). A step named under `visits` must be a step of the flow. Keep one sequence per path that matters (the happy path, the wrong type, the answer "not now", the checks failing three times) and run them in your CI: a change to the file that breaks a path fails there.

## 5. How your code calls it

Your program is the loop. For each event of a ticket:

1. Build the event: `{"id": "<ticket>:<step>:<round>:<what happened>", "type": "<event>", "payload": {"dollars": <cost>, "minutes": <time>}}`. The payload is needed when a program or agent step ends; 0 is a cost.
2. Ask what happens: `python3 cli/harness.py flow next .harness/flow/intake.json --event event.json --run run.json --save-run run.json --format json` (`--new` instead of `--run` for the first event of a ticket). Or, from Python, `flow.next_state(definition, run, event)` from `cli/harnesslib/flow.py`, the same pure function: no clock, no file, no network.
3. Read the answer: `outcome` (`moved`, `done`, `stopped`, `duplicate`, `refused`), `run.state`, what is left of the budget. Exit 1 means refused or stopped.
4. Do the step `run.state` names, yourself: for `assign`, your call to Jira; for `question` and `work`, your agent with the step's sentence (for example `claude -p`); for `answer`, nothing: the step `question` already put the question on the ticket; you wait for the reporter's answer, which comes back as the next event (`go`, `not_now`, or `deadline_passed` with `"at": {"state": "answer", "visit": 1}` when your program sees the 72 hours pass).
5. Keep `run.json` for the ticket, where your program finds it again: a file, a field on the ticket. The same event delivered twice is counted once (`duplicate`).

The [format page](flow-format.md#trying-it-by-hand-events-and-the-run) gives the event keys in full.

## 6. Where harness-ai stops

Built, on paper: the file, its check (`--strict` included), where each step belongs (`flow place`), the level (`flow status --map`), one event at a time (`flow next`), recorded tickets replayed (`flow replay`).

Not built, and yours today:

- Running a step: no command calls Jira, starts an agent or posts a question. The run side is epic 3 of the study (issue 145), waiting on the owner.
- Time: nothing reads a clock. A gate's 72 hours is a number in the file; your program sends `deadline_passed` when it passes.
- Jira itself: reach it through an MCP server or its REST API from your program. `harness-design` places that piece in your repository.
- Conditions on a value (a priority above 2), counters that reset, a sub-flow, one ticket across several repositories: the format has none of them.
- The text of an answer, the history of a run: the run keeps the step, the counts, the spending and the events already seen, not what was said.

## 7. What this page does not prove

Nothing here ran on a real Jira. The template `intake` is the example above written as a file; its budget (10 dollars, 120 minutes), its cap of 3 rounds and its 72 hours are starting values, not measured costs, and the judges of its two gates are the template's wording, not a person of your team. Replaying a sequence proves the file answers each event as the sequence says, not that the steps behind it work.
