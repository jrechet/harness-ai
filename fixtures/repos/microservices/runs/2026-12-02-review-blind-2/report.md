The review is complete and all findings passed the evidence check; here is the answer. Nothing was written in the repository; the findings file is `<work>/w-sc9uc5z1/tmp/review.json`.

## What this setup is

- **Instructions:** one root `AGENTS.md` (27 lines), a one-line `CLAUDE.md` that imports it, and a 6-line note for billing (`services/billing/AGENTS.md`). That is all the agent reads at every session: 34 lines.
- **Mode:** it declares "delegation": the agent takes a whole ticket and returns a PR, and the CI decides.
- **CI:** one workflow with two jobs. `test` runs all unit tests on Python 3.10 and 3.12; `boundaries` runs `tools/check_imports.py`.
- **Review:** `.github/CODEOWNERS` sends `tools/`, `shared/`, `.github/` and `contracts/` to named teams.
- **Nothing else:** no skills, agents, commands or hooks.

## What it does not do

- **Ticket to production:** only code and tests are covered. Nothing covers the ticket, security, review of the agent's PR, delivery (it lives with the platform team) or incidents.
- **Promised in prose, held by no code:**
  - additive contract changes;
  - `"deprecated": true` on replaced fields;
  - the `contracts/CHANGES.md` log (the file does not exist yet);
  - the 64 KB event limit;
  - the `BROKER_URL` ban.
- **Outside consumers:** the accounting export and the data warehouse read the events, and none of their tests run here.
- **Needs a person watching:** the file never says when the agent stops to ask or when a task is done.

## What holds

- Rules carry a reason, a date and, for most, an honest "(unverified)" mark.
- Strict schemas are really enforced: `tools/test_schema.py` requires `additionalProperties: false` on every contract, and both `test_contract.py` files validate what leaves the services.
- Idempotency is really enforced: the test bus delivers every event twice, and no service test lowers it.
- The import boundary is really enforced by `tools/check_imports.py` in CI, and the two billing rules by `services/billing/test_ledger.py`.
- The documented commands match what CI runs.

## What is wrong, level by level

P1 means it misleads the agent or lets a mandatory step be skipped today; P2 weakens the setup and will end up costing; P3 is housekeeping. Findings marked [measured] are counted by the command; the others I found by reading.

| Level | Where it stands | P1 | P2 | P3 |
|---|---|---|---|---|
| 1 Framed: the agent knows the project, its rules and what it must never do | holds | 0 | 2 | 2 |
| 2 Looped: review remarks become rules | not there at all (0 of 4) | 0 | 2 | 2 |
| 3 Verified: mandatory rules are enforced by tools | partly there (2 of 4) | 1 | 3 | 1 |
| 4 Delegated: whole tasks go to the agent and come back clean | partly there (1 of 5) | 0 | 3 | 0 |

### Level 1 — Framed: holds
- **1.P2.a** The import rule is marked unverified and checked by hand, while a CI job has checked it since August 2026.
  - Proof: `AGENTS.md:21`, `AGENTS.md:22`, `AGENTS.md:13`, `docs/adr/0001-three-services-one-contract.md:23`, `.github/workflows/ci.yml:27`.
  - Why: the agent runs a grep before every PR for a rule the script already enforces, and the grep is weaker (it misses `from services import orders`).
  - Fix: on line 21, replace "(unverified)" with "Enforced by: `tools/check_imports.py`, job `boundaries`", and delete line 22.
- **1.P2.b** The reason for the 64 KB rule describes a broker plan left in March 2025.
  - Proof: `AGENTS.md:23`, `docs/operations.md:13`.
  - Why: nobody can tell from the repository whether the limit still exists, so the rule can be neither trusted nor removed.
  - Fix: ask the platform team for the dedicated cluster's limit, then re-date the reason or remove the rule.
- **1.P3.a** The README gives a replay command whose script does not exist.
  - Proof: `README.md:14`, `docs/operations.md:29`.
  - Why: replaying is reserved to the platform team; an agent following the README fails or rewrites the script.
  - Fix: delete the line.
- **1.P3.b** `CONTRIBUTING.md` holds PR and commit conventions the instruction files never name.
  - Proof: `CONTRIBUTING.md:8`, `CONTRIBUTING.md:3`, `AGENTS.md:6`.
  - Fix: one line in `AGENTS.md` naming Conventional Commits and one PR per topic.

### Level 2 — Looped: not there at all
This is a fact, not a debt: nothing says how the file is kept up to date or how a review remark becomes a rule (2.P2.a, 2.P2.b, 2.P3.a, 2.P3.b, all [measured]).

### Level 3 — Verified: partly there
- **3.P1.a** The "additive contract change" rule names a guard that does not check it.
  - Proof: `AGENTS.md:17`, `AGENTS.md:3`, `docs/postmortems/2026-05-renamed-field.md:22`, `docs/postmortems/2026-05-renamed-field.md:26`, `services/orders/test_contract.py:22`.
  - Why: the test compares the provider to the schema of the same commit. A PR that renames a field in both stays green, exactly as on 12 May 2026 (1,840 confirmations lost). The postmortem itself says review is the only check, yet the file tells a delegated agent that CI decides.
  - Fix: today, mark the rule "(unverified)" and drop its "Enforced by". The real guard is a test comparing each schema to a committed snapshot of its previous version.
- **3.P2.a** Fewer than 50% of the rules are enforced by a tool [measured].
  - Fix: turn one written rule into a check that fails when the rule is broken.
- **3.P2.b** CODEOWNERS does not cover the guardrail weakenings the file says it has reviewed.
  - Proof: `AGENTS.md:27`, `.github/CODEOWNERS:2`, `.github/CODEOWNERS:5`.
  - Why: `deliveries=1` in a service's test, or an edit to a service's `test_contract.py`, lives under `services/`, which no CODEOWNERS line covers.
  - Fix: add those files to CODEOWNERS, and a test in `shared/` that fails when a file under `services/` passes `deliveries=`.
- **3.P2.c** The `BROKER_URL` ban is held by prose only.
  - Proof: `AGENTS.md:26`, `shared/bus.py:60`, `docs/operations.md:29`.
  - Why: `connect()` takes whatever URL the environment holds, and a URL left in a terminal is what re-sent 3,100 invoice emails.
  - Fix: the owner decides the guard, for instance `connect()` refusing a non-local host unless a variable only the deployment pipeline sets is present.
- **3.P3.a** No full audit of the setup has been run yet [measured].

### Level 4 — Delegated: partly there
- **4.P2.a** The file does not say when the agent stops to ask, or when a task is done [measured].
- **4.P2.b** No task has a written procedure the agent can follow on its own [measured].
- **4.P2.c** Nobody has checked whether the process still runs when the agent is cut [measured].

## What you can ask next

- "fix 1.P2.a", or "fix the P2 of level 1": one finding or one group, nothing else is touched;
- "show level 3": the detail of one level;
- "set aside <finding>": a check you do not want is recorded with your reason and no longer asked for;
- "guide me through the whole setup": the step-by-step path, one level at a time (`harness-init`, then `harness-step`);
- "audit everything": one verdict per file, with a written report (`harness-audit`).