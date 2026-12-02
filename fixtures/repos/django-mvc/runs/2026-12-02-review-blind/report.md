The review is done and the findings file passed the command's check; here is the answer.

## What this setup is

- **Project:** Cursus, a Django monolith for training-session enrollments, where a merge into `main` deploys to production.
- **Pieces:** two instruction files (files the agent reads at the start of every session), `AGENTS.md` (67 lines) and `CLAUDE.md` (23 lines), plus one CI workflow, `.github/workflows/ci.yml`.
- **Who calls what:** nothing calls anything. `CLAUDE.md` is a shorter hand-written copy of `AGENTS.md`, not a pointer to it.
- **What the CI runs:** a single job, `test`, with `makemigrations --check --dry-run`, `manage.py check` and `manage.py test`.
- **Not present:** no skills, agents, commands, hooks or plugin manifest.

## What it does not do

- **Ticket, security, review, delivery, incidents:** nothing covers them. Merging into `main` deploys and runs `migrate` with no review and no rollback (`docs/operations.md:13`), and no instruction file says so.
- **Promised in prose, held by no code:**
  - the `frozen-migrations` CI job;
  - "a bulk job never sends one e-mail per row";
  - "every enrollment goes through `enroll()`";
  - the style rules;
  - "logic lives in services".
- **Learning:** post-mortems are written in `docs/postmortems/`, but nothing carries their fixes back into the instruction files.

## What holds

- The CI is real and blocking, and it catches a forgotten migration.
- `catalog/tests/test_queries.py` pins the query count of the list pages, so the "no query per row" rule is truly enforced.
- `enrollments/tests/test_services.py:106` proves that saving an enrollment sends no e-mail, so the "no signal" half of the e-mail rule is enforced.
- The e-mail and capacity rules in `AGENTS.md` give their reason and link to their incident.

## What is wrong, level by level

| Level | Where it stands | P1 | P2 | P3 |
|---|---|---|---|---|
| 1 Framed: the agent knows the project, its rules and what it must never do | partly there (1 of 5) | 3 | 6 | 2 |
| 2 Looped: review remarks become rules | not there at all (0 of 4) | 0 | 3 | 2 |
| 3 Verified: mandatory rules are enforced by tools | partly there (1 of 4) | 2 | 2 | 3 |
| 4 Delegated: whole tasks go to the agent | not there at all (0 of 5) | 0 | 3 | 1 |

P1 misleads the agent or lets a mandatory step be skipped today; P2 weakens the setup and will end up costing; P3 is housekeeping. `[measured]` findings are counted by the command; the others I read, and the command checked their evidence.

**P1 — five handles, four distinct problems**

- **1.P1.b — the test command does not exist.** `AGENTS.md:30` gives `python manage.py test --settings=cursus.settings_ci`, but there is only `cursus/settings.py`. The CI runs plain `manage.py test` (`.github/workflows/ci.yml:21`).
  - Fix: replace the line with `python manage.py test`.
- **1.P1.c — the Compatibility section is false.** `AGENTS.md:51-52` and `CLAUDE.md:17` say Python 3.8 and Django 4.2. The CI runs 3.12 (`ci.yml:15`) and `requirements.txt:1` pins Django 5.1. The code already uses `match` (`enrollments/notifications.py:17`), `X | None` (`enrollments/services.py:47`) and a Django 5.1 constraint (`catalog/models.py:48`).
  - Fix: state the real versions or delete the section; the owner should confirm which Python the production host runs.
- **3.P1.a (same problem as 1.P1.a [measured]) — the `frozen-migrations` job does not exist.** `AGENTS.md:58` and `CLAUDE.md:20` say it rejects any PR touching an existing migration; the CI has one job, `test` (`ci.yml:9`). An edited migration passes the tests and is never applied in production (`docs/operations.md:17`).
  - Fix: add the job, or remove "Enforced by" from both files until it exists.
- **3.P1.b — the bulk e-mail rule has no guard and the admin action already breaks it.** `cancel_selected` loops on `services.cancel()` (`enrollments/admin.py:18`), which sends one promotion e-mail per freed seat (`enrollments/services.py:66`). That is the pattern that got the SMTP account suspended in March 2024.
  - Fix: add a `notify` argument to `cancel()`, pass `notify=False` from the admin action, and test that the outbox stays empty.

**P2**

- **1.P2.d — the two bulk rules cannot both be obeyed.** A bulk job must go through `enroll()` (`AGENTS.md:57`) and must not send one e-mail per row (`AGENTS.md:56`), but `enroll()` always sends (`services.py:43`). `CLAUDE.md:18` also says "every enrollment created sends its confirmation", which is false in the code.
- **1.P2.e (with 1.P2.b [measured]) — `CLAUDE.md` is a copy that has diverged.** `AGENTS.md:60` still asks to count queries by hand with django-debug-toolbar, removed in June 2025; `CLAUDE.md:21` names the test. The two files also give different test commands.
  - Fix: reduce `CLAUDE.md` to a pointer to `AGENTS.md`.
- **1.P2.f (with 1.P2.c [measured]) — the "never do" list is missing.** Deploy on merge, never pointing a machine at the production SMTP, and never copying the production database are only in `docs/operations.md:13,16,21,24`.
- **1.P2.a [measured] — `AGENTS.md` is longer than 60 lines.**
- **2.P2.c (with 2.P2.a and 2.P2.b [measured]) — nothing carries an incident back into the rules.** The June 2025 post-mortem replaced the hand count with a test (`docs/postmortems/2025-06-session-list.md:13`), and `AGENTS.md:60` was never updated. The file has no owner and no dates.
- **3.P2.b — "every enrollment goes through `enroll()`" is held by review only.** The admin add form still creates a confirmed enrollment (`enrollments/admin.py:7`). The tests run under SQLite, which ignores the lock (`docs/postmortems/2024-09-overbooked-session.md:18`), so removing it leaves the CI green.
- **3.P2.a [measured] — fewer than half of the rules are enforced by a tool.**

**P3**

- **1.P3.b — about a third of `AGENTS.md` is chat-era advice.** "Think step by step", "always give the complete file", "clear names" and the folder tree (`AGENTS.md:36,38,44,9`) cost attention and bury the incident rules.
- **1.P3.a [measured] — the file does not say whether agents work alone or with a reviewer.**
- **2.P3.a and 2.P3.b [measured] — no agreed way to turn a review remark into a rule, and none turned in the last 45 days.**
- **3.P3.c — the style and architecture rules have no linter.** No tool is installed (`requirements.txt:1`), and the existing views already lack the required docstrings (`enrollments/views.py:14`).
- **3.P3.a and 3.P3.b [measured] — fewer than half of the rules say why they exist; no full audit has been run.**

**Level 4 — not there at all.** There are no skills, agents or commands; that is a fact, not a debt, while the levels below are open.

Nothing was written in the repository. The findings file is `<work>/w-59ben7q7/tmp/review.json`.

## What you can ask next

- "fix 1.P1.a", or "fix the P1 of level 1": one finding or one group, nothing else is touched;
- "show level 3": the detail of one level;
- "set aside <finding>": a check you do not want is recorded with your reason and no longer asked for;
- "guide me through the whole setup": the step-by-step path, one level at a time (`harness-init`, then `harness-step`);
- "audit everything": one verdict per file, with a written report (`harness-audit`).