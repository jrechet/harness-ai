# Review of the AI setup of `cursus`

Nothing was written in the repository. The findings file passed the command's evidence check: `<work>/w-ne6h50ke/tmp/review.json`.

## 1. What this setup is

- Two instruction files, read by the agent at the start of every session: `AGENTS.md` (67 lines, for any assistant) and `CLAUDE.md` (23 lines, "the essentials of AGENTS.md, shorter").
- One CI workflow, `.github/workflows/ci.yml`, with a single job `test`: migrations in sync with models, `manage.py check`, `manage.py test`. It blocks the merge.
- No skills, agents, commands, hooks or plugin manifest.
- The real knowledge sits in `docs/`: three postmortems, one decision record and `docs/operations.md`. The instruction files quote part of it.

## 2. What it does not do

- **Delivery is invisible to the agent.** A merge into `main` deploys to production and runs `migrate`, with no review and no rollback (`docs/operations.md:13-16`). The instruction files only say "one PR to `main`".
- **Most rules are prose only.** Capacity, bulk e-mails, frozen migrations, dates and style have no test, lint rule or CI job behind them.
- **Nothing covers tickets, security, review or incidents.** Postmortems are written by hand and do not flow back: the June 2025 fix never reached `AGENTS.md:60`.
- **Nothing is delegated.** There is no skill, agent or command, so every task relies on the two files being right.

## 3. What holds

- The project rules in `AGENTS.md:56-62` are good: each names its incident, with figures and a link to the postmortem.
- Three rules are really enforced by the `test` job:
  - list pages are pinned by a query count in `catalog/tests/test_queries.py`;
  - a forgotten migration fails `makemigrations --check`;
  - saving an enrollment sends no e-mail (`enrollments/tests/test_services.py:106`).
- The CI is short, and it runs the same commands as the README.

## 4. What is wrong, level by level

P1 means it misleads the agent or lets a mandatory step be skipped today; P2 weakens the setup and will end up costing; P3 is housekeeping. "Measured" findings are counted by the command; the others I read, and their evidence was checked.

| Level | Where it stands | P1 | P2 | P3 |
|---|---|---|---|---|
| 1 Framed: the agent knows the project, its rules and what it must never do | partly there (1 of 5) | 4 | 5 | 2 |
| 2 Looped: review remarks become rules | not there at all (0 of 4) | 0 | 2 | 2 |
| 3 Verified: mandatory rules are enforced by tools | partly there (1 of 4) | 1 | 3 | 3 |
| 4 Delegated: whole tasks go to the agent and come back clean | not there at all (0 of 5) | 0 | 3 | 1 |

### Level 1 — Framed

- **1.P1.a** (measured) A rule says it is enforced by the CI job `frozen-migrations`, which no workflow defines — `AGENTS.md:58`, repeated in `CLAUDE.md:20`.
- **1.P1.b** The compatibility rule (Python 3.8, Django 4.2) is false — `AGENTS.md:51-52`, `CLAUDE.md:17`.
  - The CI runs Python 3.12 (`.github/workflows/ci.yml:15`) and `requirements.txt:1` pins Django 5.1.
  - The code already uses what the rule forbids: `match` in `enrollments/notifications.py:17`, `CheckConstraint(condition=)` in `catalog/models.py:48`.
  - Fix: ask the owner what production really runs, then align or remove both lines.
- **1.P1.c** The test command in `AGENTS.md:30` uses `--settings=cursus.settings_ci`, a module that does not exist. `CLAUDE.md:8` and the CI run plain `python manage.py test`.
- **1.P1.d** The two files contradict each other on e-mails.
  - `CLAUDE.md:18`: "every enrollment created sends its confirmation".
  - `AGENTS.md:56`: a bulk job never sends one e-mail per row.
  - An import written from `CLAUDE.md` replays the March 2024 incident (4,312 e-mails, SMTP account suspended).
- **1.P2.a** (measured) `AGENTS.md` is longer than 60 lines.
- **1.P2.b** (measured) `CLAUDE.md` carries its own instructions instead of pointing to `AGENTS.md`; this is the root of 1.P1.d and 1.P2.d.
- **1.P2.c** (measured) Neither file says what an agent must never do.
- **1.P2.d** `AGENTS.md:60` asks for a manual query count with django-debug-toolbar, which was removed (`docs/postmortems/2025-06-session-list.md:14`). The real guard is only named in `CLAUDE.md:21`.
- **1.P2.e** Merge means production deployment, and the two prohibitions (production SMTP, copies of production data) are only in `docs/operations.md:13,21,24`. This is the content 1.P2.c lacks.
- **1.P3.a** (measured) The file does not say whether agents work alone or with a person reviewing each change.
- **1.P3.b** `AGENTS.md:9-24` (a file tree the README already has) and `AGENTS.md:36-38` (chat-era advice such as "always give the complete file, we paste your answer") cost attention.

### Level 2 — Looped

Not there at all: nothing turns a review remark or a postmortem into a rule.

### Level 3 — Verified

- **3.P1.a** The capacity rule (`AGENTS.md:57`) has no guard.
  - A confirmed `Enrollment` created outside `services.enroll()` passes the CI, and the admin add form allows it (`enrollments/admin.py:7-8`).
  - The postmortem itself lists this as open (`docs/postmortems/2024-09-overbooked-session.md:18-19`); the tests run under SQLite, which ignores the lock.
  - Fix: a test that fails on `Enrollment.objects.create` or `bulk_create` outside `services.py`, and remove the add permission in the admin.
- **3.P2.a** (measured) Fewer than half of the rules are enforced by a tool.
- **3.P2.b** The "no e-mail per row in a bulk job" rule has no guard and the code already breaks it. The admin action `cancel_selected` calls `services.cancel()` per row (`enrollments/admin.py:18-19`), which sends one promotion e-mail each (`enrollments/services.py:66`).
- **3.P2.c** The frozen-migrations rule has no guard at all, while every merge migrates production without review (`docs/operations.md:16-17`). The CI only checks that models and migrations are in sync (`.github/workflows/ci.yml:18-19`). This is the cause behind 1.P1.a; the fix is a job that fails when a PR modifies an existing migration file.
- **3.P3.a** (measured) Fewer than half of the rules say why they exist.
- **3.P3.b** (measured) No full audit has been run.
- **3.P3.c** The style rules (`AGENTS.md:43-46`) have no linter, and the code does not follow the docstring rule (`enrollments/views.py:14`).

### Level 4 — Delegated

Not there at all: no skill, agent or command exists.

## 5. What you can ask next

- "fix 1.P1.a", or "fix the P1 of level 1": one finding or one group, nothing else is touched;
- "show level 3": the detail of one level;
- "set aside <finding>": a check you do not want is recorded with your reason and no longer asked for;
- "guide me through the whole setup": the step-by-step path, one level at a time (`harness-init`, then `harness-step`);
- "audit everything": one verdict per file, with a written report (`harness-audit`).