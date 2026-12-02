"""`harness audit render`: the report of an audit, written by code from the file the audit hands in.

An audit used to be written twice by the model: once as a Markdown report, once as the JSON `harness
status` reads. Both said the same thing, and the second half of the output cost as much as the first.
The audit now writes its findings once, as data (`.harness/audit.json`); this command lays them out in
the fixed sections of the report. Same file, same report: two audits compare section by section, and no
sentence of the report can disagree with the data.

The health score is computed here, by the formula the report states, and the command says so when the
file carries another figure. Python 3.10+, standard library only."""
from __future__ import annotations

import argparse
import os
import sys
from typing import Any

from . import shape

PRIORITY_ORDER = {"P1": 0, "P2": 1, "P3": 2}
P1_COST, P2_COST, P3_COST, FAILED_CUT_CAP = 25, 8, 2, 60
MAX_CELL = 600        # one cell of a table
MAX_PROSE = 4000      # one sentence outside a table: a question, a problem, an action
QUOTES = "'" * 3      # what a code fence becomes: a value never opens a block
SCORE_RULE = (f"100, minus {P1_COST} per P1, minus {P2_COST} per P2, minus {P3_COST} per P3, floored at 0; a failed "
              f"\"cut the agent\" test caps it at {FAILED_CUT_CAP}")
VERDICT_PLAIN = {
    "KEEP": "right place, right scope",
    "INLINE": "too small to stand alone: fold it into what calls it",
    "PUSH_DOWN": "move it from written text into code that enforces it",
    "PROMOTE": "give the decision back to the agent: code froze a judgement",
    "MERGE": "a duplicate: merge it with its twin",
    "SPLIT": "it mixes several roles: separate them",
    "BLOCK": "dangerous or dead: remove or neutralise it first",
    "REMOVE": "an instruction that no longer changes what the agent does",
}


def _dicts(value: Any) -> list[dict]:
    return [v for v in value if isinstance(v, dict)] if isinstance(value, list) else []


class _Cuts:
    """How many values were too long to be written whole: the report says so, it does not cut in silence."""
    count = 0


def _text(value: Any, default: str = "", limit: int = MAX_PROSE) -> str:
    """One value as one line of a report: no line break, no table bar, nothing that opens a block (a code
    fence, an HTML comment), bounded. A value cut is counted."""
    if value is None or value == "" or value == []:
        return default
    if isinstance(value, bool):
        return "yes" if value else "no"
    if isinstance(value, list):
        value = ", ".join(str(v) for v in value)
    said = " ".join(str(value).split()).replace("|", "\\|").replace("`" * 3, QUOTES).replace("~~~", QUOTES).replace("<!--", "&lt;!--")
    if len(said) <= limit:
        return said
    _Cuts.count += 1
    return said[:limit - 1] + "…"


def _key(value: Any) -> str | None:
    """A value used to look something up: a string, or nothing. A list written where one name was
    expected is shown as it is, and matches nothing."""
    return value if isinstance(value, str) else None


def _order(row: dict) -> int:
    return row["order"] if isinstance(row.get("order"), int) and not isinstance(row.get("order"), bool) else 10 ** 6


def health_score(data: dict) -> int:
    """The score the report states, from the priorities of the elements and the "cut the agent" test."""
    counts = {p: sum(1 for e in _dicts(data.get("elements")) if _key(e.get("priority")) == p) for p in PRIORITY_ORDER}
    score = max(0, 100 - P1_COST * counts["P1"] - P2_COST * counts["P2"] - P3_COST * counts["P3"])
    meta = data.get("audit") if isinstance(data.get("audit"), dict) else {}
    cut = meta.get("cut_the_agent_test") if isinstance(meta.get("cut_the_agent_test"), dict) else {}
    return min(score, FAILED_CUT_CAP) if cut.get("passed") is False else score


def _table(header: list[str], rows: list[list[Any]]) -> list[str]:
    if not rows:
        return ["None"]
    return ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)] + \
           ["| " + " | ".join(_text(c, "—", MAX_CELL) for c in row) + " |" for row in rows]


def render(data: dict) -> str:
    """The report in its fixed sections. A section with nothing in it says "None": the titles do not
    move from one audit to the next."""
    meta = data.get("audit") if isinstance(data.get("audit"), dict) else {}
    cut = meta.get("cut_the_agent_test") if isinstance(meta.get("cut_the_agent_test"), dict) else {}
    elements = _dicts(data.get("elements"))
    leaks, guarded = _dicts(data.get("process_leaks")), _dicts(data.get("guarded_rules"))
    removals, remediation = _dicts(data.get("removals")), _dicts(data.get("remediation"))
    _Cuts.count = 0
    known = {e["id"] for e in elements if isinstance(e.get("id"), str) and e["id"]}
    score = health_score(data)
    stated = meta.get("health_score")
    p1 = [e for e in elements if _key(e.get("priority")) == "P1"]
    out = [f"# Harness audit — {_text(meta.get('process'), 'unnamed process')}", "",
           f"**Scope**: {_text(meta.get('scope'), 'not given')} · **Date**: {_text(meta.get('date'), 'not given')} · "
           f"**Items inventoried**: {len(elements)}", "",
           "## 1. Summary", "",
           f"- **Health score**: {score}" + (f" — {_text(meta.get('summary'))}" if meta.get("summary") else "")]
    if wrong_score(data):
        out.append(f"  - The file says {_text(stated, 'nothing')}; the score is computed as: {SCORE_RULE}. Correct `audit.health_score`.")
    passed = cut.get("passed")
    out += [f"- **\"Cut the agent\" test result**: {'PASSED' if passed is True else 'FAILED' if passed is False else 'not stated'}"
            f" — {len(leaks)} process step(s) exist only in prompts.",
            f"- **Blocking issues (P1)**: {len(p1)}", "- **The three actions that change things most**:"]
    first = sorted(remediation, key=_order)[:3]
    out += [f"  {i}. {_text(r.get('action'), 'no action written')}" for i, r in enumerate(first, 1)] or ["  None"]
    out += ["", f"The score is computed as: {SCORE_RULE}.", "", "## 2. Map of the harness", ""]
    out += _table(["#", "Item", "Path", "Declared layer", "Actual layer", "Called by", "Calls"],
                  [[i, e.get("id"), e.get("path"), e.get("declared_layer"), e.get("actual_layer"), e.get("called_by"), e.get("calls")]
                   for i, e in enumerate(elements, 1)])
    out += ["", "The nominal process, step by step:", ""]
    out += _table(["Process step", "Carried by", "Checked by code?", "Dry-run?"],
                  [[s.get("step"), s.get("carried_by"), s.get("checked_by_code"), s.get("dry_run")]
                   for s in _dicts(data.get("process_steps"))])
    out += ["", "## 3. Leaks: rules and steps told without enforcement", ""]
    out += _table(["Rule or step", "Told in", "If skipped", "Belongs in", "With which tool"],
                  [[l.get("rule"), l.get("told_in"), l.get("if_skipped"), l.get("belongs_in"), l.get("guard_tool")] for l in leaks])
    out += ["", "Rules that do have their guardrail:", ""]
    out += [f"- {_text(g.get('rule'), 'unnamed rule')} ({_text(g.get('told_in'), 'place not given')}) — enforced by "
            f"`{_text(g.get('guarded_by'), 'not given').replace('`', '')}`" for g in guarded] or ["None"]
    out += ["", "## 3b. Context cost", ""]
    files = _dicts(data.get("instruction_files"))
    out += _table(["File", "Lines loaded (with includes)", "Loaded when", "Instruction %", "Reference %", "Noise %", "Rules justified?",
                   "Maintenance clause?"],
                  [[f.get("path"), f.get("loaded_lines"), f.get("loaded_when"), f.get("instruction_pct"), f.get("reference_pct"),
                    f.get("noise_pct"), f.get("justified_rules"), f.get("maintenance_clause")] for f in files])
    out += [f"- `{_text(f.get('path'), '?').replace('`', '')}`: {_text(f.get('justification'))}" for f in files if f.get("justification")]
    out += ["", "## 3c. Lines to remove", ""]
    order = {"harmful": 0, "useless": 1, "outdated": 2}
    out += _table(["File:line", "Text", "Reason", "Proof", "Question to the owner?"],
                  [[f"{_text(r.get('path'), '?')}:{_text(r.get('line'), '?')}", r.get("text"), r.get("reason"), r.get("evidence"),
                    bool(r.get("ask_owner"))] for r in sorted(removals, key=lambda r: order.get(_key(r.get("reason")), 3))])
    if data.get("removal_summary"):
        out += ["", _text(data.get("removal_summary"))]
    questions = [q for q in data.get("owner_questions") or [] if isinstance(q, str) and q.strip()] \
        if isinstance(data.get("owner_questions"), list) else []
    out += ["", "**Questions to the owner**", ""]
    out += [f"{i}. {_text(q)}" for i, q in enumerate(questions, 1)] or ["None"]
    out += ["", "## 4. Findings by item", ""]
    flagged = sorted((e for e in elements if e.get("verdict") != "KEEP"),
                     key=lambda e: PRIORITY_ORDER.get(_key(e.get("priority")), 3))
    for e in flagged:
        verdict = _text(e.get("verdict"), "?")
        out += [f"### [{verdict}] [{_text(e.get('priority'), '—')}] {_text(e.get('id'), 'unnamed')} — {_text(e.get('path'), 'no path')}",
                f"- **Verdict in plain words**: {VERDICT_PLAIN.get(_key(e.get('verdict')), 'not a verdict of the report')}"]
        if e.get("does"):
            out.append(f"- **Does today**: {_text(e.get('does'))}")
        out += [f"- **Problem**: {_text(e.get('finding'), 'not written')} (proof: {_text(e.get('evidence'), 'none given')})",
                f"- **Must become**: {_text(e.get('target'), 'not written')}",
                f"- **Check criterion**: {_text(e.get('check'), 'not written')}", ""]
    kept = [e for e in elements if e.get("verdict") == "KEEP"]
    out += [f"### [KEEP] {_text(e.get('id'), 'unnamed')} — {_text(e.get('path'), 'no path')}\n- {_text(e.get('finding'), 'Right place, right scope.')}\n"
            for e in kept]
    if not flagged and not kept:
        out.append("None")
    out += ["## 5. Remediation plan", ""]
    out += _table(["Order", "Priority", "Verdict", "Item", "Action", "Depends on", "Check", "Human approval required"],
                  [[r.get("order"), r.get("priority"), r.get("verdict"),
                    r.get("element") if _key(r.get("element")) in known or not known else f"{_text(r.get('element'), '?')} (not in the map)",
                    r.get("action"), r.get("depends_on"), r.get("check"), bool(r.get("needs_human_approval"))]
                   for r in sorted(remediation, key=_order)])
    unverified = [u for u in data.get("unverified") or [] if isinstance(u, str) and u.strip()] \
        if isinstance(data.get("unverified"), list) else []
    out += ["", "## 6. What the audit could not check", ""]
    out += [f"- {_text(u)}" for u in unverified] or ["None"]
    if _Cuts.count:
        out += ["", f"{_Cuts.count} value(s) were longer than this report writes ({MAX_CELL} characters in a table, {MAX_PROSE} "
                "elsewhere) and end with \"…\": the audit file holds them whole."]
    return "\n".join(out) + "\n"


def wrong_score(data: dict) -> bool:
    """The file states a score that is not the computed one, or states none: `harness status` publishes
    the file's figure, so the two must agree."""
    meta = data.get("audit") if isinstance(data.get("audit"), dict) else {}
    stated = meta.get("health_score")
    return isinstance(stated, bool) or not isinstance(stated, (int, float)) or stated != health_score(data)


def build_parser(parser: argparse.ArgumentParser) -> argparse.ArgumentParser:
    parser.add_argument("file", help="the audit file, usually <repo>/.harness/audit.json")
    parser.add_argument("--out", help="write the report to this file instead of printing it")
    return parser


def main(args: argparse.Namespace) -> int:
    if not os.path.isfile(args.file):
        print(f"harness audit render: {args.file} is not a file", file=sys.stderr)
        return 2
    data, problem = shape.load(args.file)
    if problem:
        print(f"harness audit render: {problem}", file=sys.stderr)
        return 2
    problems = shape.check_audit(data)
    if problems:
        print("harness audit render: the file does not pass `harness audit check`, no report is written from it:", file=sys.stderr)
        for p in problems:
            print(f"- {p}", file=sys.stderr)
        return 1
    report = render(data)
    if args.out and os.path.exists(args.out) and os.path.samefile(args.out, args.file):
        print("harness audit render: --out is the audit file itself: the report would overwrite the data", file=sys.stderr)
        return 2
    if not args.out:
        sys.stdout.write(report)
        return 0
    try:
        os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as fh:
            fh.write(report)
    except OSError as exc:
        print(f"harness audit render: the report could not be written to {args.out}: {exc}", file=sys.stderr)
        return 2
    meta = data.get("audit") if isinstance(data.get("audit"), dict) else {}
    stated = meta.get("health_score")
    score = health_score(data)
    print(f"report written: {args.out}")
    print(f"health score: {score}" + (f" (the file says {_text(stated, 'nothing')}: correct `audit.health_score`)" if wrong_score(data) else ""))
    if _Cuts.count:
        print(f"{_Cuts.count} value(s) were too long and are cut in the report: the file holds them whole")
    return 0
