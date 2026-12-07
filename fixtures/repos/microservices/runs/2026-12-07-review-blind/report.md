# Review of the AI setup of `comptoir`

Nothing was written in the repository. The findings file passed the command's evidence check: `<work>/w-dlw0mmhr/tmp/review.json`.

## 1. What this setup is

- A small, instruction-only setup for a three-service Python back office (`orders`, `billing`, `notifications`) that talk only through `contracts/`.
- Three instruction files, 34 lines in all: `AGENTS.md` (27 lines), `CLAUDE.md` (one line that imports it) and `services/billing/AGENTS.md` (two billing rules).
- One CI workflow with two jobs: `test` runs `python -m unittest discover` on Python 3.10 and 3.12, and `boundaries` runs `tools/check_imports.py`.
- `AGENTS.md` declares the mode "delegation": the agent takes a whole ticket and returns a PR, and the CI decides.
- There are no skills, agents, commands or hooks.

## 2. What it does not do

- **Ticket, review, delivery, incidents:** nothing covers them. Deployment lives outside the repository with the platform team.
- **When to stop:** the file never says when the agent must stop and ask, or when a task is done, although it declares delegation.
- **Contract changes:** additive-only, `deprecated: true` and `contracts/CHANGES.md` are held by review alone.
- **Production safety:** "never point `BROKER_URL` at preproduction or production" is prose; no code refuses it.
- **Learning:** nothing turns a review remark into a rule, and the file does not say who keeps it up to date.

## 3. What holds

- Every rule in `AGENTS.md` carries a reason and a date, often with the incident behind it.
- The import boundary is really enforced by `tools/check_imports.py`, which has its own tests and a blocking CI job.
- Idempotence is enforced by default: `InMemoryBus` delivers every event twice, and only the bus's own tests lower it.
- The two billing rules (no gap in invoice numbers, frozen invoices) are held by `services/billing/test_ledger.py`.
- The commands in `AGENTS.md` match what the CI runs.

## 4. What is wrong, level by level

P1 means it misleads the agent or lets a mandatory step be skipped today; P2 weakens the setup and will end up costing; P3 is housekeeping. "[measured]" is counted by the command; "[read]" is what I found in the files.

| Level | Where it stands | P1 | P2 | P3 |
|---|---|---|---|---|
| 1 Framed: the agent knows the project, its rules and what it must never do | holds | 0 | 2 | 1 |
| 2 Looped: review remarks become rules | not there at all (0 of 4) | 0 | 2 | 2 |
| 3 Verified: mandatory rules are enforced by tools | partly there (2 of 4) | 1 | 4 | 2 |
| 4 Delegated: whole tasks go to the agent and come back clean | partly there (1 of 5) | 0 | 3 | 0 |

### Level 1 — Framed: holds

- **1.P2.a** The import rule contradicts itself [read] — `AGENTS.md:21-22`, `AGENTS.md:13`, `docs/adr/0001-three-services-one-contract.md:23`
  - It is marked "(unverified)" and asks for a hand review by grep, while the same file and the CI say job `boundaries` enforces it.
  - Fix: on line 21 write "Enforced by: `tools/check_imports.py`, job `boundaries`", and delete line 22.
- **1.P2.b** The 64 KB event limit has a dated reason [read] — `AGENTS.md:23`, `docs/operations.md:13`
  - It is justified by the broker's shared plan, which was left in March 2025.
  - Fix: ask the platform team for the dedicated cluster's limit, then rewrite or remove the rule.
- **1.P3.a** The README gives a command for a script that does not exist [read] — `README.md:14`, `docs/operations.md:29`
  - `tools/replay.py` is absent, and operations reserves replays to the platform team.
  - Fix: remove line 14 of `README.md`.

### Level 2 — Looped: not there at all

This is a fact, not a debt. The command measures four gaps:
- **2.P2.a** The file does not say how it is kept up to date.
- **2.P2.b** Nobody has looked yet for a review remark to turn into a rule.
- **2.P3.a** The team has no agreed way to turn a review remark into a rule.
- **2.P3.b** No review feedback has become a rule change in the last 45 days.

### Level 3 — Verified: partly there

- **3.P1.a** The additive-contract rule names a guard that does not check it [read] — `AGENTS.md:17`, `services/orders/test_contract.py:19-22`, `docs/postmortems/2026-05-renamed-field.md:22-26`
  - The test only compares what `orders` publishes to the schema. A rename with the schema changed in the same PR stays green.
  - That is the 12 May 2026 incident (1,840 confirmations never sent), and the postmortem says review is the only check.
  - Fix: replace "Enforced by" with "(unverified: review by contract-owners is the only check)", or add a check comparing each schema to its version on `main`.
- **3.P2.a** Fewer than 50% of the rules are enforced by a tool [measured].
- **3.P2.b** The rule against weakening a guardrail relies on CODEOWNERS, which does not cover the service tests it names [read] — `AGENTS.md:27`, `.github/CODEOWNERS:2-5`, `shared/bus.py:37`
  - `/services/` has no owner, so `deliveries=1` in a service test is reviewed by nobody in particular.
  - Whether the forge requires code-owner review at all is not visible in the repository.
  - Fix: add a test that fails when a file under `services/` passes `deliveries=`, and give `/services/*/test_contract.py` to `@comptoir/contract-owners`.
- **3.P2.c** Two contract rules agreed with outside consumers have no check [read] — `AGENTS.md:18-19`, `tools/schema.py:18`
  - `deprecated: true` and `contracts/CHANGES.md` are written nowhere else, and `tools/schema.py` only tolerates the annotation.
  - Fix: add a CI step that fails when `contracts/` changes without a new line in `contracts/CHANGES.md`.
- **3.P2.d** Nothing stops a session from pointing `BROKER_URL` at preproduction or production [read] — `AGENTS.md:26`, `shared/bus.py:58-65`, `docs/operations.md:29`
  - `connect()` takes whatever URL the environment holds, as on 9 January 2026 (3,100 invoice emails re-sent).
  - Fix: make `connect()` refuse the `comptoir-preprod` and `comptoir-prod` virtual hosts unless a variable only the pipeline sets is present.
- **3.P3.a** No full audit of the setup has been run yet [measured].
- **3.P3.b** The conventions of `CONTRIBUTING.md` are named by no instruction file and checked by no tool [read] — `CONTRIBUTING.md:3-8`, `.github/workflows/ci.yml:19`
  - Fix: add a lint step, or say in one line of `AGENTS.md` that they are review matter.

### Level 4 — Delegated: partly there

All three are measured by the command:
- **4.P2.a** The file does not say when the agent stops to ask, or when a task is done.
- **4.P2.b** No task has a written procedure the agent can follow on its own.
- **4.P2.c** Nobody has checked whether the process still runs when the agent is cut.

## 5. What you can ask next

- "fix 3.P1.a", or "fix the P2 of level 1": one finding or one group, nothing else is touched;
- "show level 3": the detail of one level;
- "set aside <finding>": a check you do not want is recorded with your reason and no longer asked for;
- "guide me through the whole setup": the step-by-step path, one level at a time (`harness-init`, then `harness-step`);
- "audit everything": one verdict per file, with a written report (`harness-audit`).