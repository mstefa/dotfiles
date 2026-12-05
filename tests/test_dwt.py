"""Worktree deletion checks run only against disposable temporary repositories."""

import contextlib
import importlib.util
import io
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("dwt", ROOT / "scripts/git/dwt.py")
DWT = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(DWT)


class WorktreeTest(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory(prefix="dotfiles-dwt-test-")
        self.addCleanup(self.temporary.cleanup)
        self.base = Path(self.temporary.name).resolve()
        self.repo = self.base / "main repo"
        self.repo.mkdir()
        self.git(self.repo, "init", "-b", "main")
        self.git(self.repo, "config", "user.name", "Dwt Test")
        self.git(self.repo, "config", "user.email", "dwt@example.invalid")
        (self.repo / "tracked").write_text("original\n")
        (self.repo / ".gitignore").write_text("ignored/\n")
        self.git(self.repo, "add", ".")
        self.git(self.repo, "commit", "-m", "initial")
        self.tree = self.base / "work tree ; $(no execution)"
        self.git(self.repo, "worktree", "add", "-b", "feature/test", str(self.tree))
        self.active = patch.object(DWT, "open_paths", return_value=[])
        self.active.start()
        self.addCleanup(self.active.stop)

    def git(self, directory, *args):
        result = subprocess.run(["git", "-C", str(directory), *args], capture_output=True, env={**os.environ, "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": os.devnull})
        self.assertEqual(result.returncode, 0, result.stderr.decode())
        return result.stdout.decode().strip()

    def row(self, path=None, cwd=None):
        return next(row for row in DWT.scan(self.repo, cwd or self.repo) if row["entry"]["path"] == (path or self.tree))

    def block(self, expected, path=None, cwd=None):
        row = self.row(path, cwd)
        self.assertIsNone(row["identity"])
        self.assertIn(expected, row["reason"])

    def unique_commit(self):
        (self.tree / "tracked").write_text("unique\n")
        self.git(self.tree, "commit", "-am", "unique")

    def test_clean_merged_and_detached_are_eligible(self):
        self.assertIsNotNone(self.row()["identity"])
        self.git(self.tree, "checkout", "--detach")
        self.assertIsNotNone(self.row()["identity"])

    def test_main_and_current_are_protected(self):
        self.block("main worktree", path=self.repo)
        self.block("current directory", cwd=self.tree)
        child = self.tree / "subdirectory"
        child.mkdir()
        self.block("current directory", cwd=child)

    def test_tracked_untracked_and_ignored_are_protected(self):
        tracked = self.tree / "tracked"
        tracked.write_text("changed\n")
        self.block("tracked changes")
        self.git(self.tree, "checkout", "--", "tracked")
        untracked = self.tree / "untracked"
        untracked.write_text("preserve\n")
        self.block("untracked")
        untracked.unlink()
        ignored = self.tree / "ignored"
        ignored.mkdir()
        (ignored / "local-data").write_text("preserve\n")
        self.block("ignored")

    def test_unique_commits_remain_protected_even_with_their_own_refs(self):
        self.unique_commit()
        self.block("not integrated")
        self.git(self.tree, "checkout", "--detach")
        self.block("not integrated")

    def test_own_integration_named_branch_is_excluded(self):
        self.git(self.tree, "branch", "-m", "develop")
        self.unique_commit()
        self.git(self.repo, "update-ref", "refs/remotes/origin/develop", self.git(self.tree, "rev-parse", "HEAD"))
        self.block("not integrated")

    def test_unknown_integration_base_is_protected(self):
        self.git(self.repo, "branch", "-m", "trunk")
        self.block("no established integration")

    def test_feature_branch_basename_is_not_an_integration_branch(self):
        self.unique_commit()
        self.git(self.repo, "branch", "feature/main", "feature/test")
        self.git(self.repo, "update-ref", "refs/remotes/origin/feature/develop", "feature/test")
        self.block("not integrated")

    def test_remote_default_branch_is_supported(self):
        self.git(self.repo, "branch", "-m", "trunk")
        self.git(self.repo, "update-ref", "refs/remotes/origin/trunk", "HEAD")
        self.git(self.repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/trunk")
        self.assertIsNotNone(self.row()["identity"])

    def test_locked_and_in_progress_operations_are_protected(self):
        self.git(self.repo, "worktree", "lock", "--reason", "in use", str(self.tree))
        self.block("locked")
        self.git(self.repo, "worktree", "unlock", str(self.tree))
        admin = Path(self.git(self.tree, "rev-parse", "--absolute-git-dir"))
        (admin / "rebase-merge").mkdir()
        self.block("operation in progress")

    def test_index_flags_are_protected(self):
        self.git(self.tree, "update-index", "--assume-unchanged", "tracked")
        (self.tree / "tracked").write_text("hidden change\n")
        self.block("index flags")
        self.git(self.tree, "update-index", "--no-assume-unchanged", "tracked")
        self.git(self.tree, "checkout", "--", "tracked")
        self.git(self.tree, "update-index", "--skip-worktree", "tracked")
        self.block("index flags")

    def test_nested_worktree_is_protected(self):
        nested = self.tree / "nested"
        self.git(self.repo, "worktree", "add", "--detach", str(nested))
        self.block("registered worktree")

    def test_nested_repository_is_protected(self):
        nested = self.tree / "nested"
        nested.mkdir()
        self.git(nested, "init")
        self.block("untracked")

    def test_activity_and_failed_activity_check_are_protected(self):
        with patch.object(DWT, "open_paths", return_value=[(self.tree / "tracked", "123")]):
            self.block("active process 123")
        with patch.object(DWT, "open_paths", side_effect=DWT.CheckError("cannot inspect processes")):
            self.block("cannot inspect processes")

    def test_git_check_failures_are_protected(self):
        original = DWT.git
        def failed(repo, *args):
            if args[0] == "status":
                raise DWT.CheckError("permission denied")
            return original(repo, *args)
        with patch.object(DWT, "git", side_effect=failed):
            self.block("permission denied")

    def test_actual_removal_preserves_branch(self):
        selected = self.row()
        self.assertEqual(DWT.remove_selected(self.repo, self.repo, [selected]), 0)
        self.assertFalse(self.tree.exists())
        self.git(self.repo, "show-ref", "--verify", "refs/heads/feature/test")

    def test_dirty_after_preview_is_skipped(self):
        selected = self.row()
        (self.tree / "untracked").write_text("new data")
        self.assertEqual(DWT.remove_selected(self.repo, self.repo, [selected]), 1)
        self.assertTrue(self.tree.exists())

    def test_changed_head_even_if_integrated_is_skipped(self):
        selected = self.row()
        self.unique_commit()
        self.git(self.repo, "merge", "--ff-only", "feature/test")
        self.assertEqual(DWT.remove_selected(self.repo, self.repo, [selected]), 1)
        self.assertTrue(self.tree.exists())

    def test_replaced_directory_is_skipped(self):
        selected = self.row()
        moved = self.tree.with_name("moved")
        self.tree.rename(moved)
        self.tree.mkdir()
        for child in moved.iterdir():
            child.rename(self.tree / child.name)
        self.assertEqual(DWT.remove_selected(self.repo, self.repo, [selected]), 1)
        self.assertTrue(self.tree.exists())

    def test_selector_rejects_blocked_and_forged_rows(self):
        rows = DWT.scan(self.repo, self.repo)
        for output in [b"99\tforged\n", (DWT.line(0, rows[0]) + "\n").encode()]:
            with patch.object(DWT.shutil, "which", return_value="fzf"), patch.object(DWT.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, output)):
                with self.assertRaises(DWT.CheckError):
                    DWT.select(rows, "")

    def test_list_and_confirmation_cancellation_do_not_remove(self):
        with patch.object(DWT.Path, "cwd", return_value=self.repo), contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(DWT.main(["--list"]), 0)
            self.assertIn("READY", output.getvalue())
            with patch.object(DWT.sys.stdin, "isatty", return_value=True), patch.object(DWT.sys.stdout, "isatty", return_value=True), patch.object(DWT, "select", return_value=[self.row()]), patch("builtins.input", return_value="no"):
                self.assertEqual(DWT.main([]), 0)
        self.assertTrue(self.tree.exists())

    def test_lsof_parser_checks_process_cwd(self):
        result = subprocess.CompletedProcess([], 0, b"p123\0\nfcwd\0n" + os.fsencode(self.tree) + b"\0\n", b"")
        self.active.stop()
        with patch.object(DWT.shutil, "which", return_value="lsof"), patch.object(DWT.subprocess, "run", return_value=result):
            self.assertIn((self.tree, "123"), DWT.open_paths())

    @unittest.skipUnless(DWT.shutil.which("lsof"), "lsof is not installed")
    def test_real_process_cwd_is_protected(self):
        self.active.stop()
        process = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(30)"], cwd=self.tree)
        try:
            self.block("active process " + str(process.pid))
        finally:
            process.terminate()
            process.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()
