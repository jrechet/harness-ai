# Audit file format

The audit is written once, as this JSON, to `.harness/audit.json`. `harness audit render` makes the report from it, in sections that do not move from one audit to the next: summary, map of the harness and nominal process, leaks and guarded rules, context cost, lines to remove and questions to the owner, findings by item (P1 first, KEEP last), remediation plan, what could not be checked. You do not write that report.

Write each value whole, in one sentence or two: the report cuts nothing short of 600 characters in a table and 4,000 elsewhere, and says when it did. Keep the keys exactly. A list with nothing in it is `[]`; a KEEP has `"priority": null`, written, not left out.

```json
{
  "audit": {
    "process": "<name>",
    "scope": "<repo/folders>",
    "date": "<YYYY-MM-DD>",
    "health_score": 0,
    "summary": "<one sentence: is the agent an accelerator or a pillar?>",
    "cut_the_agent_test": { "passed": false, "leaked_steps": 0 }
  },
  "elements": [
    {
      "id": "<slug>",
      "path": "<path>",
      "declared_layer": "L1|L2|L3|L4",
      "actual_layer": "L1|L2|L3|L4|MIXED",
      "called_by": ["<id>"],
      "calls": ["<id>"],
      "verdict": "KEEP|INLINE|PUSH_DOWN|PROMOTE|MERGE|SPLIT|BLOCK|REMOVE",
      "priority": "P1|P2|P3|null",
      "does": "<what it does today, one sentence>",
      "finding": "<one sentence: the problem, or for a KEEP why it is in its place>",
      "evidence": ["<path:line>"],
      "target": "<one sentence>",
      "check": "<one sentence>"
    }
  ],
  "process_steps": [
    { "step": "<a step of the nominal process, in order>", "carried_by": "<item id, and its layer>", "checked_by_code": false, "dry_run": false }
  ],
  "process_leaks": [
    { "rule": "<rule or step>", "told_in": "<path:line>", "if_skipped": "<consequence>", "belongs_in": "L3|L4", "guard_tool": "<target tool>" }
  ],
  "guarded_rules": [
    { "rule": "<rule>", "told_in": "<path:line>", "guarded_by": "<path of the linter/test/gate>" }
  ],
  "removals": [
    { "path": "<file>", "line": 0, "text": "<the quoted line, shortened if long>", "reason": "useless|harmful|outdated", "evidence": "<where it is discoverable, what contradicts it, what dates it>", "ask_owner": false }
  ],
  "removal_summary": "<one sentence: how many lines before, how many after, which must absolutely be kept>",
  "owner_questions": ["<question, with why it is asked and the proposed default>"],
  "instruction_files": [
    { "path": "<path>", "loaded_lines": 0, "loaded_when": "<every session | when a file under … is touched>", "instruction_pct": 0, "reference_pct": 0, "noise_pct": 0, "justified_rules": true, "maintenance_clause": true, "justification": "<one sentence: do the rules say why, do they cite their incident?>" }
  ],
  "remediation": [
    {
      "order": 1,
      "priority": "P1",
      "verdict": "PUSH_DOWN",
      "element": "<id>",
      "action": "<one sentence>",
      "depends_on": [],
      "check": "<one sentence>",
      "needs_human_approval": true
    }
  ],
  "unverified": ["<text>"]
}
```

What goes where:
- `elements`: every inventoried item, one verdict each. `evidence` is `path:line`. A KEEP needs only its `finding`, one sentence.
- `process_steps`: the nominal process walked for the "cut the agent" test, step by step. Each step that exists only in a prompt is also a `process_leaks` entry.
- `process_leaks`: the mandatory rules and steps that live only in a prompt, a SKILL.md or an AGENTS.md, with what happens if the agent skips them and the tool that should hold them (a CLI subcommand, a lint rule, an architecture test, a PR gate).
- `guarded_rules`: the rules that do have their guardrail, with its path: the healthy part, which says what can be shortened in the instruction files.
- `removals`: the result of the relevance review, one entry per line or homogeneous block, with its reason. An outdated line is a question: `ask_owner` is true and the question is in `owner_questions`, with why it is asked and the proposed default.
- `instruction_files`: one entry per instruction file in scope, with the share of instruction, reference and noise.
- `remediation`: ordered by priority, then by dependency. A BLOCK or a deletion has `needs_human_approval: true`.
- `unverified`: missing files, unreadable workflows, tests that could not run, assumptions made.

`health_score` is 100, minus 25 per P1, minus 8 per P2, minus 2 per P3, floored at 0; a failed "cut the agent" test caps it at 60. Lines to remove do not count one by one: the verdict of the file carrying them does. `harness audit render` computes it and says when the file carries another figure.

`harness audit check <file>` refuses this block when `audit.date` is not a day, when `elements` is empty, when an element lacks its `path`, its `verdict` or its `priority` (written `null`, not left out, for a KEEP), when `process_leaks` is not a list, or when `cut_the_agent_test.passed` is `true` while `process_leaks` is not empty: the test cannot pass while a mandatory step lives only in a prompt. `harness status` does not count a file the check refuses.
