The review is done and the findings file passed the command's check; here is the answer.

# Review of the AI setup of `cursus`

Nothing was written in the repository. The findings file is `<work>/w-urw8i0e5/tmp/review.json`. Everything was read in full: both instruction files, the CI workflow, the docs, the services and their tests.

## What this setup is

- Two instruction files, read by the agent at every session: `AGENTS.md` (67 lines, written for Copilot, Cursor and Claude) and `CLAUDE.md` (23 lines, a hand-made summary of the first).
- One CI workflow with a single job, `test`: migrations in sync with models, `manage.py check`, `manage.py test`. It blocks the merge.
- No skill, no agent, no command, no hook.
- The real knowledge sits in `docs/`: three post-mortems, one decision record and `operations.md`. `AGENTS.md` cites two of the post-mortems and the decision record.

## What it does not do

- **Delivery:** a merge into `main` deploys and runs `migrate` in production, with no review and no rollback (`docs/operations.md:13`). Neither instruction file says so.
- **Versions:** the files say Python 3.8 and Django 4.2; the repository runs Django 5.1 on Python 3.12. Nothing in the repository says what production really runs.
- **Promises no code holds:** frozen migrations, no e-mail per row in a bulk job, every enrollment through `enroll()`.
- **Not covered at all:** tickets, security, code review, incidents feeding back into the rules, lint.
- **The lock against overbooking** is only exercised in production: the tests run under SQLite, which ignores it.

## What holds

- The CI rejects a model changed without its migration (`.github/workflows/ci.yml:19`).
- `catalog/tests/test_queries.py` pins the query count of the list pages, so the "no query per row" rule is really enforced.
- `enrollments/tests/test_services.py:106` proves that saving an enrollment sends nothing, and the e-mail tests prove sending happens after the commit.
- The project rules in `AGENTS.md` mostly give their reason and their incident, which is rare and worth keeping.

## What is wrong, level by level

P1 means it misleads the agent or lets a mandatory step be skipped today; P2 weakens the setup and will end up costing; P3 is housekeeping. `[measured]` is counted by the command; `[read]` was found by reading, with the evidence checked.

| Level | Where it stands | P1 | P2 | P3 |
|---|---|---|---|---|
| 1 Framed: the agent knows the project, its rules and what it must never do | partly there (1 of 5) | 4 | 5 | 2 |
| 2 Looped: review remarks become rules, so the same mistake is not made twice | not there at all (0 of 4) | 0 | 3 | 2 |
| 3 Verified: mandatory rules are enforced by tools, not just written down | partly there (1 of 4) | 2 | 2 | 3 |
| 4 Delegated: whole tasks go to the agent and come back clean | not there at all (0 of 5) | 0 | 3 | 1 |

### Level 1 — Framed

- **1.P1.a** A rule says it is enforced by a CI job, `frozen-migrations`, that no workflow defines — `AGENTS.md:58` [measured]. See 3.P1.a for the consequence.
- **1.P1.b** The test command uses a settings module that does not exist, `cursus.settings_ci` — `AGENTS.md:30` [read]. The CI and `CLAUDE.md:8` run plain `python manage.py test`.
  - Fix: replace the line with the command the CI runs.
- **1.P1.c** The compatibility section is false — `AGENTS.md:51`, `AGENTS.md:52` against `requirements.txt:1` and `.github/workflows/ci.yml:15` [read]. The code already uses what it forbids (`enrollments/notifications.py:17`, `enrollments/services.py:47`). An agent either writes for a version nobody runs or "fixes" working code.
  - Fix: ask the owner what production runs, and write that one fact.
- **1.P1.d** The two files contradict each other on e-mails [read]. `CLAUDE.md:18` says every enrollment created sends its confirmation; `AGENTS.md:56` says a bulk job never sends one e-mail per row. Taken literally, the first is the March 2024 incident.
  - Fix: delete `CLAUDE.md:18`.
- **1.P2.a** `AGENTS.md` is longer than 60 lines, so the agent reads it with less attention [measured].
- **1.P2.b** `CLAUDE.md` carries its own instructions instead of pointing to `AGENTS.md` [measured].
- **1.P2.c** The file does not say what an agent must never do [measured].
- **1.P2.d** The Queries rule is dated — `AGENTS.md:60` [read]. It asks to count by hand with django-debug-toolbar, which was removed (`docs/postmortems/2025-06-session-list.md:14`). The test that replaced it is only named in `CLAUDE.md:21`.
  - Fix: use the `CLAUDE.md` wording in `AGENTS.md`.
- **1.P2.e** The "never" rules exist, but in a file nothing points to [read]: merge means production deploy (`docs/operations.md:13`), never use the production SMTP for a try (`:21`), never copy the production database (`:24`).
  - Fix: three "never" lines in `AGENTS.md`.
- **1.P3.a** The file does not say whether agents work alone or with a person reviewing each change [measured].
- **1.P3.b** A third of `AGENTS.md` is chat-era advice and things the agent finds alone — `AGENTS.md:36`, `:38`, `:9`, `:44` [read]. This is the cause of 1.P2.a.

### Level 2 — Looped (not there at all)

- **2.P2.a** The file does not say how it is kept up to date [measured].
- **2.P2.b** Nobody has looked yet for a review remark to turn into a rule [measured].
- **2.P2.c** An incident fix does not reach the instruction files [read]. The June 2025 post-mortem replaced a rule by a test (`docs/postmortems/2025-06-session-list.md:13`); `AGENTS.md:60` still carries the old rule. `CLAUDE.md:3` is a hand-made summary that drifts on its own.
  - Fix: one line in each post-mortem, "instruction files updated: yes/no", and make `CLAUDE.md` a pointer.
- **2.P3.a** The team has no agreed way to turn a review remark into a rule [measured].
- **2.P3.b** No review feedback has been turned into rule changes in the last 45 days [measured].

### Level 3 — Verified

- **3.P1.a** Nothing rejects a modified migration, while both files say the CI does — `AGENTS.md:58`, `CLAUDE.md:20`, `.github/workflows/ci.yml:9`, `docs/operations.md:27` [read]. Production migrates on every merge (`docs/operations.md:16`): tests pass on a fresh database, and production silently keeps the old schema.
  - Fix: add the job (fail when a PR modifies a file under `*/migrations/`), or say that only review holds this rule.
- **3.P1.b** The "no e-mail per row in a bulk job" rule has no guard and cannot be obeyed [read]. `enroll()` and `cancel()` always send (`enrollments/services.py:43`, `:66`), and the admin bulk action already calls `cancel()` per row (`enrollments/admin.py:19`). An import must go through `enroll()` (`AGENTS.md:57`) and so breaks `AGENTS.md:56`. The post-mortem left this open (`docs/postmortems/2024-03-bulk-confirmations.md:21`).
  - Fix: a `notify=False` path, used by the admin action, with a test.
- **3.P2.a** Fewer than 50% of the rules are enforced by a tool [measured].
- **3.P2.b** Nothing fails when a confirmed `Enrollment` is created outside `enroll()` — `AGENTS.md:57`, `docs/postmortems/2024-09-overbooked-session.md:18`, `:19`, `enrollments/admin.py:7` [read]. The admin add form still allows it.
  - Fix: a test that scans for `Enrollment.objects.create`/`bulk_create` outside the service, and remove the add permission in the admin.
- **3.P3.a** Fewer than 50% of the rules say why they exist [measured].
- **3.P3.b** No full audit of the setup has been run yet [measured].
- **3.P3.c** The style rules and the "logic in services" convention have no linter or check — `AGENTS.md:43`, `:45`, `.github/workflows/ci.yml:20`, `docs/adr/0001-business-logic-in-services.md:15` [read].
  - Fix: ruff in the CI job, and delete the lines it covers.

### Level 4 — Delegated (not there at all)

No skill, agent or command exists. That is a fact, not a debt, and nothing here is urgent while the levels below are open.

## What you can ask next

- "fix 1.P1.a", or "fix the P1 of level 1": one finding or one group, nothing else is touched.
- "show level 3": the detail of one level.
- "set aside <finding>": a check you do not want is recorded with your reason and no longer asked for.
- "guide me through the whole setup": the step-by-step path, one level at a time (`harness-init`, then `harness-step`).
- "audit everything": one verdict per file, with a written report (`harness-audit`).