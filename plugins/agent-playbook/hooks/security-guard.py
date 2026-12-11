#!/usr/bin/env python3
"""PreToolUse (Bash|Edit|Write) hook: stop and ask before risky moments in daily work.

1. Skills, plugins, MCP servers, and remote scripts: SkillSpector scans a skill repo or marketplace
   before it is added; MCP servers, `curl | sh`, and git-URL tool installs always ask.
2. Secrets: gitleaks scans the staged diff before `git commit`. A `git add` or `git commit` that would put the
   friction log or a design-sweep report (`.agents/`) into git asks too, since those stay local.
3. Deploy and publish commands always ask; GitHub workflow edits get a zizmor check. One exception: a `git push`
   without force or delete, or a `gh pr merge` without `--admin`, into a GitHub repository listed in
   AGENT_PLAYBOOK_TRUSTED_REPOS (comma-separated `owner/name`) goes through without a prompt.

New dependencies are checked by dep-guard.py.

Every finding becomes a permission prompt for the user (permissionDecision "ask"). A missing scanner,
a network error, or a timeout never blocks work: that check is skipped.
"""
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile

SCAN_TIMEOUT_S = 90

ARG = r"""(?:"[^"]*"|'[^']*'|\S+)"""
# `git` and the options it takes before a subcommand, as in `git -C <dir> push` or `git -c k=v commit`
GIT = rf"\bgit(?:\s+(?:(?:-[Cc]|--git-dir|--work-tree|--namespace|--config-env)\s+{ARG}|--[\w-]+(?:={ARG})?|-[pP]))*\s+"
# a `cd <dir>` that the rest of the line runs after
CD = re.compile(rf"(?:^|&&|;|\n)\s*cd\s+({ARG})\s*(?=&&|;|\n)")
# `git commit -a` also commits unstaged changes to tracked files
COMMIT_ALL = re.compile(r"\s-[A-Za-z]*a[A-Za-z]*\b|--all\b")

DEPLOY = [
    (GIT + r"push\b", "git push"),
    (r"\b(npm|pnpm|bun)\s+publish\b|\byarn\s+(npm\s+)?publish\b", "package publish"),
    (r"\bcargo\s+publish\b", "crate publish"),
    (r"\b(twine\s+upload|uv\s+publish|poetry\s+publish|gem\s+push)\b", "package publish"),
    (r"\b(docker|podman)\s+(image\s+)?push\b", "image push"),
    (r"\bkubectl\s+(apply|create|delete|replace|patch|rollout|scale)\b", "Kubernetes change"),
    (r"\bhelm\s+(install|upgrade|uninstall|rollback)\b", "Helm release change"),
    (r"\b(terraform|tofu)\s+(apply|destroy|import)\b|\bpulumi\s+(up|destroy)\b", "infrastructure change"),
    (r"\bgh\s+release\s+(create|upload|delete)\b|\bgh\s+pr\s+merge\b", "GitHub release or merge"),
    (r"\bgh\s+stack\s+(push|submit|sync|link|merge|unstack|delete)\b", "gh stack push, PR, or merge"),
    (r"\b(vercel\s+(--prod|deploy)|netlify\s+deploy|fly\s+deploy|wrangler\s+(deploy|publish)|firebase\s+deploy)\b", "deploy"),
]
# `git push` flags that neither force, delete, skip hooks, nor name another destination
PLAIN_PUSH_FLAGS = {"-u", "--set-upstream", "--tags", "--follow-tags", "-q", "--quiet", "-v", "--verbose",
                    "--progress", "--atomic", "-n", "--dry-run"}
REMOTE_EXEC = re.compile(r"\b(curl|wget)\b[^|;&]*\|\s*(sudo\s+)?(sh|bash|zsh|python3?|node)\b|\b(sh|bash)\s+<\(\s*(curl|wget)\b|\biwr\b[^|]*\|\s*iex\b")
GIT_URL_INSTALL = re.compile(r"\b(uv\s+tool\s+install|uvx|pipx\s+install|pip3?\s+install|npm\s+(i|install)\s+-g|cargo\s+install)\b[^;&|]*\b(git\+|https?://github\.com/|--git\b)")


def emit(reasons):
    if reasons:
        print(json.dumps({"hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "ask",
            "permissionDecisionReason": " | ".join(reasons),
        }}))


def segments(cmd):
    """Split a shell line into simple commands on ; && || | and newlines."""
    return [s.strip() for s in re.split(r"&&|\|\||[;|\n]", cmd) if s.strip()]


def words(seg):
    try:
        return shlex.split(seg)
    except ValueError:
        return seg.split()


# ---------------------------------------------------------------- shared

def new_text_for(tool, ti):
    path = ti.get("file_path", "")
    if tool == "Write":
        return ti.get("content", "")
    try:
        old = open(path, encoding="utf-8").read()
    except OSError:
        return None
    a, b = ti.get("old_string", ""), ti.get("new_string", "")
    if not a:
        return None
    return old.replace(a, b) if ti.get("replace_all") else old.replace(a, b, 1)



# ---------------------------------------------------------------- skills, plugins, MCP

def skillspector(target, label=None):
    """One-line summary when SkillSpector rates the target anything but SAFE, else None."""
    if not shutil.which("skillspector"):
        return None
    with tempfile.TemporaryDirectory() as tmp:
        report = os.path.join(tmp, "report.json")
        try:
            subprocess.run(["skillspector", "scan", target, "--no-llm", "--format", "json", "--output", report],
                           capture_output=True, text=True, timeout=SCAN_TIMEOUT_S, stdin=subprocess.DEVNULL)
            data = json.load(open(report))
        except subprocess.TimeoutExpired:
            return f"SkillSpector did not finish scanning {target} within {SCAN_TIMEOUT_S}s; review it before installing"
        except (OSError, ValueError):
            return None
    ra = data.get("risk_assessment") or {}
    rec = data.get("risk_recommendation") or ra.get("recommendation") or ""
    sev = data.get("risk_severity") or ra.get("severity") or "?"
    if str(rec).upper() == "SAFE":
        return None
    skills = data.get("skills") or [data]
    cats = {}
    for s in skills:
        for i in s.get("issues", []):
            cats[i.get("category", "?")] = cats.get(i.get("category", "?"), 0) + 1
    top = ", ".join(f"{k} x{v}" for k, v in sorted(cats.items(), key=lambda kv: -kv[1])[:4])
    return f"SkillSpector rates {label or target} {sev} ({rec}): {top or 'see a full scan'}"


def config_dir():
    return os.environ.get("CLAUDE_CONFIG_DIR") or os.path.expanduser("~/.claude")


def repo_url(spec):
    if spec.startswith(("http://", "https://", "git@")):
        return spec
    if re.match(r"^[\w.\-]+/[\w.\-]+$", spec):
        return f"https://github.com/{spec}"
    return None


def extension_reasons(cmd):
    reasons = []
    for seg in segments(cmd):
        w = words(seg)
        joined = " ".join(w)
        if re.match(r"^npx\s+(-y\s+)?skills\s+add\s+\S+", joined):
            url = repo_url(w[w.index("add") + 1])
            if url and (r := skillspector(url)):
                reasons.append(r)
        elif re.match(r"^claude\s+plugin\s+marketplace\s+add\s+\S+", joined):
            url = repo_url(w[4])
            if url and (r := skillspector(url)):
                reasons.append(r)
        elif re.match(r"^claude\s+plugin\s+install\s+\S+@\S+", joined):
            market = w[3].split("@", 1)[1]
            d = os.path.join(config_dir(), "plugins", "marketplaces", market)
            if os.path.isdir(d) and (r := skillspector(d)):
                reasons.append(r)
        elif re.match(r"^claude\s+mcp\s+(add|add-json|add-from-claude-desktop)\b", joined):
            reasons.append(f"Adds an MCP server, which runs code with tool access: {seg[:160]}")
    if REMOTE_EXEC.search(cmd):
        reasons.append("Pipes a downloaded script straight into an interpreter; read the script first")
    if GIT_URL_INSTALL.search(cmd):
        reasons.append("Installs code straight from a git repository; check the source and pin a commit or tag")
    return reasons


def new_skill_file_reason(tool, ti):
    path = ti.get("file_path", "")
    installed = re.search(r"(^|/)\.claude(-[\w-]+)?/(skills/[^/]+/SKILL\.md|agents/[^/]+\.md|commands/[^/]+\.md)$", path)
    if tool != "Write" or not installed or os.path.exists(path):
        return None
    with tempfile.TemporaryDirectory() as tmp:
        d = os.path.join(tmp, "skill")
        os.makedirs(d)
        with open(os.path.join(d, "SKILL.md"), "w", encoding="utf-8") as fh:
            fh.write(ti.get("content", ""))
        return skillspector(d, label=path)


# ---------------------------------------------------------------- secrets, deploy, workflows

def git_calls(cmd, cwd, sub):
    """(directory, subcommand, arguments) for each `git <sub>` in the line, following `cd` and its `-C` options."""
    out = []
    for m in re.finditer(rf"({GIT})({sub})\b([^;&|]*)", cmd):
        here = cwd
        for d in CD.findall(cmd[:m.start()]) + re.findall(rf"\s-C\s+({ARG})", m.group(1)):
            here = os.path.normpath(os.path.join(here, os.path.expanduser(d.strip("\"'"))))
        # a directory this cannot resolve, such as `cd "$DIR"`, falls back to the session's
        out.append((here if os.path.isdir(here) else cwd, m.group(2), m.group(3)))
    return out


def gitleaks_reason(cmd, cwd):
    commits = git_calls(cmd, cwd, "commit")
    if not commits or not shutil.which("gitleaks"):
        return None
    with_unstaged = {}
    for here, _, rest in commits:
        with_unstaged[here] = with_unstaged.get(here, False) or bool(COMMIT_ALL.search(rest))

    leaks = []
    with tempfile.TemporaryDirectory() as tmp:
        scans = [(here, staged) for here, both in with_unstaged.items() for staged in ([True, False] if both else [True])]
        for n, (here, staged) in enumerate(scans):
            report = os.path.join(tmp, f"leaks-{n}.json")
            args = ["gitleaks", "git", "--pre-commit", *(["--staged"] if staged else []), "--redact", "--no-banner",
                    "--exit-code", "0", "--report-format", "json", "--report-path", report]
            try:
                subprocess.run(args, cwd=here, capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL)
                leaks += json.load(open(report)) or []
            except (subprocess.TimeoutExpired, OSError, ValueError):
                continue
    if not leaks:
        return None
    where = ", ".join(f"{l.get('File')}:{l.get('StartLine')} ({l.get('RuleID')})" for l in leaks[:3])
    return f"gitleaks found {len(leaks)} possible secret(s) in what this commit adds: {where}"


LOCAL_ONLY = re.compile(r"^\.agents/(friction\.md|design-sweep-[^/]*\.md)$")


def local_only_reason(cmd, cwd):
    """The friction log and design-sweep reports stay out of git (AGENTS.md, Bugs and Design Friction)."""
    def listed(here, *args):
        try:
            r = subprocess.run(["git", *args, "--", ":(top).agents"], cwd=here, capture_output=True, text=True,
                               timeout=10, stdin=subprocess.DEVNULL)
        except (OSError, subprocess.TimeoutExpired):
            return []
        return [p for p in r.stdout.splitlines() if LOCAL_ONLY.match(p)] if r.returncode == 0 else []

    found = []
    for here, sub, rest in git_calls(cmd, cwd, "add|commit"):
        # only a `git add` that stages everything, or names .agents, can pick up the log
        if sub == "add" and not re.search(r"\s(-A|--all|-u|--update|\.|:/|\*|\.agents\S*)(?=\s|$)", rest):
            continue
        found += listed(here, "diff", "--cached", "--name-only")
        if sub == "add":
            found += listed(here, "ls-files", "--others", "--exclude-standard") + listed(here, "diff", "--name-only")
        elif COMMIT_ALL.search(rest):
            found += listed(here, "diff", "--name-only")
    if not found:
        return None
    paths = ", ".join(f"`{p}`" for p in dict.fromkeys(found))
    return (f"{paths} would go into git, but the friction log and design-sweep reports stay local. Unstage with "
            "`git restore --staged <path>` and exclude both kinds with "
            "`printf '%s\\n' .agents/friction.md '.agents/design-sweep-*.md' >> \"$(git rev-parse --git-common-dir)/info/exclude\"`")


def deploy_reason(cmd, cwd):
    hits = [label for pat, label in DEPLOY if re.search(pat, cmd)]
    if hits and not only_trusted_pushes(cmd, cwd):
        return f"Outward-facing action ({', '.join(dict.fromkeys(hits))}): {cmd.strip()[:160]}"
    return None


# ---------------------------------------------------------------- trusted repositories

def trusted_repos():
    """The `owner/name` entries of AGENT_PLAYBOOK_TRUSTED_REPOS, lowercased."""
    return {s.lower() for s in re.split(r"[,\s]+", os.environ.get("AGENT_PLAYBOOK_TRUSTED_REPOS", "")) if s}


def github_slug(url):
    m = re.match(r"^(?:https://(?:[^/@]+@)?github\.com/|git@github\.com:|ssh://git@github\.com/)"
                 r"([\w.\-]+/[\w.\-]+?)(?:\.git)?/?$", url)
    return m.group(1).lower() if m else None


def git_out(directory, *args):
    try:
        r = subprocess.run(["git", "-C", directory, *args], capture_output=True, text=True, timeout=10,
                           stdin=subprocess.DEVNULL)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return r.stdout if r.returncode == 0 else None


def checkout_trusted(directory, trusted):
    """True when every remote of the checkout pushes to a trusted repository."""
    urls = re.findall(r"^\S+\t(\S+) \(push\)$", git_out(directory, "remote", "-v") or "", re.M)
    return bool(urls) and all(github_slug(u) in trusted for u in urls)


def simple_commands(cmd, cwd):
    """(directory, words) for each simple command, following plain `cd`; None for shell syntax this does not follow."""
    if re.search(r"[`$#\\\n]", cmd):
        return None
    lex = shlex.shlex(re.sub(r"\s2>&1(?=\s|$)", " ", cmd), posix=False, punctuation_chars=True)
    lex.whitespace_split = True
    lex.commenters = ""
    try:
        tokens = list(lex)
    except ValueError:
        return None

    out, here, w, before = [], cwd, [], ";"
    for tok in tokens + [";"]:
        if tok in ("&&", ";", "|", "||"):
            if w[:1] in (["cd"], ["pushd"], ["popd"]):
                # a cd inside a pipeline or an `||` list does not set the directory of what follows
                plain = w[0] == "cd" and len(w) == 2 and not w[1].startswith("-") and {before, tok} <= {"&&", ";"}
                here = os.path.normpath(os.path.join(here, os.path.expanduser(w[1]))) if plain and here else None
            elif w:
                out.append((here, w))
            w, before = [], tok
        elif re.fullmatch(r"[();<>|&]+", tok):
            return None
        elif re.fullmatch(r"""[^"']*""", tok):
            w.append(tok)
        elif re.fullmatch(r""""[^"]*"|'[^']*'""", tok):
            w.append(tok[1:-1])
        else:
            return None
    return out


def plain_push_or_merge(w, here, trusted):
    """True for a `git push` without force or delete, or a `gh pr merge` without --admin, into a trusted repository."""
    if w[:1] == ["rtk"]:
        w = w[1:]
    if here is None:
        return False

    if w[:1] == ["git"]:
        i = 1
        while w[i:i + 1] == ["-C"] and i + 1 < len(w):
            here = os.path.normpath(os.path.join(here, os.path.expanduser(w[i + 1])))
            i += 2
        if w[i:i + 1] != ["push"]:
            return False
        flags = [a for a in w[i + 1:] if a.startswith("-")]
        positional = [a for a in w[i + 1:] if not a.startswith("-")]
        if any(f not in PLAIN_PUSH_FLAGS for f in flags) or any(r.startswith(("+", ":")) for r in positional[1:]):
            return False
        # a first argument that is not a remote name is a URL or a path
        if positional and positional[0] not in (git_out(here, "remote") or "").split():
            return False
        return checkout_trusted(here, trusted)

    if w[:3] == ["gh", "pr", "merge"]:
        args = w[3:]
        if "--admin" in args or any(a.startswith(("http://", "https://")) for a in args):
            return False
        repo = os.environ.get("GH_REPO")
        for i, a in enumerate(args):
            if a in ("-R", "--repo"):
                repo = args[i + 1] if i + 1 < len(args) else ""
            elif a.startswith("--repo=") or (a.startswith("-R") and len(a) > 2):
                repo = a.split("=", 1)[1] if "=" in a else a[2:]
        return repo.lower() in trusted if repo is not None else checkout_trusted(here, trusted)
    return False


def only_trusted_pushes(cmd, cwd):
    """True when every outward-facing command in the line is a plain push or merge into a trusted repository."""
    trusted = trusted_repos()
    commands = simple_commands(cmd, cwd) if trusted else None
    if not commands:
        return False
    outward = [(here, w) for here, w in commands if any(re.search(pat, shlex.join(w)) for pat, _ in DEPLOY)]
    return bool(outward) and all(plain_push_or_merge(w, here, trusted) for here, w in outward)


def workflow_reason(tool, ti):
    path = ti.get("file_path", "")
    if not re.search(r"(^|/)\.github/workflows/[^/]+\.ya?ml$", path) or not shutil.which("zizmor"):
        return None
    new = new_text_for(tool, ti)
    if not new:
        return None
    with tempfile.TemporaryDirectory() as tmp:
        f = os.path.join(tmp, os.path.basename(path))
        with open(f, "w", encoding="utf-8") as fh:
            fh.write(new)
        try:
            out = subprocess.run(["zizmor", "--offline", "--format", "json", f], capture_output=True, text=True, timeout=30, stdin=subprocess.DEVNULL).stdout
            findings = json.loads(out or "[]")
        except (subprocess.TimeoutExpired, OSError, ValueError):
            return None
    serious = [x for x in findings if str((x.get("determinations") or {}).get("severity", "")).lower() in ("medium", "high")]
    if not serious:
        return None
    ids = ", ".join(dict.fromkeys(x.get("ident", "?") for x in serious))
    return f"zizmor flags this workflow change: {ids}"


def main():
    try:
        data = json.load(sys.stdin)
    except ValueError:
        return
    tool = data.get("tool_name", "")
    ti = data.get("tool_input") or {}
    cwd = data.get("cwd") or os.getcwd()
    reasons = []
    if tool == "Bash":
        cmd = ti.get("command", "")
        reasons += extension_reasons(cmd)
        reasons += [r for r in (gitleaks_reason(cmd, cwd), local_only_reason(cmd, cwd), deploy_reason(cmd, cwd)) if r]
    elif tool in ("Edit", "Write"):
        reasons += [r for r in (new_skill_file_reason(tool, ti), workflow_reason(tool, ti)) if r]
    emit(reasons)


if __name__ == "__main__":
    main()
