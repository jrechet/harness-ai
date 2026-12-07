The checks passed, so here is the review. Nothing was written in the repository; I read everything in the setup and did not run the tests.

## What this setup is
- **Purpose:** frame an agent working in "delegation" mode on `comptoir` (three services, `orders`, `billing`, `notifications`, tied by `contracts/`): it takes a whole ticket and comes back with a PR.
- **Pieces:** three instruction files (34 lines) and one CI workflow. There are no skills, agents, commands or hooks.
- **Read at every session:** `AGENTS.md` (27 lines: what to run, eight rules each with a reason and a date, two forbidden actions). `CLAUDE.md` only imports it, and `services/billing/AGENTS.md` adds two billing rules.
- **Who decides:** the CI, with job `test` (all unit tests, Python 3.10 and 3.12) and job `boundaries` (`tools/check_imports.py`). `.github/CODEOWNERS` sends `tools/`, `shared/`, `.github/` and `contracts/` to named teams.

## What it does not do
- **Covered:** only code and tests. Ticket intake, security, delivery and incidents are outside it; deployment belongs to the platform team.
- **Promised in prose, held by no code:**
  - contract changes stay additive;
  - a replaced field keeps a `deprecated` flag;
  - contract changes are logged in `contracts/CHANGES.md`;
  - events stay under 64 KB;
  - `BROKER_URL` never points at preproduction or production;
  - the style rules in `CONTRIBUTING.md`.
- **Works only with a person watching:** contract review by the owners. The outside consumers of the events are not tested here at all.
- **Missing for delegation:** nothing says when the agent stops to ask or when a task is done, and nothing turns a review remark into a rule.

## What holds
- Every rule carries its reason, its incident and its date, and the file marks its own unverified rules.
- The import boundary is really enforced: `tools/check_imports.py` is tested and blocking in CI.
- Idempotence is enforced by design: the test bus delivers every event twice by default.
- The two billing rules are backed by `services/billing/test_ledger.py`, and the strict-schema rule by both `test_contract.py` files.

## What is wrong, level by level

P1 means it misleads the agent or lets a mandatory step be skipped today; P2 weakens the setup and will end up costing; P3 is housekeeping. `[measured]` findings are counted by the command; `[read]` findings come from reading the files, with the evidence checked.

| Level | Where it stands | P1 | P2 | P3 |
|---|---|---|---|---|
| 1 Framed: the agent knows the project, its rules and what it must never do | holds | 0 | 2 | 1 |
| 2 Looped: review remarks become rules | not there at all (0 of 4) | 0 | 2 | 2 |
| 3 Verified: mandatory rules are enforced by tools | partly there (2 of 4) | 1 | 3 | 1 |
| 4 Delegated: whole tasks go to the agent and come back clean | partly there (1 of 5) | 0 | 3 | 0 |

### Level 1 — Framed: holds
- **1.P2.a** `AGENTS.md` contradicts itself on the import boundary. [read]
  - Evidence: `AGENTS.md:21-22` says the rule is unverified and a hand grep is "the only check"; `AGENTS.md:13`, `.github/workflows/ci.yml:21-27` and `docs/adr/0001-three-services-one-contract.md:23` say job `boundaries` enforces it.
  - Fix: on line 21 write "Enforced by: `tools/check_imports.py`, job `boundaries`", and delete line 22.
- **1.P2.b** The reason for the 64 KB event limit is dated. [read]
  - Evidence: `AGENTS.md:23` blames the broker's shared plan; `docs/operations.md:13` says the broker has been a dedicated cluster since March 2025.
  - Fix: ask the platform team whether the limit still exists, then re-date the reason or remove the rule.
- **1.P3.a** The README lists `python3 tools/replay.py`, which does not exist, and replaying events is reserved to the platform team. [read]
  - Evidence: `README.md:14`, `docs/operations.md:29`, `AGENTS.md:26`.
  - Fix: remove line 14 of `README.md`.

### Level 2 — Looped: not there at all
This is a fact, not a debt. The four measured findings:
- **2.P2.a** The file does not say how it is kept up to date. [measured]
- **2.P2.b** Nobody has looked yet for a review remark to turn into a rule. [measured]
- **2.P3.a** There is no agreed way to turn a review remark into a rule. [measured]
- **2.P3.b** No review feedback has become a rule change in the last 45 days. [measured]

### Level 3 — Verified: partly there
- **3.P1.a** The additive-contract rule names a guard that does not check it. [read]
  - Evidence: `AGENTS.md:17` says "Enforced by: `services/orders/test_contract.py`"; that test (`services/orders/test_contract.py:19-22`) only compares the provider to the schema.
  - Why it matters: when schema and provider change in the same PR the test stays green, which is the incident of 12 May 2026 (`docs/postmortems/2026-05-renamed-field.md:22-24`). The agent is told the CI decides (`AGENTS.md:3`), so a rename looks checked.
  - Fix: mark the rule "(unverified: review by contract-owners is the only check)" today; the real guard is a test comparing each schema to its version on `main`.
- **3.P2.a** Fewer than 50% of the rules are enforced by a tool. [measured]
- **3.P2.b** A service test can turn double delivery off without the review the file promises. [read]
  - Evidence: `AGENTS.md:27` says CODEOWNERS has weakened guardrails reviewed; `.github/CODEOWNERS:2-5` does not cover `services/`, and `shared/bus.py:37` accepts `deliveries=1`.
  - Fix: add a test that fails when a file under `services/` passes `deliveries=`, or add the service tests to CODEOWNERS, and correct the sentence.
- **3.P2.c** The two rules agreed with outside consumers have no guard and live only in this file. [read]
  - Evidence: `AGENTS.md:18` (the `deprecated` flag) and `AGENTS.md:19` (`contracts/CHANGES.md`, which does not exist yet); `.github/workflows/ci.yml:19` runs nothing that checks either.
  - Fix: create `contracts/CHANGES.md` now, and add a test that fails when a schema changes without a new dated line.
- **3.P3.a** No full audit of the setup has been run yet. [measured]

### Level 4 — Delegated: partly there
- **4.P2.a** The file does not say when the agent stops to ask, or when a task is done. [measured]
- **4.P2.b** No task has a written procedure the agent can follow on its own. [measured]
- **4.P2.c** Nobody has checked whether the process still runs when the agent is cut. [measured]

## What you can ask next
- "fix 1.P2.a", or "fix the P2 of level 1": one finding or one group, nothing else is touched;
- "show level 3": the detail of one level;
- "set aside <finding>": a check you do not want is recorded with your reason and no longer asked for;
- "guide me through the whole setup": the step-by-step path, one level at a time (`harness-init`, then `harness-step`);
- "audit everything": one verdict per file, with a written report (`harness-audit`).

The findings file is `<work>/w-58dk3pev/tmp/review.json`.