---
name: repo-docs
description: >
  Layout rules for a repository's own documentation: what goes in the
  root README, what goes in a package or crate README, and which content moves to a
  file of its own (BENCHMARKS.md, CONTRIBUTING.md, CHANGELOG.md, SECURITY.md,
  ARCHITECTURE.md, docs/). Use when writing, restructuring, or reviewing a
  README, on "the README is a mess", "structure the docs", "split the README",
  "where should this go", "add a BENCHMARKS.md", "write CONTRIBUTING.md",
  "crate README", "package README", or "docs layout", when adding benchmark
  results, test procedures, or contributor setup to a README, and when
  creating a new package in a monorepo. Covers structure and placement.
  Sentence-level prose belongs to humanizer and prose-check, and a
  bundled script checks README and BENCHMARKS files.
---

# Repo docs skill

A README answers what this is, how to get it, and how to use it. Content written for another reader (someone comparing performance, a contributor, an operator following a long procedure) goes into a file named for its kind, and the README links to it.

## Routing table (mandatory)

Read the matching reference BEFORE writing or moving documentation. Paths are relative to this skill's directory.

| Task touches | Read |
|---|---|
| a root or package README, BENCHMARKS.md, CONTRIBUTING.md, ARCHITECTURE.md, a `docs/` folder, moving content between them | `references/layout.md` |

## Before writing

1. List the documentation files that exist (`README.md` at every level, uppercase files at the root, `docs/`) and what is in each now. A repository that already has a layout keeps it; these rules fill the gaps.
2. For each block of content, decide who reads it: a first-time user, an API user, a contributor, someone comparing results, an operator. Content for a reader other than the first two leaves the README.
3. Find every reference to a heading or file you are about to move: other docs, code comments, CI, architecture notes. Update them in the same change.
4. Move text by exact extraction. Reword only the sentences that point at the old location.

## Core rules

- A fact has one home. Other files link to it and do not repeat it.
- Root README, in order: title, what it is in one paragraph, install or build, a first use, the package list in a monorepo, one or two performance figures with a link, a documentation index, license. Contributor setup is a link.
- Package README: title is the package name as the build tool knows it, then what it is, usage, features or options, configuration, platform notes, testing in one or two commands, license last. A library README is short and points to the API docs. The README of a binary has its usage reference.
- Generic sections use the same names in every package: `Usage`, `Features`, `Configuration`, `Testing`, `License`. A section about a topic only one package has is titled after that topic.
- Benchmark tables, method, and run conditions go in `BENCHMARKS.md`, with the machine, the input, the command, and the date or version. How to run and refresh a package's benches goes in that package's `BENCHMARKS.md`.
- Toolchain setup, hooks, checks, commit and release rules go in `CONTRIBUTING.md`. Long test procedures go in `docs/testing.md` beside the package.
- Uppercase names are for the kinds readers and hosts recognize: README, BENCHMARKS, CONTRIBUTING, CHANGELOG, SECURITY, ARCHITECTURE, CODE_OF_CONDUCT, LICENSE. Other documents are lowercase files under `docs/`.
- Commands in a README are copied from a run that worked, with the package name the tool accepts.

## Check

```sh
python3 scripts/docs_check.py [--json] [PATH...]
```

It checks every `README.md` and `BENCHMARKS.md` under the paths: one title, an opening paragraph, length (250 lines, `AGENT_PLAYBOOK_README_MAX_LINES`), heading levels, `License` last, and sections that have outgrown the README (benchmarks over 15 lines, contributor setup over 15, testing over 30, changelog over 10). A benchmarks file must give its command or link to it, and one with a results table must state the machine it ran on. In Claude Code the plugin runs it after each write to one of those files and hands the findings back; `AGENT_PLAYBOOK_DOCS_CHECK=off` turns that off. Run it over the repository before reporting a docs change done.

## Review checklist

Flag in a diff:

- Result tables, run conditions, or a comparison with other projects inside a README.
- Hook setup, commit rules, or release steps inside a README.
- The same commands or table in two files.
- A command in a README with a package name the build tool rejects, or a path that no longer exists.
- A link to a heading that was renamed or moved.
- A new package with no README when its siblings have one, or one whose generic sections use other names than its siblings'.
- An uppercase file at the root for a one-off topic that belongs in `docs/`.
