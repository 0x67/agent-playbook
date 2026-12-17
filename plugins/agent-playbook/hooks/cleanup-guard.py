#!/usr/bin/env python3
"""PostToolUse (Bash) and Stop hook: clean up the branches and worktrees a session made once their work merged.

PostToolUse records each branch and worktree the session creates: `git switch -c`, `git checkout -b`,
`git branch <name>`, `git worktree add`, and `gh stack init` or `add`. A branch is kept only when its reflog shows
it was created in the last two minutes, and a worktree only when its `.git` file is that new, so a command that
failed on an existing name records nothing. The records live in a per-session file in the temp directory.

At Stop, a recorded branch counts as done when GitHub lists a merged PR from it (`gh pr list --state merged`). Where
gh can't answer, such as on another host, a branch whose upstream is gone after a fetch counts instead. For each done
branch the hook lists the worktrees that still have it checked out, the local branch, and the branch on its remote,
and blocks the stop with that list so the agent cleans up. Each leftover is reported once. Branches and worktrees
the session did not create are never listed, so other sessions' work stays out of it. A git or gh error skips that
check. Cleanup rules: `AGENTS.md`, Cleanup After a Merge.
"""
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
import time

# a branch or worktree counts as made by the command only when it is this new, so one that was already there, such
# as the target of a `git branch` that failed, is never recorded
RECENT_SECONDS = 120
SEPARATORS = set("();<>|&")
ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
# git options that take a value before the subcommand; mirrors clone-guard.py
GIT_VALUE_OPTIONS = {"-C", "-c", "--git-dir", "--work-tree", "--namespace", "--config-env"}
# `git branch` flags that list, delete, rename, copy or configure instead of creating a branch
BRANCH_MODE_FLAGS = re.compile(r"^-([dDmMcClarvu]|-(delete|move|copy|list|all|remotes|show-current|contains|merged|"
                               r"no-merged|points-at|set-upstream-to|unset-upstream|edit-description|sort|format))")


def run(cwd, argv):
    try:
        r = subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=15, stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def git(cwd, *args):
    return run(cwd, ["git", *args])


# ---------------------------------------------------------------- command parsing

def commands(cmd):
    """Words of each simple command in a shell line, without leading VAR=value assignments."""
    words = None
    for text in (cmd, cmd.split("<<", 1)[0]):
        try:
            lexer = shlex.shlex(text, posix=True, punctuation_chars=True)
            lexer.whitespace_split = True
            words = list(lexer)
            break
        except ValueError:
            continue
    if not words:
        return []

    found, current = [], []
    for word in words + [";"]:
        if word and set(word) <= SEPARATORS:
            while current and ASSIGNMENT.match(current[0]):
                current.pop(0)
            if current:
                found.append(current)
            current = []
        else:
            current.append(word)
    return found


def option(args, names):
    """The value of the first of `names` in `args`, attached (`-bname`, `--create=name`) or as the next word."""
    for i, arg in enumerate(args):
        for name in names:
            if arg == name and i + 1 < len(args):
                return args[i + 1]
            if name.startswith("--") and arg.startswith(name + "="):
                return arg[len(name) + 1:]
            if not name.startswith("--") and arg.startswith(name) and len(arg) > len(name):
                return arg[len(name):]
    return None


def created(words, cwd):
    """(directory, branches, worktree paths) a command creates, or None when it creates nothing."""
    if words[:2] == ["gh", "stack"] and len(words) > 2 and words[2] in ("init", "add"):
        names = [w for w in words[3:] if not w.startswith("-")]
        return cwd, names, []
    if words[:1] != ["git"]:
        return None

    i = 1
    while i < len(words) and words[i].startswith("-"):
        if words[i] == "-C" and i + 1 < len(words):
            cwd = os.path.normpath(os.path.join(cwd, os.path.expanduser(words[i + 1])))
        i += 2 if words[i] in GIT_VALUE_OPTIONS else 1
    if i >= len(words):
        return None
    sub, args = words[i], words[i + 1:]

    if sub == "switch":
        branch = option(args, ["-c", "-C", "--create", "--force-create"])
        return (cwd, [branch], []) if branch else None
    if sub == "checkout":
        branch = option(args, ["-b", "-B"])
        return (cwd, [branch], []) if branch else None
    if sub == "branch":
        if any(BRANCH_MODE_FLAGS.match(a) for a in args):
            return None
        names = [a for a in args if not a.startswith("-")]
        return (cwd, names[:1], []) if names else None
    if sub == "worktree" and args[:1] == ["add"]:
        branch = option(args[1:], ["-b", "-B"])
        rest, skip = [], False
        for a in args[1:]:
            if skip:
                skip = False
            elif a in ("-b", "-B", "--reason", "--orphan"):
                skip = True
            elif not a.startswith("-"):
                rest.append(a)
        if not rest:
            return None
        path = os.path.normpath(os.path.join(cwd, os.path.expanduser(rest[0])))
        return cwd, [branch] if branch else [], [path]
    return None


# ---------------------------------------------------------------- state

def state_path(session):
    session = "".join(c for c in str(session) if c.isalnum() or c == "-")
    return os.path.join(tempfile.gettempdir(), f"agent-playbook-cleanup-{session}.json") if session else None


def load(path):
    try:
        with open(path, encoding="utf-8") as fh:
            state = json.load(fh)
    except (OSError, ValueError):
        return {}
    return state if isinstance(state, dict) else {}


def save(path, state):
    try:
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(state, fh, indent=2)
    except OSError:
        pass


def worktrees(repo):
    """{path: branch or None} for every worktree of the repo, the main one first."""
    out = git(repo, "worktree", "list", "--porcelain")
    found, path = {}, None
    for line in (out or "").splitlines():
        if line.startswith("worktree "):
            path = line[len("worktree "):]
            found[path] = None
        elif line.startswith("branch refs/heads/") and path:
            found[path] = line[len("branch refs/heads/"):]
    return found


def created_recently(repo, branch):
    """Whether the oldest reflog entry of the branch, its creation, is recent."""
    out = git(repo, "reflog", "show", "--date=unix", "--format=%gd", f"refs/heads/{branch}")
    found = re.search(r"@\{(\d+)\}$", (out or "").splitlines()[-1]) if out else None
    return bool(found) and time.time() - int(found.group(1)) < RECENT_SECONDS


def added_recently(path):
    """Whether a linked worktree's `.git` file, written when it is added, is recent."""
    try:
        return time.time() - os.path.getmtime(os.path.join(path, ".git")) < RECENT_SECONDS
    except OSError:
        return False


def record(data):
    path = state_path(data.get("session_id"))
    if not path:
        return
    cwd = data.get("cwd") or os.getcwd()
    state, changed = None, False

    for words in commands((data.get("tool_input") or {}).get("command", "")):
        if words[:1] == ["cd"] and len(words) > 1:
            target = os.path.normpath(os.path.join(cwd, os.path.expanduser(words[1])))
            cwd = target if os.path.isdir(target) else cwd
            continue
        made = created(words, cwd)
        if not made:
            continue
        where, branches, paths = made
        trees = worktrees(where)
        if not trees:
            continue
        repo = next(iter(trees))
        state = load(path) if state is None else state
        entry = state.setdefault(repo, {"branches": [], "worktrees": [], "reported": []})
        for branch in branches:
            if branch and branch not in entry["branches"] and created_recently(repo, branch):
                entry["branches"].append(branch)
                changed = True
        for tree in paths:
            # store the path as `git worktree list` prints it, which resolves symlinks such as /tmp
            listed = next((p for p in trees if os.path.realpath(p) == os.path.realpath(tree)), None)
            if listed and listed != repo and listed not in entry["worktrees"] and added_recently(listed):
                entry["worktrees"].append(listed)
                changed = True
    if changed:
        save(path, state)


# ---------------------------------------------------------------- stop

def merged_heads(repo):
    out = run(repo, ["gh", "pr", "list", "--state", "merged", "--limit", "200", "--json", "headRefName",
                     "--jq", ".[].headRefName"])
    return set(out.splitlines()) if out is not None else None


def gone_upstreams(repo):
    out = git(repo, "for-each-ref", "--format=%(refname:short) %(upstream:track)", "refs/heads") or ""
    return {line.split(" ", 1)[0] for line in out.splitlines() if line.endswith("[gone]")}


def remote_heads(repo, remote):
    out = git(repo, "ls-remote", "--heads", remote)
    if out is None:
        return None
    return {line.split("refs/heads/", 1)[1] for line in out.splitlines() if "refs/heads/" in line}


def leftovers(repo, entry):
    """Cleanup steps for the repo's recorded branches whose work merged; drops entries with nothing left."""
    trees = worktrees(repo)
    if not trees:
        return []
    main_tree = next(iter(trees))
    local = set((git(repo, "for-each-ref", "--format=%(refname:short)", "refs/heads") or "").splitlines())
    recorded_trees = {p: trees[p] for p in entry["worktrees"] if p in trees}
    # a gone upstream also follows a PR closed without merging, so it stands in only where gh can't answer
    merged = merged_heads(repo)
    candidates = set(entry["branches"]) | set(recorded_trees.values())
    done = (gone_upstreams(repo) if merged is None else merged) & candidates
    remotes, steps, keep = {}, [], []

    # a worktree the session made, or one on a branch it made, goes once its branch merged
    for path, checked_out in trees.items():
        if checked_out not in done or (path not in recorded_trees and checked_out not in entry["branches"]):
            continue
        if path == main_tree:
            steps.append(f"switch `{path}` off `{checked_out}` to the default branch")
        else:
            steps.append(f"remove worktree `{path}` (`git worktree remove {shlex.quote(path)}`)")

    for branch in entry["branches"]:
        remote = git(repo, "config", f"branch.{branch}.remote") or "origin"
        if remote not in remotes:
            remotes[remote] = remote_heads(repo, remote)
        on_remote = remotes[remote] is not None and branch in remotes[remote]
        # an unreachable remote keeps the branch tracked, since it may still be there
        if branch not in local and not on_remote and remotes[remote] is not None:
            continue
        keep.append(branch)
        if branch not in done:
            continue
        if branch in local:
            steps.append(f"delete local branch `{branch}` in `{repo}` (`git branch -D {shlex.quote(branch)}`)")
        if on_remote:
            steps.append(f"delete `{branch}` on `{remote}` (`git push {remote} --delete {shlex.quote(branch)}`, "
                         "a push that needs the user's go-ahead)")

    entry["branches"] = keep
    entry["worktrees"] = list(recorded_trees)
    return steps


def stop(data):
    path = state_path(data.get("session_id"))
    state = load(path) if path else {}
    if not state:
        return

    new = []
    for repo in list(state):
        entry = state[repo]
        steps = leftovers(repo, entry)
        new += [s for s in steps if s not in entry["reported"]]
        entry["reported"] = steps
        if not entry["branches"] and not entry["worktrees"]:
            del state[repo]
    save(path, state)

    if new:
        print(json.dumps({"decision": "block", "reason": (
            "Merged work this session created is still here. Clean it up: " + "; ".join(new) + ". Uncommitted "
            "changes in a worktree go to the user first. Leave worktrees and branches of other sessions alone.")}))


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return
    if data.get("hook_event_name") == "Stop":
        stop(data)
    elif data.get("tool_name") == "Bash":
        record(data)


if __name__ == "__main__":
    main()
