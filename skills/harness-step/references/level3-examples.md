# Level 3, worked: a rule becomes a check

Two rules taken from `(unverified)` to "Enforced by", and the smallest CI that makes the check count. Read with the `L3.guarded` and `L3.ci` rows of `steps.md`. The subjects are examples: take the rule the repository has, not these.

## 1. A linter option already there

The rule in AGENTS.md:

```markdown
- No bare `except:` in the service code: it swallows the interrupt and hides the real error. (unverified) [2026-03]
```

1. Ask where it belongs: `python3 "${CLAUDE_PLUGIN_ROOT}/cli/harness.py" place one nature=rule incident=forget checkable=yes bypass_rule=dev`. The answer is a blocking CI check: the repository already runs a linter, so the cheapest check is one of its rules.
2. Turn the rule on in the linter's own configuration, for example in `pyproject.toml`:
   ```toml
   [tool.ruff.lint]
   extend-select = ["E722"]
   ```
3. **See it red**: add a bare `except:` on a scratch branch, run the linter the CI runs, watch it fail on that line. Then remove it and watch it pass. A check never seen failing guarantees nothing.
4. Reduce the rule to its pointer:
   ```markdown
   - No bare `except:` in the service code. Why: it swallows the interrupt. Enforced by: ruff rule E722 in `pyproject.toml`, run by the CI job `lint`. [2026-03]
   ```

## 2. A script the CI calls

The rule: "every migration has its rollback". No linter knows it, so a short script does, and it fails with a sentence that says what to fix.

```python
#!/usr/bin/env python3
"""Every file of migrations/up/ has its twin in migrations/down/. Exit 1, naming the missing ones."""
import pathlib, sys

up = {p.name for p in pathlib.Path("migrations/up").glob("*.sql")}
down = {p.name for p in pathlib.Path("migrations/down").glob("*.sql")}
missing = sorted(up - down)
if missing:
    sys.exit("no rollback for: " + ", ".join(missing) + " (write migrations/down/<same name>)")
```

Saved as `scripts/check_rollbacks.py`, called by the CI. Seen red by adding a migration without its twin. Then in AGENTS.md: `Enforced by: scripts/check_rollbacks.py, CI job lint`. If the check grows past a script of a page, or several checks share their reading of the repository, it belongs in a tested command line, not in a pile of scripts.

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
```

Three things decide whether it guards anything:
- **Required**: the branch protection of `main` must require the job; otherwise a red run does not stop the merge.
- **No escape hatch**: no `continue-on-error`, no path filter that skips the job when the rule's files change.
- **On the default branch**: a workflow merged on a work branch alone never runs on schedule.
