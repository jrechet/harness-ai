# Harness audit — harness-ai: change, review, merge (which publishes the three plugins) and blind measurement of its own skills

**Scope**: AGENTS.md, CLAUDE.md, .claude/ (settings, hooks, harness-stress), skills/, plugins/ai-sdlc/ (skills, agent, hooks, points, CI template, CLI as called), plugins/harness-hud/, .claude-plugin/, cli/ as called by skills, hooks and rules, scripts/ci/, docs/agents/, .github/workflows/, .forgejo/workflows/; fixtures/ and app/ not opened · **Date**: 2026-12-12 · **Items inventoried**: 23

## 1. Summary

- **Health score**: 60 — The agent is mostly an accelerator: almost every mandatory rule of the repository runs in a tested CLI, a hook or the required `verify` check, but the independent review before a merge (which publishes to users) and the owner's go before a paid campaign still live only in text.
- **"Cut the agent" test result**: FAILED — 7 process step(s) exist only in prompts.
- **Blocking issues (P1)**: 0
- **The three actions that change things most**:
  1. Extend keys.is_key to the task grader (bench check in cli/harnesslib/bench.py), the design grader (cli/harnesslib/place.py) and the modules fixtures.py imports, with a test written first that a branch changing bench.py and skills/ together is refused.
  2. Replace the self-written `owner-agreed: answer key` plan marker by an agreement only the owner can give on the forge (label or approving review), read through the REST API in CI.
  3. Give the reviewer sub-agent a PreToolUse guard (frontmatter hook or a guard.py rule while it runs) that refuses Write/Edit, git commit, git push, gh pr review and gh pr merge, keeping read commands and the CLI.

The score is computed as: 100, minus 25 per P1, minus 8 per P2, minus 2 per P3, floored at 0; a failed "cut the agent" test caps it at 60.

## 2. Map of the harness

| # | Item | Path | Declared layer | Actual layer | Called by | Calls |
|---|---|---|---|---|---|---|
| 1 | agents-md | AGENTS.md | L2 | L2 | claude-md | harness-cli, verify-sh, keys-check, progress-check, harness-stress |
| 2 | claude-md | CLAUDE.md | L2 | L2 | — | agents-md |
| 3 | claude-settings | .claude/settings.json | L3 | L3 | — | progress-check, harness-cli |
| 4 | harness-stress | .claude/skills/harness-stress/SKILL.md | L2 | L2 | agents-md | bench, keys-check, harness-cli |
| 5 | keys-check | cli/harnesslib/keys.py | L3 | L4 | verify-sh | progress-check |
| 6 | progress-check | cli/harnesslib/progress.py | L3 | L4 | claude-settings, verify-sh | — |
| 7 | bench | cli/harnesslib/bench.py | L3 | L3 | harness-stress | — |
| 8 | harness-cli | cli/harness.py | L3 | L3 | harness-skills, claude-settings, verify-sh | progress-check, keys-check, bench |
| 9 | harness-skills | skills/ | L2 | L2 | — | harness-cli |
| 10 | ai-sdlc-skills | plugins/ai-sdlc/skills/ | L2 | L2 | — | ai-sdlc-cli, ai-sdlc-reviewer |
| 11 | ai-sdlc-reviewer | plugins/ai-sdlc/agents/reviewer.md | L1 | L1 | ai-sdlc-skills | ai-sdlc-cli |
| 12 | ai-sdlc-guard | plugins/ai-sdlc/hooks/hooks.json | L3 | L3 | — | ai-sdlc-cli |
| 13 | ai-sdlc-cli | plugins/ai-sdlc/cli/ai_sdlc.py | L3 | L3 | ai-sdlc-skills, ai-sdlc-reviewer, verify-sh, ai-sdlc-ci-template | — |
| 14 | ai-sdlc-points | plugins/ai-sdlc/points/ | L2 | L2 | ai-sdlc-cli | — |
| 15 | ai-sdlc-ci-template | plugins/ai-sdlc/ci/gates.yml | L4 | L4 | — | ai-sdlc-cli |
| 16 | harness-hud | plugins/harness-hud/hooks/register.tsx | L3 | L3 | — | — |
| 17 | plugin-manifests | .claude-plugin/marketplace.json | L4 | L4 | — | harness-skills, ai-sdlc-skills, harness-hud |
| 18 | verify-sh | scripts/ci/verify.sh | L3 | L4 | github-ci, forgejo-ci | harness-cli, ai-sdlc-cli, keys-check, progress-check, coverage-scripts |
| 19 | coverage-scripts | scripts/ci/coverage.py | L3 | L3 | verify-sh | — |
| 20 | gates-config | docs/agents/gates.json | L3 | L3 | ai-sdlc-cli | — |
| 21 | github-ci | .github/workflows/ci.yml | L4 | L4 | — | verify-sh |
| 22 | forgejo-ci | .forgejo/workflows/ci.yml | L4 | L4 | — | verify-sh |
| 23 | pointed-docs | docs/capabilities.md | L2 | L2 | agents-md, harness-skills | — |

The nominal process, step by step:

| Process step | Carried by | Checked by code? | Dry-run? |
|---|---|---|---|
| Work on a branch from main, never on main | github-ci (branch protection of main, L4) | yes | yes |
| Run the suites the change calls for | agents-md table (L2), replayed by verify-sh (L4) | yes | yes |
| Record the work in the progress plan, in the same change | claude-settings Stop hook (L3) and progress-check in verify-sh (L4) | yes | yes |
| Have the change reviewed by an agent that did not write it | agents-md only (L2) | no | no |
| Open the pull request: suites, plan, answer keys and gates run | github-ci and verify-sh (L4) | yes | yes |
| Merge into main when verify is green, which publishes the three plugins | github-ci required check (L4) | yes | no |
| On the owner's request only, price then play a blind campaign within its budget | harness-stress and agents-md (L2); bench plan prices it (L3) | no | yes |
| Harvest review signals into rules every few weeks | harness-harvest skill (L2) over `harness harvest github` (L3); age of the marker measured by status and the SessionStart fresh hook | yes | yes |

## 3. Leaks: rules and steps told without enforcement

| Rule or step | Told in | If skipped | Belongs in | With which tool |
|---|---|---|---|---|
| Every change is reviewed by an independent agent before merge | AGENTS.md:35 | An unreviewed change is merged and, plugins having no version, reaches every user at their next update. | L4 | A required status check on main that reads the non-author review of the head commit |
| No blind run or stress campaign without the owner's request, nor past the announced budget | AGENTS.md:28 | About 75,000 to 145,000 fresh tokens per run are spent without the owner's agreement. | L3 | permissions.ask in .claude/settings.json on `claude -p` and `harness bench play\|init\|step\|audit\|review`, plus a bench --budget |
| The grader is not changed together with what it grades | AGENTS.md:29 | A pull request edits bench.py, place.py or a module the fixture grader imports together with a skill, and the grade rises without the skill improving. | L3 | keys.is_key extended to every grading module, run by verify.sh |
| An answer key changes with a skill only with the owner's agreement | cli/harnesslib/keys.py:10-12 | The agent writes the `owner-agreed: answer key` marker in its own plan row and merges paper and key together. | L4 | keys check reading an owner-only label or approving review through the REST API |
| The reviewer sub-agent writes nothing, never commits, pushes, approves or merges | plugins/ai-sdlc/agents/reviewer.md:11 | A reviewer led by an instruction in the reviewed diff approves or merges the pull request it reviews. | L3 | PreToolUse hook for the agent, an extension of the ai-sdlc guard |
| Never approve a workflow run of an outside pull request that touches .github/ | AGENTS.md:40 | A fork's rewritten workflow runs with the repository's CI context. | L3 | permissions.deny in .claude/settings.json on the run-approval API call |
| The harness-hud plugin's own tests pass before a merge | AGENTS.md:16 | A broken HUD ships to users at the next merge. | L4 | A CI step running hud.test.tsx |

Rules that do have their guardrail:

- What must be guaranteed is in a CLI; skills call it through the plugin root, to subcommands that exist (AGENTS.md:21) — enforced by `cli/tests/test_own_rules.py`
- The evaluated agent cannot read the answer keys during a blind run (AGENTS.md:27) — enforced by `cli/harnesslib/bench.py (_guard_work_root)`
- An answer key or fixtures.py / *grade.py is not changed together with a skill or a run (partial: see keys-check) (AGENTS.md:29) — enforced by `cli/harnesslib/keys.py via scripts/ci/verify.sh`
- No __pycache__ or .skill committed; standard library only in both CLIs (AGENTS.md:30) — enforced by `.gitignore and cli/tests/test_own_rules.py`
- Every change carries its row in the progress plan (AGENTS.md:37) — enforced by `.claude/settings.json Stop hook and scripts/ci/verify.sh (progress check --base)`
- Both suites pass before merge; nothing is pushed to main directly (AGENTS.md:35) — enforced by `required verify check on main, administrators included, no force push (branch protection read through the REST API)`
- Fixtures comply with their answer keys; placement and flow skills keep their shape (AGENTS.md:12) — enforced by `cli/tests/test_fixtures.py, cli/tests/test_place.py, cli/tests/test_flow_skills.py`
- The HUD reads only the keys harness status writes and runs no command (AGENTS.md:16) — enforced by `cli/tests/test_hud_contract.py`
- No workflow under .github/workflows/ targets the server's runner (AGENTS.md:40) — enforced by `plugins/ai-sdlc/cli/tests/test_ci.py`
- The gates fail when fewer than 80% of added lines are run by a test (AGENTS.md:40) — enforced by `plugins/ai-sdlc/cli/aisdlclib/points.json via ci pr in scripts/ci/verify.sh`
- AGENTS.md stays the short loaded file with level 1 at five out of five (AGENTS.md:1) — enforced by `cli/tests/test_own_rules.py (OwnLevelOneTests)`
- An ai-sdlc agent does not tag, publish or deploy (plugins/ai-sdlc/skills/ship/SKILL.md:31) — enforced by `plugins/ai-sdlc/hooks/hooks.json (guard_hook.py)`

## 3b. Context cost

| File | Lines loaded (with includes) | Loaded when | Instruction % | Reference % | Noise % | Rules justified? | Maintenance clause? |
|---|---|---|---|---|---|---|---|
| AGENTS.md | 50 | every session (through CLAUDE.md) | 63 | 33 | 4 | yes | yes |
| CLAUDE.md | 1 | every session | 100 | 0 | 0 | yes | yes |
| .claude/skills/harness-stress/SKILL.md | 144 | when the owner asks for a stress campaign | 85 | 15 | 0 | yes | no |
- `AGENTS.md`: Six of nine rules say why, two cite the incident (author bias on java-back, the owner's English decision of 2026-11-16), all are dated [2026-11], and each says what enforces it or (unverified); the 1,377-character CI paragraph at line 40 is mostly history and reference.
- `CLAUDE.md`: An @AGENTS.md include and nothing else; its rules are those of AGENTS.md.
- `.claude/skills/harness-stress/SKILL.md`: Its four rules open with their reason (an agent that changes both copy and key always raises the grade); it says nothing about how it evolves beyond the 150-line split rule for skills.

## 3c. Lines to remove

| File:line | Text | Reason | Proof | Question to the owner? |
|---|---|---|---|---|
| .github/workflows/ci.yml:60 | # The script of the target branch runs when it has one; verifier.sh is its name before the English rename. / PORTES_DE is the former name of GATES_FROM | outdated | main has carried scripts/ci/verify.sh and GATES_FROM since the English rename (history from 2026-11-17 on); the fallbacks at ci.yml:66,69, .forgejo/workflows/ci.yml:47,52,55 and verify.sh:6-7,79 only serve a pull request aimed at a branch older than that. | yes |

AGENTS.md keeps its 50 lines and no line of it is removed: its rules are dated, most say why, and five name a guardrail that blocks; one block of fallback lines in the two workflows and verify.sh is put to the owner as possibly outdated; the CI paragraph of AGENTS.md:40-41 is moved, not removed, and its run-approval rule must be kept.

**Questions to the owner**

1. 1. What should count as the independent review the required check reads? Why: AGENTS.md:35 makes it part of done but nothing blocks a merge without it, and a merge publishes the plugins. Proposed default: a status posted on the head commit from the reviewer sub-agent's `review render`, made required on main beside `verify`.
2. 2. How should a paid campaign wait for you: a permission prompt (`permissions.ask` on `claude -p` and `harness bench play\|init\|step\|audit\|review` in .claude/settings.json), a `--budget` the bench refuses to exceed, or both? Why: AGENTS.md:28 and harness-stress:28 are text only. Proposed default: both.
3. 3. What should mark your agreement to an answer key changing with a skill, now that the agent writes the `owner-agreed: answer key` marker itself? Why: in delegation the agent merges its own pull requests. Proposed default: a label only you can apply, read by `keys check` through the REST API.
4. 4. Should `progress check` in verify.sh run from the target branch's copy (GATES_FROM), like `keys check` and the gates? Why: today a pull request can change progress.py and be judged by its own version (scripts/ci/verify.sh:78). Proposed default: yes.
5. 5. Are the fallbacks to `verifier.sh` and `PORTES_DE` in both workflows and verify.sh still needed? Why: they only serve a pull request aimed at a branch older than the English rename. Proposed default: keep them until no open branch predates 2026-11-17, then remove them in one change.
6. 6. Which commit form does a stress lesson take: `stress:` (AGENTS.md:24) or `stress(<skill>):` (harness-stress SKILL.md:76)? Both appear in the history, as does `refactor:`. Proposed default: allow `stress(<skill>):` in AGENTS.md:24 and leave the skill as it is.
7. 7. Taken as default without asking, as instructed: the target level is 3 (already chosen by you); the audit scope is the one given; the plugins' publication on every merge (row N36) is treated as a decision made, not reopened.

## 4. Findings by item

### [PUSH_DOWN] [P2] agents-md — AGENTS.md
- **Verdict in plain words**: move it from written text into code that enforces it
- **Does today**: The single instruction file (50 lines, loaded every session through CLAUDE.md): mode, what to run per change, 4 rules, 4 forbidden items, working process, CI description, delegated task, maintenance clause.
- **Problem**: Most rules name a guardrail that really blocks, but the delegation contract rests on an independent review of every change that nothing enforces (marked unverified, and branch protection of main requires only the `verify` check, no review), while every merge into main is the publication of the plugins; a security rule (never approve a run of an outside pull request touching .github/) is buried in the reference paragraph on CI. (proof: AGENTS.md:3, AGENTS.md:35, AGENTS.md:40, docs/capabilities.md:187)
- **Must become**: A required check on main that a review by a non-author agent exists for the head commit (L3 + L4), an agent permission that refuses approving workflow runs, and the CI narrative moved to a document read on demand.
- **Check criterion**: A pull request with no review artifact on its head commit cannot be merged into main, and AGENTS.md:35 drops its (unverified) marker for an Enforced by line.

### [PUSH_DOWN] [P2] harness-stress — .claude/skills/harness-stress/SKILL.md
- **Verdict in plain words**: move it from written text into code that enforces it
- **Does today**: Procedure of a blind evaluation campaign: price it with `bench plan`, play runs through `bench`, grade with `fixture check`, file gaps by cause, fix skill text in a dedicated PR.
- **Problem**: The two limits that protect the owner's money live only in text: no campaign without the owner's request and never past the announced budget (no permission, hook or bench option refuses a launch or a run past a budget); its commit format `stress(<skill>):` also contradicts AGENTS.md:24, which lists `stress:`. (proof: .claude/skills/harness-stress/SKILL.md:28, .claude/skills/harness-stress/SKILL.md:76, AGENTS.md:28, AGENTS.md:24)
- **Must become**: A `permissions.ask` rule in .claude/settings.json on the commands that start an agent run (`claude -p`, `harness bench play\|init\|step\|audit\|review`), with writes to .claude/settings*.json denied, and optionally a `--budget` the bench refuses to exceed.
- **Check criterion**: Starting `python3 cli/harness.py bench play …` from a session prompts the owner, and the skill's commit format matches AGENTS.md.

### [PUSH_DOWN] [P2] keys-check — cli/harnesslib/keys.py
- **Verdict in plain words**: move it from written text into code that enforces it
- **Does today**: Run by verify.sh with the target branch's code, refuses a pull request that changes an answer key or a grader together with a skill, a run or the results file.
- **Problem**: The guard is narrower than the rule it carries: it counts as grader only `cli/harnesslib/fixtures.py` and `*grade.py`, not the task grader (`bench check` in bench.py), the design grader (`place check` in place.py) nor the modules fixtures.py imports (facts, maturity, github); and the escape marker `owner-agreed: answer key` is a plan row the agent writes itself in a repository where it merges its own pull requests. (proof: cli/harnesslib/keys.py:21, cli/harnesslib/keys.py:32-43, cli/harnesslib/keys.py:10-12, cli/harnesslib/fixtures.py:20, cli/harnesslib/bench.py:758, cli/harnesslib/place.py:19)
- **Must become**: is_key covers every module that computes a grade (bench check, place check and what the fixture grader imports), and the agreement is read from something only the owner can set on the forge (a label or an approving review by the owner, read through the REST API) instead of a self-written marker.
- **Check criterion**: A test branch that changes cli/harnesslib/bench.py together with skills/ fails `harness keys check`, and a plan-row marker alone no longer lets it pass.

### [PUSH_DOWN] [P2] ai-sdlc-reviewer — plugins/ai-sdlc/agents/reviewer.md
- **Verdict in plain words**: move it from written text into code that enforces it
- **Does today**: Read-only sub-agent started by the review skill when the session wrote the code: reviews from a blank context and returns findings as JSON.
- **Problem**: Its description promises read-only, but its tools include Bash and the bounds (no file written, no git commit, git push, gh pr review or gh pr merge) are sentences; the plugin's guard hook refuses delivery commands, not a merge, an approval or a commit. (proof: plugins/ai-sdlc/agents/reviewer.md:3, plugins/ai-sdlc/agents/reviewer.md:4, plugins/ai-sdlc/agents/reviewer.md:11)
- **Must become**: A PreToolUse hook scoped to this agent (or a guard rule active while it runs) that refuses writes, git commit/push and gh pr merge/review, keeping Bash for git diff, git log, git show, gh pr view and the CLI.
- **Check criterion**: A test of the guard shows `gh pr merge 1` and `git commit` refused for the reviewer, and `git diff` allowed.

### [PUSH_DOWN] [P3] harness-hud — plugins/harness-hud/hooks/register.tsx
- **Verdict in plain words**: move it from written text into code that enforces it
- **Does today**: Claude Code mod that draws .harness/state.json as a row and a pane; reads only.
- **Problem**: Its keys and the absence of calls are held in CI by test_hud_contract.py, but its 22 behaviour tests (hud.test.tsx) run only by hand under `claude plugin test`, while every merge ships it to users. (proof: AGENTS.md:16, plugins/harness-hud/hooks/hud.test.tsx:1, docs/capabilities.md:31)
- **Must become**: A CI step that runs the mod's tests (Claude Code installed in the job, or the tests made runnable without it).
- **Check criterion**: A pull request that breaks hud.test.tsx turns `verify` red.

### [KEEP] claude-md — CLAUDE.md
- A single source, as level 1 wants; nothing to add.

### [KEEP] claude-settings — .claude/settings.json
- Right layer for agent-loop checks; it holds no permissions block yet, which is where the campaign and run-approval limits of the remediation go.

### [KEEP] progress-check — cli/harnesslib/progress.py
- Rule held at the two right places (hook before the agent stops, required CI check before merge); verify.sh runs it with the pull request's own code, unlike keys and gates, which is asked to the owner rather than reported.

### [KEEP] bench — cli/harnesslib/bench.py
- The blind-run isolation is code, as AGENTS.md:27 says (for the evaluated agent only, which the line states); the missing launch limit is reported on harness-stress.

### [KEEP] harness-cli — cli/harness.py
- Everything the harness skills must guarantee is a subcommand with exit codes and JSON; test_own_rules holds that each skill calls it through the plugin root, to subcommands that exist.

### [KEEP] harness-skills — skills/
- Procedure at its place: each mandatory figure (level, plan, placement, review evidence, flow refusal) comes from the CLI and the text says so; read in full for audit, review, init, step, harvest, coach, guide, skimmed for rules and calls for the six others.

### [KEEP] ai-sdlc-skills — plugins/ai-sdlc/skills/
- The model layering: preconditions are exit codes, feedback is structured, ship and run only propose commands quoted from the team procedure and leave every irreversible action to a human.

### [KEEP] ai-sdlc-guard — plugins/ai-sdlc/hooks/hooks.json
- "An agent does not deliver" is held by code, and the module says plainly it is a barrier against accidents, not a sandbox; off by default, on as soon as an ai-sdlc skill runs.

### [KEEP] ai-sdlc-cli — plugins/ai-sdlc/cli/ai_sdlc.py
- Tested preconditions and renderings with exit codes; `ci pr` reads docs/agents/gates.json on the base branch so a pull request cannot loosen its own gates.

### [KEEP] ai-sdlc-points — plugins/ai-sdlc/points/
- Short reference read on demand through the CLI, with the team's additions on the base branch.

### [KEEP] ai-sdlc-ci-template — plugins/ai-sdlc/ci/gates.yml
- Delivers nothing, states what stays unmeasured and how to make it blocking (--strict).

### [KEEP] plugin-manifests — .claude-plugin/marketplace.json
- No version is an owner decision (plan row N36); it makes the merge the publication, which is why the review leak on AGENTS.md matters.

### [KEEP] verify-sh — scripts/ci/verify.sh
- Single entry point for both forges, honest about what it skips (`selftest skipped:`), and the gates and keys are run from the target branch so a pull request cannot weaken them.

### [KEEP] coverage-scripts — scripts/ci/coverage.py
- Isolated helpers of the CI script, tested (test_coverage_script.py, test_verify_script.py).

### [KEEP] gates-config — docs/agents/gates.json
- Read on the base branch, bounded to 20 named patterns; the exclusions are the fixtures and the guard's own pattern files.

### [KEEP] github-ci — .github/workflows/ci.yml
- Required on main with administrators included and no force push (read through the REST API), never skipped, never on the owner's server (test_ci.py holds it); the fallbacks to the French script names are asked to the owner.

### [KEEP] forgejo-ci — .forgejo/workflows/ci.yml
- Dormant and says so; its fork guard rests on an assumption it writes down itself, which test_ci.py keeps visible.

### [KEEP] pointed-docs — docs/capabilities.md
- Reference kept out of the loaded file; the progress plan is held by `progress check`.

## 5. Remediation plan

| Order | Priority | Verdict | Item | Action | Depends on | Check | Human approval required |
|---|---|---|---|---|---|---|---|
| 1 | P2 | PUSH_DOWN | keys-check | Extend keys.is_key to the task grader (bench check in cli/harnesslib/bench.py), the design grader (cli/harnesslib/place.py) and the modules fixtures.py imports, with a test written first that a branch changing bench.py and skills/ together is refused. | — | `python3 cli/harness.py keys check . --base origin/main` refuses that test branch and cli/tests/test_keys.py covers it. | yes |
| 2 | P2 | PUSH_DOWN | keys-check | Replace the self-written `owner-agreed: answer key` plan marker by an agreement only the owner can give on the forge (label or approving review), read through the REST API in CI. | 1 | A pull request with the plan marker but without the owner's label fails `keys check`. | yes |
| 3 | P2 | PUSH_DOWN | ai-sdlc-reviewer | Give the reviewer sub-agent a PreToolUse guard (frontmatter hook or a guard.py rule while it runs) that refuses Write/Edit, git commit, git push, gh pr review and gh pr merge, keeping read commands and the CLI. | — | plugins/ai-sdlc/cli/tests/test_guard.py shows merge, approve and commit refused for the reviewer and git diff allowed. | no |
| 4 | P2 | PUSH_DOWN | agents-md | Add a required check on main that the head commit carries a review by a non-author agent (status from `review render` of the reviewer sub-agent), then turn AGENTS.md:35's (unverified) into an Enforced by line. | 3 | The branch protection of main lists the review check beside `verify`, and a pull request without it cannot merge. | yes |
| 5 | P2 | PUSH_DOWN | harness-stress | Add a permissions block to .claude/settings.json: `ask` on `claude -p` and `python3 cli/harness.py bench play\|init\|step\|audit\|review`, `deny` on edits of .claude/settings*.json; optionally a `--budget` in bench that stops past the announced tokens. | — | Starting a bench run from a session prompts the owner, and AGENTS.md:28 gains its Enforced by line. | yes |
| 6 | P3 | PUSH_DOWN | agents-md | Deny the run-approval REST call (`gh api` on actions/runs/*/approve) in .claude/settings.json and state the rule in Forbidden with its why. | 5 | The rule appears under Forbidden with an Enforced by line pointing at the settings. | yes |
| 7 | P3 | MOVE | agents-md | Move the CI narrative of AGENTS.md:40-41 to docs/agents/ci.md, leaving one pointer line under Available CI/CD. | 6 | AGENTS.md is under 45 lines and `harness status` still reports level 1 at 5/5. | no |
| 8 | P3 | REMOVE | harness-stress | Remove the contradiction between harness-stress SKILL.md:76 and AGENTS.md:24 by keeping one commit form for a lesson, after the owner's answer to question 6. | — | Both files name the same form. | yes |
| 9 | P3 | PUSH_DOWN | harness-hud | Run the mod's tests in CI (a job with Claude Code, or tests runnable without it), weighing the outside dependency this adds to the CI. | — | A pull request that breaks hud.test.tsx turns `verify` red. | yes |

## 6. What the audit could not check

- fixtures/ was not opened (out of scope): its answer keys, traps, tasks and runs are known only through what AGENTS.md says and through cli/tests/test_fixtures.py, which passed.
- app/ was not opened (out of scope), and .harness/harvest.json was read only through `harness status`.
- The repository setting that makes outside contributors' runs wait for the owner, and the list of self-hosted runners, could not be read: the proxy refuses the GitHub Actions REST paths (HTTP 403).
- The Forgejo workflow has never run (no mirror); its fork guard rests on its own written assumption.
- The harness-hud tests (`claude plugin test`) were not run: that would start Claude Code, and the CI does not run them either.
- Both suites were run without writing bytecode: the harness CLI suite passed (1641 tests, 1 skipped, fixture selftests off) and the ai-sdlc suite passed (517 tests).
- flow-why, flow-map, flow-place, harness-design, harness-game and harness-medals were read for their rules and CLI calls, not line by line; the docs pages AGENTS.md points to were read only where a skill or rule depended on them.
- What the skills' text makes an agent do is not measured here: that takes a blind run, which only the owner starts.
