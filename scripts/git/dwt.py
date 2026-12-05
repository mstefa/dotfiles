#!/usr/bin/env python3
"""Interactively remove only clean, integrated worktrees in the current repository."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


class CheckError(Exception):
    pass


def git(repo, *args):
    result = subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True,
        env={**os.environ, "GIT_OPTIONAL_LOCKS": "0"},
    )
    if result.returncode or result.stderr:
        detail = os.fsdecode(result.stderr).strip() or f"exit {result.returncode}"
        raise CheckError(f"git {' '.join(args[:2])}: {detail}")
    return result.stdout


def inside(path, directory):
    return path == directory or directory in path.parents


def display(value):
    """Keep paths and Git output on a single terminal-safe line."""
    return json.dumps(str(value), ensure_ascii=True)[1:-1]


def registry(repo):
    entries = []
    for record in git(repo, "worktree", "list", "--porcelain", "-z").split(b"\0\0"):
        if not record:
            continue
        entry = {}
        for field in record.split(b"\0"):
            key, _, value = field.partition(b" ")
            entry[os.fsdecode(key)] = os.fsdecode(value)
        if "worktree" not in entry:
            raise CheckError("unrecognized worktree registry")
        entry["path"] = Path(entry["worktree"]).resolve()
        entries.append(entry)
    return entries


def open_paths():
    """Best effort: only observable open files/cwds for the current user."""
    command = shutil.which("lsof")
    if not command:
        raise CheckError("lsof is required to check active use")
    result = subprocess.run(
        [command, "-nP", "-u", str(os.getuid()), "-F0pn"], capture_output=True,
    )
    if result.returncode or result.stderr:
        raise CheckError("active-use check failed: " + display(os.fsdecode(result.stderr).strip()))
    paths = []
    pid = None
    for field in result.stdout.split(b"\0"):
        field = field.removeprefix(b"\n")  # lsof's record separator
        if field.startswith(b"p"):
            pid = os.fsdecode(field[1:])
        elif field.startswith(b"n/") and pid != str(os.getpid()):
            paths.append((Path(os.fsdecode(field[1:])).resolve(), pid))
    if not paths:
        raise CheckError("active-use check returned no observable paths")
    return paths


def integration_refs(repo, entry):
    refs = os.fsdecode(git(repo, "for-each-ref", "--format=%(refname)", "refs/heads", "refs/remotes")).splitlines()
    defaults = set()
    for ref in refs:
        if ref.startswith("refs/remotes/") and ref.endswith("/HEAD"):
            defaults.add(os.fsdecode(git(repo, "symbolic-ref", ref)).removesuffix("\n"))
    own = entry.get("branch", "").removeprefix("refs/heads/")
    return [
        ref for ref in refs
        if ((ref.removeprefix("refs/heads/") if ref.startswith("refs/heads/") else ref.split("/", 3)[-1])
            in {"develop", "main", "master"} or ref in defaults)
        and ref != entry.get("branch")
        and not (own and ref.startswith("refs/remotes/") and ref.split("/", 3)[-1] == own)
    ]


def inspect(repo, entry, entries, cwd, active):
    """Return a reason and immutable identity; any uncertainty blocks removal."""
    path = entry["path"]
    if entry is entries[0]:
        return "main worktree", None
    if inside(cwd, path):
        return "current directory is inside this worktree", None
    if "locked" in entry:
        return "locked: " + entry["locked"], None
    if "prunable" in entry or not path.is_dir():
        return "missing/stale registration; use git worktree prune --dry-run separately", None
    if Path(entry["worktree"]).is_symlink():
        return "worktree path is a symbolic link", None
    if any(other is not entry and inside(other["path"], path) for other in entries):
        return "contains another registered worktree", None
    for opened, pid in active:
        if inside(opened, path):
            return f"active process {pid} has an open file or working directory here", None
    try:
        stat = path.stat()
        admin = Path(os.fsdecode(git(path, "rev-parse", "--absolute-git-dir").removesuffix(b"\n"))).resolve()
        actual_root = Path(os.fsdecode(git(path, "rev-parse", "--show-toplevel").removesuffix(b"\n"))).resolve()
        common = git(path, "rev-parse", "--path-format=absolute", "--git-common-dir").removesuffix(b"\n")
        if actual_root != path or common != git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir").removesuffix(b"\n"):
            return "repository identity does not match the registry", None
        head = git(path, "rev-parse", "HEAD").decode().strip()
        if head != entry.get("HEAD"):
            return "HEAD changed during inspection", None
        for name in ("MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "BISECT_LOG", "rebase-apply", "rebase-merge", "sequencer", "index.lock"):
            if os.path.lexists(admin / name):
                return "Git operation in progress: " + name, None
        if git(path, "status", "--porcelain=v1", "-z", "--untracked-files=all", "--ignored=matching"):
            return "tracked changes, untracked files, or ignored files present", None
        files = git(path, "ls-files", "--stage", "-z").split(b"\0")
        if any(field.startswith(b"160000 ") for field in files):
            return "contains submodules; preserve their local data", None
        flags = git(path, "ls-files", "-v", "-z").split(b"\0")
        if any(field and (field[:1].islower() or field[:1] == b"S") for field in flags):
            return "index flags may hide working-tree changes", None
        refs = integration_refs(repo, entry)
        if not refs:
            return "no established integration branch found", None
        for ref in refs:
            result = subprocess.run(
                ["git", "-C", str(repo), "merge-base", "--is-ancestor", head, ref], capture_output=True,
            )
            if result.returncode == 0 and not result.stderr:
                identity = (stat.st_dev, stat.st_ino, str(admin), head, entry.get("branch"))
                return "integrated into " + ref.removeprefix("refs/heads/").removeprefix("refs/remotes/"), identity
            if result.returncode != 1 or result.stderr:
                raise CheckError("could not verify commit ancestry")
        return "commits are not integrated; preserve them (squash merges need manual review)", None
    except (CheckError, OSError) as error:
        return "check failed: " + str(error), None


def scan(repo, cwd):
    entries = registry(repo)
    try:
        active = open_paths()
    except (CheckError, OSError) as error:
        active = None
        active_error = str(error)
    rows = []
    for entry in entries:
        if active is None:
            reason, identity = "check failed: " + active_error, None
        else:
            reason, identity = inspect(repo, entry, entries, cwd, active)
        rows.append({"entry": entry, "reason": reason, "identity": identity})
    return rows


def line(index, row):
    entry = row["entry"]
    branch = entry.get("branch", "detached").removeprefix("refs/heads/")
    state = "READY" if row["identity"] else "BLOCKED"
    return f"{index}\t{state}\t{display(branch)}\t{display(entry['worktree'])}\t{display(row['reason'])}"


def select(rows, query):
    if not shutil.which("fzf"):
        raise CheckError("fzf is required; use dwt --list for a read-only report")
    lines = {str(index): line(index, row) for index, row in enumerate(rows)}
    result = subprocess.run(
        ["fzf", "--multi", "--no-sort", "--no-ansi", "--delimiter=\t", "--with-nth=2..",
         "--prompt=Remove worktrees > ", "--header=Tab: select | Enter: preview | Esc: cancel | BLOCKED entries cannot be removed",
         "--bind=tab:toggle+down,shift-tab:toggle+up", "--query=" + query],
        input=("\n".join(lines.values()) + "\n").encode(), stdout=subprocess.PIPE,
    )
    if result.returncode in (1, 130):
        return []
    if result.returncode:
        raise CheckError("fzf failed")
    selected = []
    for selected_line in result.stdout.decode().splitlines():
        key = selected_line.split("\t", 1)[0]
        if key not in lines or selected_line != lines[key]:
            raise CheckError("selection does not match the scanned worktrees")
        row = rows[int(key)]
        if not row["identity"]:
            raise CheckError("selected a protected worktree: " + display(row["reason"]))
        if row not in selected:
            selected.append(row)
    return selected


def remove_selected(repo, cwd, selected):
    failed = False
    for original in selected:
        path = original["entry"]["path"]
        fresh = next((row for row in scan(repo, cwd) if row["entry"]["path"] == path), None)
        if not fresh or not fresh["identity"] or fresh["identity"] != original["identity"]:
            reason = fresh["reason"] if fresh else "registration disappeared"
            print(f"Skipped {display(path)}: changed or protected ({display(reason)})", file=sys.stderr)
            failed = True
            continue
        result = subprocess.run(["git", "-C", str(repo), "worktree", "remove", "--", str(path)], capture_output=True)
        if result.returncode:
            print(f"Skipped {display(path)}: {display(os.fsdecode(result.stderr).strip())}", file=sys.stderr)
            failed = True
        else:
            print("Removed " + display(path))
    return int(failed)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description=__doc__,
        epilog="Requires git, Python 3, fzf, and lsof. Activity detection is best effort: closed editor buffers and processes hidden by OS permissions cannot be detected. Branches are preserved; no force, fetching, or automatic pruning. Squash-merged commits remain protected."
    )
    parser.add_argument("--list", "--dry-run", dest="list_only", action="store_true", help="list eligibility without selecting or removing anything")
    parser.add_argument("query", nargs="*", help="initial fzf search")
    args = parser.parse_args(argv)
    try:
        cwd = Path.cwd().resolve()
        try:
            repo = Path(os.fsdecode(git(cwd, "rev-parse", "--show-toplevel").removesuffix(b"\n"))).resolve()
        except CheckError:
            raise CheckError("run dwt inside a Git working tree to inspect that repository")
        rows = scan(repo, cwd)
        if args.list_only:
            print("STATUS\tBRANCH\tPATH\tREASON")
            for index, row in enumerate(rows):
                print(line(index, row).split("\t", 1)[1])
            return 0
        if not sys.stdin.isatty() or not sys.stdout.isatty():
            raise CheckError("interactive terminal required; use dwt --list for a read-only report")
        if not any(row["identity"] for row in rows):
            print("No eligible worktrees. Run dwt --list to see protected entries and reasons.")
            return 0
        selected = select(rows, " ".join(args.query))
        if not selected:
            print("Cancelled; nothing removed.")
            return 0
        print("Worktrees to remove (branches will be preserved):")
        for row in selected:
            print("  " + display(row["entry"]["worktree"]) + " | " + display(row["reason"]))
        print("Active-use detection is best effort; close terminals, editors, and tasks using these paths.")
        if input(f"Type remove to delete these {len(selected)} worktree(s): ").strip() != "remove":
            print("Cancelled; nothing removed.")
            return 0
        return remove_selected(repo, cwd, selected)
    except (CheckError, OSError) as error:
        print("dwt: " + display(error), file=sys.stderr)
        return 1
    except (EOFError, KeyboardInterrupt):
        print("\nCancelled; nothing further removed.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
