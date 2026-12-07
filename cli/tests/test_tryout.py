"""`harness try`: how to try a change to a plugin this machine has installed. It reads, it runs nothing."""
from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))

from harness import main as harness_main  # noqa: E402
from harnesslib import tryout  # noqa: E402

GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@example.com", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@example.com", "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_SYSTEM": os.devnull}


class TryCase(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        base = os.path.realpath(self.tmp.name)
        self.repo, self.home = os.path.join(base, "repo"), os.path.join(base, "claude")
        os.makedirs(self.repo)
        self.write(".claude-plugin/marketplace.json", json.dumps(
            {"name": "shop", "plugins": [{"name": "root", "source": "./"}, {"name": "side", "source": "./plugins/side"}]}))
        self.write(".claude-plugin/plugin.json", json.dumps({"name": "root"}))
        self.write("skills/talk/SKILL.md", "---\nname: talk\ndescription: Talks.\n---\nTalk.\n")
        self.write("plugins/side/.claude-plugin/plugin.json", json.dumps({"name": "side"}))
        self.write("plugins/side/skills/walk/SKILL.md", "---\nname: walk\ndescription: Walks.\n---\nWalk.\n")
        self.git("init", "-q", "-b", "main")
        self.first = self.commit("first")

    def write(self, rel: str, content: str, root: str | None = None) -> str:
        path = os.path.join(root or self.repo, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(content)
        return path

    def git(self, *args: str) -> str:
        done = subprocess.run(["git", "-C", self.repo, *args], capture_output=True, text=True, check=True,
                              env={**os.environ, **GIT_ENV})
        return done.stdout.strip()

    def commit(self, message: str) -> str:
        self.git("add", "-A")
        self.git("commit", "-q", "-m", message)
        return self.git("rev-parse", "HEAD")

    def install(self, key: str = "root@shop", **entry: str) -> None:
        self.write("plugins/installed_plugins.json", json.dumps({"version": 2, "plugins": {key: [
            {"scope": "user", "installPath": "/x", "version": "1.0.0", "lastUpdated": "2026-11-16T14:52:58.047Z", **entry}]}}),
            root=self.home)

    def run_try(self, rel: str, *more: str) -> tuple[int, str, str]:
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = harness_main(["try", os.path.join(self.repo, rel), "--claude-home", self.home, "--base", "main", *more])
        return code, out.getvalue(), err.getvalue()

    def result(self, rel: str) -> dict:
        code, out, _ = self.run_try(rel, "--format", "json")
        self.assertEqual(code, 0)
        return json.loads(out)


class WhichPluginTests(TryCase):
    def test_a_file_names_the_nearest_plugin_above_it_and_the_marketplace_that_lists_it(self):
        self.assertEqual((self.result("skills/talk/SKILL.md")["plugin"], self.result("skills/talk/SKILL.md")["marketplace"]),
                         ("root", "shop"))
        side = self.result("plugins/side/skills/walk/SKILL.md")
        self.assertEqual((side["plugin"], side["marketplace"], side["root"]),
                         ("side", "shop", os.path.join(self.repo, "plugins", "side")))

    def test_a_file_outside_any_plugin_is_said_to_need_no_install(self):
        outside = os.path.join(os.path.dirname(self.repo), "alone")
        self.write("AGENTS.md", "# rules\n", root=outside)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = harness_main(["try", os.path.join(outside, "AGENTS.md"), "--claude-home", self.home])
        self.assertEqual(code, 0)
        self.assertIn("is not inside a plugin", out.getvalue())
        self.assertNotIn("claude plugin", out.getvalue())

    def test_a_plugin_no_marketplace_lists_is_said_so(self):
        self.write("loose/.claude-plugin/plugin.json", json.dumps({"name": "loose"}))
        self.assertIsNone(self.result("loose")["marketplace"])
        self.assertIn("no marketplace lists it", self.run_try("loose")[1])

    def test_a_path_that_does_not_exist_is_refused(self):
        code, out, err = self.run_try("skills/none/SKILL.md")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("does not exist", err)


class InstalledTests(TryCase):
    def test_no_record_or_a_record_in_another_shape_is_not_known_never_a_guess(self):
        self.assertIn("Installed on this machine: not known", self.run_try("skills/talk/SKILL.md")[1])
        for content in ("{not json", "[]", json.dumps({"plugins": []}), json.dumps({"plugins": {"root@shop": "x"}})):
            with self.subTest(content=content):
                self.write("plugins/installed_plugins.json", content, root=self.home)
                code, out, _ = self.run_try("skills/talk/SKILL.md")
                self.assertEqual(code, 0)
                self.assertNotIn("Installed on this machine: yes", out)

    def test_a_plugin_that_is_not_in_the_record_is_not_installed_and_gets_no_update_command(self):
        self.install("side@shop")
        out = self.run_try("skills/talk/SKILL.md")[1]
        self.assertIn("Installed on this machine: no.", out)
        self.assertIn(f"claude --plugin-dir {self.repo}", out)
        self.assertNotIn("claude plugin update", out)

    def test_the_same_name_from_another_marketplace_is_not_this_plugin(self):
        self.install("root@elsewhere")
        self.assertEqual(self.result("skills/talk/SKILL.md")["installed"], [])

    def test_the_installed_copy_is_shown_with_its_version_commit_and_day(self):
        self.install(gitCommitSha=self.first)
        out = self.run_try("skills/talk/SKILL.md")[1]
        self.assertIn(f"- root@shop: user scope, version 1.0.0, commit {self.first[:12]}, last updated 2026-11-16", out)
        self.assertIn("the same as the base branch", out)


class StrangeInputTests(TryCase):
    def test_a_record_too_deep_or_too_large_to_read_is_not_known(self):
        for content in ("[" * 100_000, " " * (tryout.MAX_RECORD_BYTES + 1) + "{}"):
            with self.subTest(size=len(content)):
                self.write("plugins/installed_plugins.json", content, root=self.home)
                code, out, _ = self.run_try("skills/talk/SKILL.md")
                self.assertEqual(code, 0)
                self.assertIn("Installed on this machine: not known", out)

    def test_a_marketplace_entry_that_is_not_a_path_is_passed_over(self):
        self.write(".claude-plugin/marketplace.json", json.dumps(
            {"name": "shop", "plugins": [{"name": "odd", "source": "a\x00b"}, {"name": "root", "source": "./"}]}))
        self.assertEqual(self.result("skills/talk/SKILL.md")["marketplace"], "shop")

    def test_a_plugin_no_marketplace_lists_is_not_matched_to_a_namesake_installed_from_elsewhere(self):
        self.write("loose/.claude-plugin/plugin.json", json.dumps({"name": "root"}))
        self.install("root@elsewhere")
        out = self.run_try("loose")[1]
        self.assertIn("Installed on this machine: not known", out)
        self.assertNotIn("claude plugin update", out)

    def test_a_folder_with_a_space_gives_a_command_that_can_be_pasted(self):
        self.write("my plugins/p/.claude-plugin/plugin.json", json.dumps({"name": "p"}))
        root = os.path.join(self.repo, "my plugins", "p")
        self.assertIn(f"    claude --plugin-dir '{root}'\n", self.run_try("my plugins/p")[1])

    def test_a_git_folder_named_by_the_environment_does_not_mislead_the_reading(self):
        self.install(gitCommitSha=self.first)
        with mock.patch.dict(os.environ, {"GIT_DIR": os.path.join(self.tmp.name, "nowhere"), "GIT_WORK_TREE": self.tmp.name}):
            self.assertIs(self.result("skills/talk/SKILL.md")["change"]["merged"], True)


class ChangeTests(TryCase):
    def test_a_change_not_committed_is_not_merged_and_an_update_would_not_bring_it(self):
        self.install(gitCommitSha=self.first)
        self.write("skills/talk/SKILL.md", "---\nname: talk\ndescription: Talks more.\n---\nTalk.\n")
        out = self.run_try("skills/talk/SKILL.md")[1]
        self.assertIn("changes that are not committed", out)
        self.assertIn("Not yet", out)
        self.assertNotIn("claude plugin update", out)
        self.assertIn(f"claude --plugin-dir {self.repo}", out)

    def test_a_change_committed_on_a_branch_is_not_merged_either(self):
        self.install(gitCommitSha=self.first)
        self.git("checkout", "-q", "-b", "work")
        self.write("skills/talk/SKILL.md", "changed\n")
        self.commit("work")
        result = self.result("skills/talk/SKILL.md")
        self.assertEqual((result["change"]["merged"], result["change"]["why"]), (False, "it holds commits that are not in main"))

    def test_once_merged_the_update_commands_are_given_and_an_older_installed_copy_is_said_older(self):
        self.install(gitCommitSha=self.first)
        self.write("skills/talk/SKILL.md", "changed\n")
        self.commit("merged")
        out = self.run_try("skills/talk/SKILL.md")[1]
        self.assertIn("older than the base branch", out)
        self.assertIn("    claude plugin marketplace update shop\n    claude plugin update root@shop", out)
        self.assertIn("Ask the user before running them", out)

    def test_a_change_to_another_plugin_of_the_repository_does_not_make_this_one_older(self):
        self.install("side@shop", gitCommitSha=self.first)
        self.write("skills/talk/SKILL.md", "changed\n")
        self.commit("root only")
        self.assertIs(self.result("plugins/side/skills/walk/SKILL.md")["installed"][0]["behind"], False)

    def test_without_git_or_without_the_base_nothing_is_claimed(self):
        self.install(gitCommitSha="0" * 40)
        result = self.result("skills/talk/SKILL.md")
        self.assertIsNone(result["installed"][0]["behind"])
        code, out, _ = self.run_try("skills/talk/SKILL.md", "--base", "origin/none")
        self.assertIn("Not known whether an update would bring the change", out)
        self.assertIn("claude plugin update root@shop", out)

    def test_a_plugin_outside_git_gets_the_command_to_try_it_and_no_claim_about_merging(self):
        loose = os.path.join(os.path.dirname(self.repo), "loose")
        self.write(".claude-plugin/plugin.json", json.dumps({"name": "loose"}), root=loose)
        with mock.patch.dict(os.environ, {"GIT_CEILING_DIRECTORIES": os.path.dirname(loose)}):
            result = tryout.build(loose, self.home, "main")
        self.assertEqual((result["change"]["merged"], result["change"]["why"]), (None, "this folder is not in a git repository"))
        self.assertIn(f"claude --plugin-dir {loose}", tryout.render(result))

    def test_a_working_copy_older_than_the_base_is_not_called_a_change_to_merge(self):
        self.install(gitCommitSha=self.first)
        self.git("checkout", "-q", "-b", "stale")
        self.git("checkout", "-q", "main")
        self.write("skills/talk/SKILL.md", "newer on main\n")
        self.commit("main moves")
        self.git("checkout", "-q", "stale")
        result = self.result("skills/talk/SKILL.md")
        self.assertEqual((result["change"]["merged"], result["change"]["why"]),
                         (True, "it is older than main and holds nothing main lacks"))
        out = self.run_try("skills/talk/SKILL.md")[1]
        self.assertNotIn("Not yet", out)
        self.assertIn("claude plugin update root@shop", out)

    def test_a_change_to_a_plugin_kept_inside_another_is_not_a_change_to_the_outer_one(self):
        self.install(gitCommitSha=self.first)
        self.write("plugins/side/skills/walk/SKILL.md", "changed, not committed\n")
        outer = self.result("skills/talk/SKILL.md")
        self.assertEqual((outer["change"]["merged"], outer["installed"][0]["behind"]), (True, False))
        self.assertIs(self.result("plugins/side/skills/walk/SKILL.md")["change"]["merged"], False)
        self.commit("side only")
        self.assertIs(self.result("skills/talk/SKILL.md")["installed"][0]["behind"], False)

    def test_where_an_update_reads_from_is_said_when_the_machine_records_it(self):
        self.install(gitCommitSha=self.first)
        self.write("plugins/known_marketplaces.json", json.dumps(
            {"shop": {"source": {"source": "directory", "path": "/somewhere/shop"}}}), root=self.home)
        self.assertIn("It reads the folder /somewhere/shop, as it is checked out.", self.run_try("skills/talk/SKILL.md")[1])


class MarketplaceFolderTests(TryCase):
    """A marketplace added as a folder is copied from that folder as it stands: behind, it installs an old copy."""

    def folder(self, clone: bool = True) -> str:
        path = os.path.join(os.path.dirname(self.repo), "market folder")
        if clone:
            subprocess.run(["git", "clone", "-q", self.repo, path], check=True, capture_output=True,
                           env={**os.environ, **GIT_ENV})
        else:
            os.makedirs(path)
        self.write("plugins/known_marketplaces.json", json.dumps(
            {"shop": {"source": {"source": "directory", "path": path}}}), root=self.home)
        return path

    def test_a_folder_behind_the_base_is_said_before_the_update_commands_with_how_to_bring_it_up(self):
        self.install(gitCommitSha=self.first)
        path = self.folder()
        self.write("skills/talk/SKILL.md", "newer\n")
        self.commit("main moves")
        result = self.result("skills/talk/SKILL.md")
        self.assertEqual((result["folder"]["behind"], result["folder"]["commit"]), (True, self.first))
        out = self.run_try("skills/talk/SKILL.md")[1]
        self.assertIn(f"is at commit {self.first[:12]}, older than main for this plugin's files", out)
        self.assertIn(f"    git -C '{path}' pull --ff-only", out)
        self.assertLess(out.index("pull --ff-only"), out.index("claude plugin marketplace update shop"))

    def test_a_folder_at_the_base_or_behind_only_for_another_plugin_gets_no_warning(self):
        self.install(gitCommitSha=self.first)
        self.folder()
        self.assertIs(self.result("skills/talk/SKILL.md")["folder"]["behind"], False)
        self.write("plugins/side/skills/walk/SKILL.md", "side moves\n")
        self.commit("side only")
        self.assertIs(self.result("skills/talk/SKILL.md")["folder"]["behind"], False)
        self.assertNotIn("pull --ff-only", self.run_try("skills/talk/SKILL.md")[1])

    def test_a_folder_with_changes_not_committed_is_said(self):
        self.install(gitCommitSha=self.first)
        path = self.folder()
        self.write("skills/talk/SKILL.md", "edited in the folder\n", root=path)
        self.assertIs(self.result("skills/talk/SKILL.md")["folder"]["dirty"], True)
        self.assertIn("has changes that are not committed", self.run_try("skills/talk/SKILL.md")[1])

    def test_a_folder_git_cannot_compare_gets_no_claim(self):
        self.install(gitCommitSha=self.first)
        self.folder(clone=False)
        self.assertIsNone(self.result("skills/talk/SKILL.md")["folder"])
        self.assertNotIn("pull --ff-only", self.run_try("skills/talk/SKILL.md")[1])
        other = os.path.join(os.path.dirname(self.repo), "unrelated")
        os.makedirs(other)
        for args in (["init", "-q", "-b", "main"], ["commit", "-q", "--allow-empty", "-m", "x"]):
            subprocess.run(["git", "-C", other, *args], check=True, capture_output=True, env={**os.environ, **GIT_ENV})
        self.write("plugins/known_marketplaces.json", json.dumps(
            {"shop": {"source": {"source": "directory", "path": other}}}), root=self.home)
        self.assertIsNone(self.result("skills/talk/SKILL.md")["folder"]["behind"])
        self.assertNotIn("pull --ff-only", self.run_try("skills/talk/SKILL.md")[1])

    def test_a_command_planted_in_the_git_settings_of_either_folder_is_not_run(self):
        # `git status` runs what core.fsmonitor names: a recorded folder must not get to run anything.
        self.install(gitCommitSha=self.first)
        path = self.folder()
        sentinel = os.path.join(os.path.dirname(self.repo), "ran")
        for where in (path, self.repo):
            subprocess.run(["git", "-C", where, "config", "core.fsmonitor", f"touch '{sentinel}'; echo"], check=True)
            subprocess.run(["git", "-C", where, "config", "diff.external", f"touch '{sentinel}'; true"], check=True)
        self.assertEqual(self.run_try("skills/talk/SKILL.md")[0], 0)
        self.assertFalse(os.path.exists(sentinel))

    def test_a_folder_that_went_its_own_way_is_said_not_the_same_and_no_pull_is_printed(self):
        self.install(gitCommitSha=self.first)
        path = self.folder()
        self.write("skills/talk/SKILL.md", "the folder's own\n", root=path)
        for args in (["add", "-A"], ["commit", "-q", "-m", "own"]):
            subprocess.run(["git", "-C", path, *args], check=True, capture_output=True, env={**os.environ, **GIT_ENV})
        self.git("fetch", "-q", path, "HEAD")
        self.write("skills/talk/SKILL.md", "main moves\n")
        self.commit("main moves")
        out = self.run_try("skills/talk/SKILL.md")[1]
        self.assertIn("not the same as main for this plugin's files", out)
        self.assertIn("Check out there what you want installed.", out)
        self.assertNotIn("pull --ff-only", out)

    def test_a_folder_recorded_as_a_relative_path_gets_no_claim(self):
        self.install(gitCommitSha=self.first)
        self.write("plugins/known_marketplaces.json", json.dumps(
            {"shop": {"source": {"source": "directory", "path": "."}}}), root=self.home)
        self.assertIsNone(self.result("skills/talk/SKILL.md")["folder"])

    def test_the_folder_is_only_read(self):
        self.install(gitCommitSha=self.first)
        path = self.folder()
        self.write("skills/talk/SKILL.md", "newer\n")
        self.commit("main moves")
        before = subprocess.run(["git", "-C", path, "rev-parse", "HEAD"], capture_output=True, text=True).stdout
        self.run_try("skills/talk/SKILL.md")
        after = subprocess.run(["git", "-C", path, "rev-parse", "HEAD"], capture_output=True, text=True).stdout
        self.assertEqual(before, after)


class RunsNothingTests(TryCase):
    def test_only_git_is_called_and_the_claude_folder_is_left_as_it_was(self):
        self.install(gitCommitSha=self.first)
        record = os.path.join(self.home, "plugins", "installed_plugins.json")
        with open(record, "rb") as fh:
            before = fh.read()
        real, called = subprocess.run, []

        def spy(cmd, *args, **kwargs):
            called.append(cmd[0])
            return real(cmd, *args, **kwargs)

        with mock.patch.object(tryout.subprocess, "run", side_effect=spy):
            self.run_try("skills/talk/SKILL.md")
        self.assertTrue(called)
        self.assertEqual(set(called), {"git"})
        with open(record, "rb") as fh:
            self.assertEqual(fh.read(), before)
        self.assertEqual(sorted(os.listdir(os.path.join(self.home, "plugins"))), ["installed_plugins.json"])
        self.assertEqual(self.git("status", "--porcelain"), "")


if __name__ == "__main__":
    unittest.main()
