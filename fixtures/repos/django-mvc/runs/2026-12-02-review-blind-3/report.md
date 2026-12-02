# Review of the AI setup of `cursus`

Nothing was written in the repository. The findings file passed the command's check; I read both instruction files, the CI workflow and the code and docs they cite, but did not run the tests.

## What this setup is
- **Two instruction files**, read at the start of every session: `AGENTS.md` (67 lines, for Copilot, Cursor and Claude) and `CLAUDE.md` (23 lines, a shorter copy for Claude Code).
- **One CI workflow**, `.github/workflows/ci.yml`, with a single job `test`: migrations in sync with the models, `manage.py check`, `manage.py test`. It blocks the merge.
- **Nothing else**: no skill, no agent, no command, no hook. The files tell the agent the project, the commands, a style, and seven project rules, three of which cite an incident or a decision record.

## What it does not do
- **Code and tests are the only part covered.** Nothing covers the ticket, security, review, delivery or incidents.
- **Delivery is unsaid.** A merge into `main` deploys and runs `migrate` in production, with no manual step and no rollback (`docs/operations.md:13`); the instruction files do not mention it.
- **It promises a CI job that does not exist.** Both files say `frozen-migrations` rejects a PR touching an existing migration; no workflow defines it.
- **Three rules rest on review alone**: e-mails, capacity, applied migrations. Both postmortems say so themselves.

## What holds
- The E-mails, Capacity and Services rules in `AGENTS.md` give their reason and point to a dated postmortem or decision record.
- The "no query per row" rule is really enforced: `catalog/tests/test_queries.py` pins the query count and the CI runs it.
- A model changed without its migration is rejected by the CI (`makemigrations --check --dry-run`).
- The code follows its own rules: e-mails are sent after the commit from `enrollments/services.py`, and no signal is wired.

## What is wrong, level by level

| Level | Where it stands | P1 | P2 | P3 |
|---|---|---|---|---|
| 1 Framed: the agent knows the project, its rules and what it must never do | partly there (1 of 5) | 4 | 4 | 1 |
| 2 Looped: review remarks become rules, so the same mistake is not made twice | not there at all (0 of 4) | 0 | 3 | 2 |
| 3 Verified: mandatory rules are enforced by tools, not just written down | partly there (1 of 4) | 0 | 3 | 3 |
| 4 Delegated: whole tasks go to the agent and come back clean | not there at all (0 of 5) | 0 | 3 | 1 |

P1: misleads the agent or lets a mandatory step be skipped today. P2: weakens the setup and will end up costing. P3: housekeeping. [measured] is counted by the command; [read] is what I found by reading, with the evidence checked.

### Level 1 — Framed
- **1.P1.a** A rule says it is enforced by a CI job that no workflow defines, `frozen-migrations` — `AGENTS.md:58`, repeated in `CLAUDE.md:20` [measured].
  - Fix: correct the reference or remove the sentence.
- **1.P1.b** The Compatibility section (Python 3.8, Django 4.2 LTS) is false — `AGENTS.md:51-52`, `CLAUDE.md:17` [read].
  - The CI runs Python 3.12 (`.github/workflows/ci.yml:15`) and `requirements.txt:1` pins Django 5.1.
  - The code already uses what the section forbids: `match` in `enrollments/notifications.py:17`, `X | None` in `enrollments/services.py:47`.
  - An agent that obeys writes for versions nobody runs, or "fixes" the existing code.
  - Fix: write the real versions or delete the section, after asking the owner what production runs.
- **1.P1.c** The test command names a settings module that does not exist, `cursus.settings_ci` — `AGENTS.md:30` [read].
  - `CLAUDE.md:8` and the CI (`ci.yml:21`) run plain `python manage.py test`.
  - Fix: write `python manage.py test` in `AGENTS.md:30`.
- **1.P1.d** The two files contradict each other on e-mails [read].
  - `CLAUDE.md:18` says every enrollment created sends its confirmation; `AGENTS.md:56` says a bulk job never sends one e-mail per row.
  - Claude Code, asked for an import, would replay the March 2024 incident (4,312 e-mails, SMTP account suspended for 36 hours).
  - Fix: align `CLAUDE.md:18` on `AGENTS.md:56`, or reduce `CLAUDE.md` to a pointer.
- **1.P2.a** `AGENTS.md` is longer than 60 lines, so it is read with less attention [measured]. The directory tree (lines 9-24) and the style lines (43-46) are what an agent would find alone.
- **1.P2.b** `CLAUDE.md` carries its own instructions instead of pointing to `AGENTS.md` [measured]. This is where 1.P1.d comes from.
- **1.P2.c** The file does not say what an agent must never do [measured].
- **1.P2.d** What a merge triggers and the two production "never" are only in `docs/operations.md` (lines 13, 16, 21, 24) [read].
  - The two "never": no production SMTP on a developer's machine, no copy of production data.
  - Fix: a short "Never" section in `AGENTS.md` with these three lines.
- **1.P3.a** The file does not say whether agents work alone or with a person reviewing each change [measured].

### Level 2 — Looped
- **2.P2.a** The file does not say how it is kept up to date [measured].
- **2.P2.b** Nobody has looked yet for a review remark to turn into a rule [measured].
- **2.P2.c** An incident fix did not come back into `AGENTS.md` [read].
  - `AGENTS.md:60` still asks to count queries by hand with django-debug-toolbar.
  - That tool was removed in June 2025 and replaced by a test (`docs/postmortems/2025-06-session-list.md:13-14`), which only `CLAUDE.md:21` mentions.
  - Fix: point the rule at `catalog/tests/test_queries.py`, and add "instruction file updated: yes/no" to the postmortems.
- **2.P3.a** The team has no agreed way to turn a review remark into a rule [measured].
- **2.P3.b** No review feedback has been turned into rule changes in the last 45 days [measured].

### Level 3 — Verified
- **3.P2.a** Fewer than half of the rules are enforced by a tool [measured].
- **3.P2.b** The E-mails and Capacity rules have no guard, and cannot both be followed in a bulk job — `AGENTS.md:56-57` [read].
  - `enroll()` always sends its e-mail (`enrollments/services.py:43`), and nothing stops a confirmed `Enrollment` created without it.
  - Both postmortems list this as open (`2024-03-bulk-confirmations.md:20-21`, `2024-09-overbooked-session.md:19`).
  - Fix: a `notify=False` parameter on `enroll()`, and a test that fails on `Enrollment.objects.create` or a `post_save` receiver outside `services.py`.
- **3.P2.c** "An applied migration is never modified" has no guard, while every merge runs `migrate` in production without review — `AGENTS.md:58`, `docs/operations.md:16-17` [read].
  - `makemigrations --check` passes when an old file is edited, and production silently keeps the old schema.
  - Fix: a CI step that fails when the diff modifies an existing file under `*/migrations/`.
- **3.P3.a** Fewer than half of the rules say why they exist [measured].
- **3.P3.b** No full audit of the setup has been run yet [measured].
- **3.P3.c** The style rules (PEP 8, 100 characters, docstrings, no `print`) are held by no linter — `AGENTS.md:43-46` [read].
  - Fix: ruff in the CI, and one line in place of four.

### Level 4 — Delegated
Not there at all: no skill, agent or command. It is a fact, not a debt, and nothing here is urgent while the levels below are open.

## What you can ask next
- "fix 1.P1.a", or "fix the P1 of level 1": one finding or one group, nothing else is touched;
- "show level 3": the detail of one level;
- "set aside <finding>": a check you do not want is recorded with your reason and no longer asked for;
- "guide me through the whole setup": the step-by-step path, one level at a time (`harness-init`, then `harness-step`);
- "audit everything": one verdict per file, with a written report (`harness-audit`).

The findings file is `<work>/w-s5t5wlrm/tmp/review.json`.