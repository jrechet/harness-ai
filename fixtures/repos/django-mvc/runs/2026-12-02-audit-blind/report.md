The audit is written. Nothing in the repository was changed apart from three new files in `.harness/`. I read the tests but did not run them.

## Where this leaves you

```
· 0 None       no instructions: the agent starts from zero at every session   ← you are here
· 1 Framed     the agent knows the project, its rules and what it must never do
· 2 Looped     review remarks become rules, so the same mistake is not made twice
· 3 Verified   mandatory rules are enforced by tools, not just written down
· 4 Delegated  whole tasks go to the agent and come back clean
```

The audit does not move the level. Level 1 still needs four things: a stated working mode, a file under 60 lines, a `CLAUDE.md` that points to `AGENTS.md`, and a list of what an agent must never do. What the audit adds is the audit that level 3 asks for, with two urgent findings open, and one broken reference explained: the CI job `frozen-migrations` does not exist.

## In a few lines

**Health score: 24 / 100.** The agent is a pillar here, not an accelerator: three rules born of real incidents hold only because an assistant reads them.

**"Cut the agent" test: failed, 5 leaks.** A leak is a mandatory rule that lives only in text. If both instruction files were deleted, the CI would still catch a forgotten migration and a per-row query on the two list pages it tests. It would let through everything below.

Urgent findings (verdict PUSH_DOWN: move the rule from written text into code that enforces it):

- **Frozen migrations** — `AGENTS.md:58` and `CLAUDE.md:20` say a CI job `frozen-migrations` rejects any PR that edits an applied migration. `.github/workflows/ci.yml` has only the `test` job. An edited migration passes the tests and merges, and production keeps the old schema.
- **Capacity** — `AGENTS.md:57` says every enrollment goes through `enroll()`. Nothing enforces it: the admin add form in `enrollments/admin.py` still creates confirmed enrollments directly. The row lock is also never exercised, because the tests run on SQLite.

Next in priority:

- **Bulk e-mails** — `AGENTS.md:56` is half enforced: a test proves a plain save sends nothing, but nothing guards "no e-mail per row in a bulk job". The admin action at `enrollments/admin.py:16` already loops on `cancel()`, which queues one promotion e-mail per freed seat.
- **`AGENTS.md` misleads in places** — line 30 gives a test command whose settings module does not exist, and line 60 asks for a manual check with django-debug-toolbar, which was removed. Lines 51–52 impose Python 3.8 and Django 4.2, while the code uses `match` and `X | None`, the CI runs 3.12 and `requirements.txt` pins Django 5.1.
- **`CLAUDE.md` has drifted** — line 18 says every enrollment created sends its confirmation, the opposite of the bulk rule from the March 2024 incident.

The three actions that change most:

1. Add a blocking CI step that fails any PR touching an existing migration file.
2. Add a test forbidding `Enrollment` creation outside `enrollments/services.py`, close the admin add form, and run a concurrency test on PostgreSQL in CI.
3. Rewrite `AGENTS.md` (real commands, "Enforced by" lines, working mode, never-do list) and reduce `CLAUDE.md` to a pointer to it.

## Questions to the owner

1. **Which Python does production run?** The instruction files say 3.8; the code, the CI (3.12) and Django 5.1 say otherwise. An agent obeying the line would rewrite working code downwards. Default: remove both lines and state 3.12.
2. **Is the Django 4.2 LTS constraint still in force?** The project already uses 5.1 APIs. Default: remove the line.
3. **Does anyone still paste assistants' answers into the editor** (`AGENTS.md:38`, "always give the complete file")? For assistants that edit in place it only causes whole-file rewrites. Default: remove the line.
4. **Did a `frozen-migrations` job ever exist?** This decides between restoring it and writing it. Default: write it as a step of `ci.yml`.
5. **Should the admin "Cancel the selected enrollments" action send one promotion e-mail per freed seat?** The March 2024 decision says admin actions save without notifying. Default: follow the decision; the action promotes without sending and shows staff who to notify.
6. **May staff add a confirmed enrollment by hand in the admin, past capacity?** This decides whether the capacity check closes that form or keeps a deliberate exception. Default: close the form and offer an action that calls `enroll()`.
7. **Do agents work alone, or does a person review each change?** A merge to `main` deploys and migrates production with no rollback. Default: every change is reviewed; the agent never merges or pushes to `main`.
8. **What must an agent never do?** `docs/operations.md` gives three candidates that no instruction file repeats: never use the production SMTP, never copy production data, never merge to `main` itself. Default: add these three.
9. **Is `main` protected, and does the host wait for a green CI before deploying?** Neither is visible from the repository. Default: treat as not guaranteed, and turn on required review and the required `test` check.
10. **Are French answers and French commit messages still wanted?** Code, docs and the only commit are in English. Default: keep both lines.

## Where to read the rest

- Report: `<work>/w-_xam2g4g/repo/.harness/audit.md`
- Data: `<work>/w-_xam2g4g/repo/.harness/audit.json`
- Page to open in a browser: `<work>/w-_xam2g4g/repo/.harness/state.html`