# Level 3, worked: a rule becomes a check

Two rules taken from `(unverified)` to "Enforced by", and the smallest CI that makes the check count. Read with the `L3.guarded` and `L3.ci` rows of `steps.md`. The subjects are examples: take the rule the repository has, not these.

## 1. A linter option already there

The rule in AGENTS.md:

```markdown
- Every function of the service code says what it returns. (unverified) [2026-03]
```

1. Ask where it belongs: `python3 "${CLAUDE_PLUGIN_ROOT}/cli/harness.py" place one nature=rule incident=forget checkable=yes bypass_rule=dev`. The answer is a blocking CI check: the repository already runs a linter, so the cheapest check is one of its rules.
2. Look first whether the linter already checks it: many rules are on by default, and turning on a rule already on changes nothing. Here it is off by default, so turn it on in the linter's own configuration, for the folder the rule is about, for example in `pyproject.toml`:
   ```toml
   [tool.ruff.lint.per-file-ignores]
   "!src/service/**" = ["ANN201"]

   [tool.ruff.lint]
   extend-select = ["ANN201"]
   ```
3. **See it red**: add a function without a return annotation under `src/service/` on a scratch branch, run the linter the CI runs, watch it fail on that line. Then fix it and watch it pass. A check never seen failing guarantees nothing.
4. Reduce the rule to its pointer:
   ```markdown
   - Every function of the service code says what it returns. Why: <the incident>. Enforced by: ruff rule ANN201 in `pyproject.toml`, run by the CI job `check`. [2026-03]
   ```

## 2. A script the CI calls

The rule: "every migration has its rollback". No linter knows it, so a short script does, and it fails with a sentence that says what to fix.

```python
#!/usr/bin/env python3
"""Every file of migrations/up/ has its twin in migrations/down/. Exit 1, naming the missing ones."""
import pathlib, sys

root = pathlib.Path(__file__).resolve().parent.parent          # the repository, wherever it is run from
if not (root / "migrations/up").is_dir():
    sys.exit("no migrations/up folder: this check reads nothing, fix its path")
up = {p.name for p in (root / "migrations/up").glob("*.sql")}
down = {p.name for p in (root / "migrations/down").glob("*.sql")}
missing = sorted(up - down)
if missing:
    sys.exit("no rollback for: " + ", ".join(missing) + " (write migrations/down/<same name>)")
```

Saved as `scripts/check_rollbacks.py`, called by the CI. Seen red by adding a migration without its twin, then green once the twin is written. A check that finds nothing to read fails instead of passing. Then in AGENTS.md: `Enforced by: scripts/check_rollbacks.py, CI job check`. If the check grows past a script of a page, or several checks share their reading of the repository, it belongs in a tested command line, not in a pile of scripts.

## 3. The smallest CI that counts

`L3.ci` asks for a CI that runs the commands AGENTS.md confirms. On GitHub:

```yaml
# .github/workflows/ci.yml
name: CI
on:
  pull_request:
  push:
    branches: [main]
jobs:
  check:
    runs-on: ubuntu-24.04
    steps:
      - uses: actions/checkout@v4
      - run: make lint      # the commands of AGENTS.md, exactly as written there
      - run: make test
      - run: python3 scripts/check_rollbacks.py
```

Three things decide whether it guards anything:
- **Required**: the branch protection of `main` must require the job (`check` here); otherwise a red run does not stop the merge.
- **No escape hatch**: no `continue-on-error`, and no path filter on a job that is not required, which then simply does not run when the rule's files change.
- **The workflow can be rewritten by the change it checks**: a pull request runs its own copy of the file. What protects is the forge: required review of the workflow files, or a rule that keeps them to the owners.
