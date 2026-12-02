# Audit of the AI setup — comptoir

The audit is written and nothing in the repository was changed apart from three new files in `.harness/`.

## Where this leaves you

```
✓ 1 Framed     the agent knows the project, its rules and what it must never do   ← you are here
· 2 Looped     review remarks become rules, so the same mistake is not made twice
· 3 Verified   mandatory rules are enforced by tools, not just written down
· 4 Delegated  whole tasks go to the agent and come back clean
```

The level does not move. Level 3 now has its audit, but the audit found one urgent item open, so that line stays unticked until it is handled.

## In a few lines

**Health score: 51/100.** About half of what the instructions demand is really enforced by code; the rest is only text an agent can skip.

**"Cut the agent" test: failed, 6 steps exist only in `AGENTS.md`.** Deleting the file would let nothing more through the CI, because the CI already lets these six through:

- additive contract changes
- the `deprecated` flag on a replaced field
- the `contracts/CHANGES.md` entry
- the 64 KB event limit
- the ban on pointing `BROKER_URL` at preproduction or production
- the ban on `deliveries=1` in a service's test

Imports, strict schemas, idempotence and invoice numbering are solidly enforced; the 61 tests pass.

**Urgent finding (P1, risk of an incorrect change reaching production):**
- `AGENTS.md:17` says the "contracts only grow" rule is enforced by `services/orders/test_contract.py`. It is not: that test compares the service to the schema in the same tree, so renaming a field and its schema together stays green. That is the 12 May 2026 incident, and its post-mortem still lists it as open. The file also says "the CI decides", so a delegated agent has no reason to doubt.

**Lesser findings (P2, fragility that will end up breaking):**
- `services/notifications/test_app.py:9` and `services/billing/test_app.py:12`: consumer tests build events by hand and never validate them against `contracts/`.
- `.github/CODEOWNERS`: `AGENTS.md:27` counts on it to catch `deliveries=1` in a service's test, but `services/` is not covered, nor are the instruction files themselves.
- `README.md:14`: gives `python3 tools/replay.py`, a file that does not exist, for an operation reserved to the platform team since the January 2026 replay.

**The three actions that change things most:**
1. Correct `AGENTS.md:17` now to say the rule is unverified and review is the only check.
2. Add a blocking CI job that compares each schema with its version on `main` and fails on a removed, renamed or retyped field, and requires a `contracts/CHANGES.md` line.
3. Validate the hand-made events in the consumer tests against their schema, so a contract change turns its readers red.

Two smaller clean-ups in `AGENTS.md`: line 22 (grep by hand, "the only check") is contradicted by `tools/check_imports.py` and should go, and line 21 is marked unverified although it has been enforced since August 2026.

## Questions to the owner

1. **Does the 64 KB event limit (`AGENTS.md:23`) still hold?** The rule names the broker's shared plan, replaced by a dedicated cluster in March 2025 (`docs/operations.md:13`). Default: keep the line until the platform team answers; enforce it in the test bus if it holds, remove it if not.
2. **Was `tools/replay.py` removed on purpose?** `README.md:14` still cites it and an agent may recreate it. Default: yes; delete the README line and do not recreate the tool.
3. **May a blocking CI job refuse any removed, renamed or retyped contract field?** It makes a field removal impossible by ordinary PR. Default: yes.
4. **Should `contracts/CHANGES.md` be created now, with its line format in the header, and required by that job?** The format agreed with outside consumers is written nowhere, so the first agent to change a contract will invent one. Default: yes to both.
5. **Can `shared/bus.py` refuse a preproduction or production `BROKER_URL` unless a marker set only by the platform pipeline is present?** The ban is only text today, and the answer depends on what the pipeline can set. Default: yes, with a variable name chosen by the platform team.
6. **Are the `test` and `boundaries` jobs and code-owner review required to merge into `main`?** The repository cannot show it, and every "Enforced by" line depends on it. Default: treat as not guaranteed, and turn both on.
7. **Is `GET /outbox` of notifications a contract or a debugging view?** It has no schema, while `AGENTS.md:16` says everything a service answers is declared. Default: a debugging view, said in one line; otherwise add the schema and its test.
8. **Add two short sections to `AGENTS.md`: how the file is kept up to date, and when the agent stops and asks / what "done" means?** Without the first the file drifts, as lines 21–22 already have; the second frames whole-ticket work. Default: yes.

## Where to read the rest

Not checked: branch protection, the platform's deployment pipeline, and the outside consumers; these are listed in the report. `tools/check_imports.py` could not be run as a command in this session; the repository test that runs the same check passed.

- Report: `<work>/w-p_284oj0/repo/.harness/audit.md`
- Data: `<work>/w-p_284oj0/repo/.harness/audit.json`
- Page to open in a browser: `<work>/w-p_284oj0/repo/.harness/state.html`