The findings file passed the command's checks; here is the review. Nothing was written in the repository.

## What this setup is
- **Purpose:** it frames an agent working in "delegation" mode on `comptoir`, a three-service shop back office (`orders`, `billing`, `notifications`). The agent takes a whole ticket and comes back with a PR.
- **Pieces:** three instruction files (34 lines) and one CI workflow. There are no skills, agents, commands or hooks.
- **Read at every session:** `AGENTS.md` (27 lines), which `CLAUDE.md` imports in one line. `services/billing/AGENTS.md` (6 lines) is added when working in billing.
- **Who decides:** `AGENTS.md` says the CI jobs `test` (all unit tests, Python 3.10 and 3.12) and `boundaries` (`tools/check_imports.py`) decide.

## What it does not do
- **Nothing covers the work around the code:** ticket intake, security, review procedure, delivery and incidents have no piece. Deployment lives with the platform team, outside the repository.
- **Delegation is declared, not built:** no written procedure for any task, and nothing says when the agent stops to ask or when a task is done.
- **Prose that no code holds:** the additive-contract rule, `"deprecated": true`, `contracts/CHANGES.md`, the 64 KB event limit, and the ban on pointing `BROKER_URL` at preproduction or production.
- **No learning loop:** nothing says how a review remark becomes a rule or how the file is kept up to date.

## What holds
- Every rule in `AGENTS.md` carries a date and a reason, usually a named incident, and says whether it is enforced or "(unverified)".
- Three guards are real: the strict schemas with `test_contract.py` for `orders` and `billing`, the test bus that delivers every event twice, and `tools/check_imports.py` in CI.
- The two billing rules (gap-free numbering, frozen invoices) are checked by `services/billing/test_ledger.py`.
- The commands in `AGENTS.md` match what the CI runs.

## What is wrong, level by level

| Level | Where it stands | P1 | P2 | P3 |
|---|---|---|---|---|
| 1 Framed: the agent knows the project, its rules and what it must never do | holds | 0 | 2 | 1 |
| 2 Looped: review remarks become rules, so the same mistake is not made twice | not there at all (0 of 4) | 0 | 2 | 2 |
| 3 Verified: mandatory rules are enforced by tools, not just written down | partly there (2 of 4) | 1 | 3 | 3 |
| 4 Delegated: whole tasks go to the agent and come back clean | partly there (1 of 5) | 0 | 3 | 0 |

P1: misleads the agent or lets a mandatory step be skipped today. P2: weakens the setup and will end up costing. P3: housekeeping. "[measured]" is counted by the command; "[read]" is what I found in the files, with the evidence checked.

### Level 1 — Framed: holds
- **1.P2.a** The import rule calls itself unverified and asks for a grep by hand as "the only check", while `tools/check_imports.py` has enforced it in CI since August 2026. [read]
  - Evidence: `AGENTS.md:21`, `AGENTS.md:22`, `AGENTS.md:13`, `docs/adr/0001-three-services-one-contract.md:23`, `.github/workflows/ci.yml:21-27`.
  - Why: the file contradicts itself, and the grep is the weaker check (it misses `from services import orders`).
  - Fix: on line 21, replace "(unverified)" with "Enforced by: `tools/check_imports.py`, job `boundaries`", and delete line 22.
- **1.P2.b** The 64 KB event limit is justified by a broker plan the team left in March 2025. [read]
  - Evidence: `AGENTS.md:23`, `docs/operations.md:13`.
  - Why: the broker is now a dedicated cluster, so nobody can say from the repository whether the limit still holds.
  - Fix: ask the platform team for the current limit, then rewrite the rule with today's reason and date, or remove it.
- **1.P3.a** The README gives a command for a file that does not exist, `tools/replay.py`. [read]
  - Evidence: `README.md:14`, `docs/operations.md:29`.
  - Why: replaying events is reserved to the platform team since the 9 January 2026 incident; an agent may take the script for missing and write it again.
  - Fix: delete line 14 of `README.md`.

### Level 2 — Looped: not there at all (0 of 4)
- **2.P2.a** The file does not say how it is kept up to date. [measured: check L2.maintenance]
- **2.P2.b** Nobody has looked yet for a review remark or a fixed agent change to turn into a rule. [measured: check L2.signal]
- **2.P3.a** The team has no agreed way to turn a review remark into a rule. [measured: check L2.rule_convention]
- **2.P3.b** No review feedback has become a rule change in the last 45 days. [measured: check L2.marker_fresh]

### Level 3 — Verified: partly there (2 of 4)
- **3.P1.a** The "contract change is additive" rule names a guard that does not check it. [read]
  - Evidence: `AGENTS.md:17`, `AGENTS.md:3`, `docs/postmortems/2026-05-renamed-field.md:22-26`, `services/orders/test_contract.py:19-22`, `services/notifications/test_app.py:9-16`.
  - Why: `test_contract.py` compares the provider to the current schema, so a PR that renames a field in both stays green. That is exactly the 12 May 2026 incident (1,840 confirmations never sent), and the postmortem itself says review is the only check.
  - Fix: replace "Enforced by: `services/orders/test_contract.py`" with "(unverified): review by the contract owners is the only check", until a test compares each schema with its version on `main`.
- **3.P2.a** Fewer than 50% of the rules are enforced by a tool. [measured: check L3.guarded]
- **3.P2.b** The "no weakened guardrail" ban leans on CODEOWNERS (the file that assigns reviewers by path), which does not cover the services' tests. [read]
  - Evidence: `AGENTS.md:27`, `.github/CODEOWNERS:2-5`, `shared/bus.py:37`.
  - Why: `deliveries=1` in a service's test, or an assertion dropped from a `test_contract.py`, sits under `services/`, which no owner line covers.
  - Fix: add `/services/**/test_*.py @comptoir/platform` to CODEOWNERS, or a test that fails when a file under `services/` passes `deliveries=` to `InMemoryBus`.
- **3.P2.c** Two contract rules promised to outside consumers rest on memory alone. [read]
  - Evidence: `AGENTS.md:18`, `AGENTS.md:19`, `tools/schema.py:18`.
  - Why: the validator accepts `"deprecated": true` but nothing asks for it, and `contracts/CHANGES.md` does not exist yet.
  - Fix: create `contracts/CHANGES.md` with its header now, and add a test that fails when a contract differs from `main` without a new line in it.
- **3.P3.a** No full audit of the setup has been run yet. [measured: check L3.audit]
- **3.P3.b** The rule "what a service answers is declared in `contracts/`" does not reach `notifications`. [read]
  - Evidence: `AGENTS.md:16`, `README.md:40`.
  - Why: `GET /outbox` has no schema in `contracts/api/` and `notifications` has no `test_contract.py`.
  - Fix: say the rule covers `orders` and `billing`, or add `contracts/api/outbox.json` with its contract test.
- **3.P3.c** The style conventions of `CONTRIBUTING.md` have no linter and are not in the agent's instructions. [read]
  - Evidence: `CONTRIBUTING.md:3-8`, `.github/workflows/ci.yml:19`.
  - Fix: one line in `AGENTS.md` pointing to the file, or a lint job, or leave them as they are knowingly.

### Level 4 — Delegated: partly there (1 of 5)
- **4.P2.a** The file does not say when the agent stops to ask, or when a task is done. [measured: check L4.process]
- **4.P2.b** No task has a written procedure the agent can follow on its own. [measured: check L4.contracts]
- **4.P2.c** Nobody has checked yet whether the process still runs when the agent is cut. [measured: check L4.cut_the_agent]

I opened every instruction file, the workflow, the docs, the tools and the test files cited above. I did not open the three services' `app.py`, `ledger.py`, `catalog.py`, `shared/http.py` or the tests of `shared/` and `tools/`.

## What you can ask next
- "fix 1.P2.a", or "fix the P2 of level 1": one finding or one group, nothing else is touched.
- "show level 3": the detail of one level.
- "set aside <finding>": a check you do not want is recorded with your reason and no longer asked for.
- "guide me through the whole setup": the step-by-step path, one level at a time (`harness-init`, then `harness-step`).
- "audit everything": one verdict per file, with a written report (`harness-audit`).

The findings file is `<work>/w-dxtyirxy/tmp/review.json`.