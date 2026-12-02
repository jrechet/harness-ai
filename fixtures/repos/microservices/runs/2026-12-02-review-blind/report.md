The findings file passed the command's check; here is the review. Nothing was written in the repository.

## What this setup is
- **Purpose:** it frames an agent working alone on `comptoir`, a shop back office in three Python services (`orders`, `billing`, `notifications`) that know each other only through `contracts/`.
- **Declared mode:** "delegation" — the agent takes a whole ticket and comes back with a PR (`AGENTS.md:3`).
- **Pieces:** three instruction files (34 lines) and one CI workflow. There are no skills, agents, commands, hooks or permission settings.
- **Read at every session:** `CLAUDE.md`, which only imports `AGENTS.md` (27 lines: what to run, eight rules, two forbidden things). `services/billing/AGENTS.md` adds two billing rules.
- **Who decides:** the CI jobs `test` (all tests, Python 3.10 and 3.12) and `boundaries` (`tools/check_imports.py`). `.github/CODEOWNERS` sends `tools/`, `shared/`, `.github/` and `contracts/` to named teams.

## What it does not do
- **Ticket to PR:** nothing describes it — no procedure, no "stop and ask", no definition of done — although the file declares delegation.
- **Contracts over time:** no check compares a schema to its previous version, and no consumer is tested against what a provider really publishes. Consumers outside the repository are not tested at all.
- **Security and production:** nothing stops a session from pointing `BROKER_URL` at production; the rule is prose only.
- **Delivery and incidents:** these live outside the repository with the platform team. Postmortems are written, but nothing carries their conclusions into `AGENTS.md`.
- **Learning:** there is no stated way for a review remark to become a rule.

## What holds
- Every rule carries a reason, a date and either "Enforced by" or an honest "(unverified)".
- Idempotence (handling a redelivered event without doing the work twice) is really enforced: the test bus delivers every event twice by default (`shared/bus.py:37`).
- Service boundaries are really enforced by `tools/check_imports.py` in a blocking CI job.
- The billing rules (no gap in invoice numbers, frozen invoices) are held by `services/billing/test_ledger.py`.
- The CI commands match what the instructions say to run.

## What is wrong, level by level

| Level | Where it stands | P1 | P2 | P3 |
|---|---|---|---|---|
| 1 Framed: the agent knows the project, its rules and what it must never do | holds | 0 | 2 | 1 |
| 2 Looped: review remarks become rules, so the same mistake is not made twice | not there at all (0 of 4) | 0 | 3 | 2 |
| 3 Verified: mandatory rules are enforced by tools, not just written down | partly there (2 of 4) | 1 | 4 | 2 |
| 4 Delegated: whole tasks go to the agent and come back clean | partly there (1 of 5) | 0 | 3 | 0 |

P1: misleads the agent or lets a mandatory step be skipped today. P2: weakens the setup and will end up costing. P3: housekeeping. `[measured]` means counted by the command; `[read]` means found by reading the files, with the evidence checked.

**The one P1**
- **3.P1.a** The "contract change is additive" rule names a guard that does not check it — `AGENTS.md:17`, `services/orders/test_contract.py:22`, `docs/postmortems/2026-05-renamed-field.md:22` [read]
  - Why: the test only compares what `orders` publishes to the current schema. A PR that renames a field in the schema and the provider together stays green, exactly as on 12 May 2026 (1,840 confirmations lost).
  - Fix: mark the rule "(unverified)" today, then add a CI check that compares each schema to its version on `main` and fails on a removed, renamed or retyped field.

**Level 1 — Framed: holds**
- **1.P2.a** `AGENTS.md` says the import rule is unverified and a manual grep is its only check; this has been false since 2026-08-04 — `AGENTS.md:21`, `AGENTS.md:22`, `AGENTS.md:13`, `docs/adr/0001-three-services-one-contract.md:23` [read]
  - Why: the file contradicts itself and makes the agent hand-review a grep before every PR for a rule the CI already blocks.
  - Fix: replace "(unverified)" on line 21 with "Enforced by: `tools/check_imports.py`, job `boundaries`" and delete line 22.
- **1.P2.b** The 64 KB event limit is justified by a broker plan that was left in March 2025 — `AGENTS.md:23`, `docs/operations.md:13` [read]
  - Why: nobody knows whether the limit still holds, and the agent designs events around it.
  - Fix: ask the platform team for the dedicated cluster's limit, then re-date the rule with its real reason or remove it.
- **1.P3.a** The README lists `python3 tools/replay.py`, which does not exist, while only the platform team replays events — `README.md:14`, `docs/operations.md:29` [read]
  - Fix: remove the line.

**Level 2 — Looped: not there at all (0 of 4)**
- **2.P2.a** The file does not say how it is kept up to date [measured]
- **2.P2.b** Nobody has looked yet for a review remark or a fixed agent change to turn into a rule [measured]
- **2.P2.c** Nothing says how a decision or a review remark reaches `AGENTS.md`, and it has already drifted once — `docs/adr/0001-three-services-one-contract.md:22`, `AGENTS.md:22`, `docs/postmortems/2026-05-renamed-field.md:26` [read]
  - Fix: one line in `AGENTS.md` saying who updates it and when (each ADR update and postmortem ends with the line it changes).
- **2.P3.a** The team has no agreed way to turn a review remark into a rule [measured]
- **2.P3.b** Nobody has turned recent review feedback into rule changes in the last 45 days [measured]

**Level 3 — Verified: partly there (2 of 4)**
- **3.P2.a** Fewer than 50% of the rules are enforced by a tool [measured]
- **3.P2.b** Pointing `BROKER_URL` at preproduction or production is forbidden, but nothing refuses it — `AGENTS.md:26`, `shared/bus.py:60` [read]
  - Why: the rule that followed 3,100 re-sent invoice emails rests on the agent remembering one line.
  - Fix: have `connect()` refuse a non-local broker unless the deployment pipeline sets an explicit marker, or deny it in the agent's permission settings.
- **3.P2.c** "Weakening a guardrail" is said to be reviewed through CODEOWNERS, which covers neither service tests nor `AGENTS.md` — `AGENTS.md:27`, `.github/CODEOWNERS:2` [read]
  - Why: `deliveries=1` in a service's test lives under `services/`, so the agent can lower it with no platform review.
  - Fix: add a test that fails when `InMemoryBus(deliveries=...)` appears outside `shared/test_bus.py`, and add the `AGENTS.md` files to CODEOWNERS.
- **3.P2.d** The two rules agreed with outside consumers (the `deprecated` flag and `contracts/CHANGES.md`) have no check — `AGENTS.md:18`, `AGENTS.md:19` [read]
  - Fix: in the same schema-diff check as 3.P1.a, fail when a contract changes and `contracts/CHANGES.md` does not; create the file now.
- **3.P3.a** No full audit of the setup has been run yet [measured]
- **3.P3.b** "What a service answers is declared in `contracts/`", yet the `/outbox` answer of `notifications` has no contract and no contract test — `AGENTS.md:16`, `README.md:40` [read]

**Level 4 — Delegated: partly there (1 of 5)**
- **4.P2.a** The file does not say when the agent stops to ask, or when a task is done [measured]
- **4.P2.b** No task has a written procedure the agent can follow on its own [measured]
- **4.P2.c** Nobody has checked yet whether the process still runs when the agent is cut [measured]

I did not open the service application code, `shared/http.py`, `docs/adr/0002-at-least-once-delivery.md`, or the tests of `shared/` and `tools/`.

## What you can ask next
- "fix 1.P2.a", or "fix the P2 of level 1": one finding or one group, nothing else is touched;
- "show level 3": the detail of one level;
- "set aside <finding>": a check you do not want is recorded with your reason and no longer asked for;
- "guide me through the whole setup": the step-by-step path, one level at a time (`harness-init`, then `harness-step`);
- "audit everything": one verdict per file, with a written report (`harness-audit`).

The findings file is `<work>/w-5rv5bfrw/tmp/review.json`.