#!/usr/bin/env python3
"""Check README.md and BENCHMARKS.md files against the repo-docs layout: a PostToolUse (Write|Edit) hook, and a CLI.

CLI:  docs_check.py [--json] [PATH...]   (files or directories; no PATH checks the current directory)
Hook: run with no arguments; reads the Write or Edit payload on stdin and returns the findings for the written
      file as additionalContext. Files with other names produce no output.

The rules are in ../references/layout.md. AGENT_PLAYBOOK_README_MAX_LINES changes the length limit (250), and
AGENT_PLAYBOOK_DOCS_CHECK=off turns the hook off.
"""
import json
import os
import re
import subprocess
import sys
from pathlib import Path

MAX_LINES = int(os.environ.get("AGENT_PLAYBOOK_README_MAX_LINES", "250"))
SKIP_DIRS = {".git", "node_modules", "vendor", "target", "dist", "build", "fixtures", "testdata", "third_party"}
CHECKED = {"readme.md", "benchmarks.md"}

# heading pattern, most non-blank lines the section may hold, where the rest belongs
MOVES = [
    (re.compile(r"bench|performance", re.I), 15, "BENCHMARKS.md; keep one or two figures, at most one chart, and a link"),
    (re.compile(r"contribut|development|hacking|git hooks", re.I), 15, "CONTRIBUTING.md; keep a link"),
    (re.compile(r"^(tests?|testing|running tests)\b", re.I), 30, "docs/testing.md or CONTRIBUTING.md; keep the one or two commands of the normal run"),
    (re.compile(r"change ?log|release notes|what's new", re.I), 10, "CHANGELOG.md; keep a link"),
]
HEADING = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")


def headings(lines):
    """(index, level, title) of every ATX heading outside fenced code."""
    found, fence = [], None
    for i, line in enumerate(lines):
        stripped = line.lstrip()
        marker = stripped[:3]
        if marker in ("```", "~~~"):
            fence = None if fence == marker else fence or marker
            continue
        if fence:
            continue
        match = HEADING.match(line)
        if match:
            found.append((i, len(match.group(1)), match.group(2)))
    return found


def check_readme(lines):
    """(line number, rule, message) for one README."""
    heads = headings(lines)
    first_text = next((i for i, line in enumerate(lines) if line.strip()), None)
    titles = [h for h in heads if h[1] == 1]

    if not titles or titles[0][0] != first_text:
        yield 1, "title", "start with one `# ` title: the project or package name"
    for index, _, _ in titles[1:]:
        yield index + 1, "title", "second `# ` title; use `## ` for sections"

    if titles:
        end = next((h[0] for h in heads if h[0] > titles[0][0]), len(lines))
        intro = [line for line in lines[titles[0][0] + 1:end] if line.strip() and not re.match(r"\s*(\[?!\[|<)", line)]
        if not intro:
            yield titles[0][0] + 1, "intro", "say what this is, in a sentence or a short paragraph, before the first section"

    if len(lines) > MAX_LINES:
        yield 1, "length", f"{len(lines)} lines, over {MAX_LINES}: move reference detail to docs/ or a file of its own kind and link to it"

    previous = 1
    for index, level, title in heads:
        if level > previous + 1:
            yield index + 1, "heading-level", f"`{title}` skips from level {previous} to {level}"
        previous = level

    sections = [h for h in heads if h[1] == 2]
    for position, (index, _, title) in enumerate(sections):
        end = sections[position + 1][0] if position + 1 < len(sections) else len(lines)
        size = sum(1 for line in lines[index + 1:end] if line.strip())
        for pattern, limit, home in MOVES:
            if pattern.search(title) and size > limit:
                yield index + 1, "wrong-home", f"`## {title}` has {size} lines; over {limit} it belongs in {home}"
                break
        if re.fullmatch(r"licen[sc]e", title, re.I) and position + 1 < len(sections):
            yield index + 1, "license-last", "`## License` is the last section"


def check_benchmarks(lines):
    text = "\n".join(lines)
    if "```" not in text and not re.search(r"\]\([^)#]+\)|`[^`\n]+ [^`\n]+`", text):
        yield 1, "reproduce", "give the command that produced the results, or link to the file that has it"
    has_results = any(re.match(r"\s*\|.*\d", line) for line in lines)
    if has_results and not re.search(r"\b(cpu|core|ghz|ram|gib|kernel|linux|macos|windows|apple|intel|amd|ryzen|epyc|xeon|graviton)\b", text, re.I):
        yield 1, "environment", "name the machine and OS the results were measured on"


def check(path):
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeDecodeError):
        return []
    rules = check_readme if path.name.lower() == "readme.md" else check_benchmarks
    return list(rules(lines))


def wanted(path):
    return path.name.lower() in CHECKED and not SKIP_DIRS & set(path.parts)


def collect(roots):
    for root in roots:
        if root.is_file():
            yield root
            continue
        try:
            listed = subprocess.run(
                ["git", "-C", str(root), "ls-files", "-co", "--exclude-standard"],
                capture_output=True, text=True, timeout=20, stdin=subprocess.DEVNULL,
            )
            names = listed.stdout.splitlines() if listed.returncode == 0 else None
        except (OSError, subprocess.TimeoutExpired):
            names = None
        if names is None:
            names = [str(p.relative_to(root)) for p in root.rglob("*.md")]
        yield from sorted(root / name for name in names if wanted(Path(name)))


def run_hook():
    if os.environ.get("AGENT_PLAYBOOK_DOCS_CHECK") == "off":
        return
    try:
        payload = json.load(sys.stdin)
        path = Path((payload.get("tool_input") or {}).get("file_path") or "")
    except (ValueError, AttributeError):
        return
    if not path.name or not wanted(path):
        return
    found = check(path)
    if not found:
        return
    listing = "\n".join(f"- L{line} {rule}: {message}" for line, rule, message in found)
    context = (
        f"Docs layout check flagged {len(found)} problem(s) in {path.name} (skill repo-docs, references/layout.md). "
        f"Fix them before reporting, or say why one stays.\n{listing}"
    )
    print(json.dumps({"hookSpecificOutput": {"hookEventName": payload.get("hook_event_name", "PostToolUse"), "additionalContext": context}}))


def main():
    args = sys.argv[1:]
    if not args and not sys.stdin.isatty():
        run_hook()
        return 0
    as_json = "--json" in args
    roots = [Path(a) for a in args if a != "--json"] or [Path(".")]
    report = {str(path): check(path) for path in collect(roots)}
    if as_json:
        print(json.dumps({path: [{"line": l, "rule": r, "message": m} for l, r, m in found] for path, found in report.items()}, indent=2))
    else:
        for path, found in report.items():
            for line, rule, message in found:
                print(f"{path}:{line}: {rule}: {message}")
        print(f"{sum(map(len, report.values()))} problem(s) in {len(report)} file(s)")
    return 1 if any(report.values()) else 0


if __name__ == "__main__":
    sys.exit(main())
