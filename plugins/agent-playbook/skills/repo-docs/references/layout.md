# Documentation layout

Where each kind of repository documentation goes and what it contains. The last section lists the projects and conventions the rules were taken from.

## Kinds and homes

| Kind | File | Reader | Contents |
|---|---|---|---|
| Front page | `README.md` at the root | someone deciding whether to use the project | what it is, install, first use, package list, a performance summary, links |
| Package page | `<package>/README.md` | someone using that package | what it is, usage, features, configuration, platform notes |
| Results | `BENCHMARKS.md` | someone comparing performance | figures, method, machine, input, how to reproduce |
| Contributor guide | `CONTRIBUTING.md` | someone changing the code | toolchain, hooks, checks, tests, commit and release rules, where docs go |
| History | `CHANGELOG.md` | someone upgrading | changes per release, usually generated |
| Reporting | `SECURITY.md` | someone who found a vulnerability | how to report it, which versions get fixes |
| Code map | `ARCHITECTURE.md` or the repo's architecture notes | a new contributor | overview, coarse module map, invariants, layer boundaries |
| Guides and reference | `docs/*.md`, lowercase | a user with a task | tutorials, how-to pages, reference, explanation |
| Format or protocol specification | `docs/<format>.md` in the package that defines the format, beside the schema file when there is one | someone writing another reader or writer | byte layout, field meanings, versions, what a reader does with an unknown version |
| API detail | doc comments in the source | an API user | types, functions, errors, examples |

GitHub reads `CONTRIBUTING.md`, `SECURITY.md`, `CODE_OF_CONDUCT.md`, and `SUPPORT.md` from `.github/`, the root, or `docs/`, in that order.

## Root README

Sections, in this order. Leave out one that has nothing to say.

1. Title: the project name. Badges, if any, sit under it.
2. A paragraph on what it is and who it is for.
3. Install: released artifacts first, then a source build.
4. Usage: the shortest real example, or a link to the package that has it.
5. Packages (monorepo): a table of path, package name, and one line each, linking the package READMEs.
6. Supported targets, when a reader checks that list first: venues, protocols, platforms, or language bindings, as a table with the state of each.
7. Performance: one or two figures with their machine and input, at most one chart, and a link to `BENCHMARKS.md`.
8. Documentation: an index of the other files and what is in each.
9. Contributing: a link, unless the documentation index already has it.
10. License, last.

Keep it under 250 lines. A table of contents helps past 100 lines.

## Package README

1. Title: the package name the build tool accepts (`cargo -p`, `npm -w`, `go` import path). When the import name differs, say so in the next line.
2. A paragraph on what it is and what it depends on or builds on.
3. `Usage`: a minimal example. For a binary, how to build and run it.
4. `Features` (or options): a table of feature, default, and what it enables.
5. `Configuration`: fields or keys with defaults.
6. Sections for the package's own topics, under their own names.
7. `Platform and privileges`, when the package has such limits.
8. `Testing`: the one or two commands of the normal run. Longer procedures link to `docs/testing.md`.
9. `License`, last.

A library README is short and points to the API docs. The README of a binary or a CLI has its usage reference, and its config reference when that fits the length limit. Past the limit, the reference moves to `docs/` and the README links to it.

A package that only other packages in the same repository use may have no README: its manifest description and its row in the root table are enough. Give it one when it is published or consumed from another repository.

## BENCHMARKS.md

1. What was measured, in one paragraph.
2. Results: tables and charts, with units in the column headers.
3. For every table: the machine and OS, the input and its size, the version or commit, and the date. For a synthetic load, give the message mix and the rate.
4. Method: what is timed and what is left out, how many runs, which statistic. Say how the machine was set up for the run, where the OS exposes it: CPU governor, thread pinning, SMT and frequency boost, and what else was running.
5. Comparisons with other projects: their version or commit, their build flags, and what each row covers, so a reader can see where the rows are not like for like.
6. Reproduction: the command, or a link to the package file that has it.
7. Known noise: what moved between runs and why.

The root file has the published results. A package's own `BENCHMARKS.md` says how to run its benches, compare with a baseline, and refresh it. Put it at the package root or beside the harness in `benches/`. When a baseline refresh changes figures quoted elsewhere, the refresh steps list those places.

When every result belongs to one package and nothing spans packages, the results go in the package files and the root README links to them. A table measured on an older release says which one, so a reader does not take it for the current version.

## CONTRIBUTING.md

Setup, the checks that run locally and in CI, how to run the tests (and which need special inputs), commit and pull request rules, how releases are cut, and a table of where documentation goes. A long process, such as a review guide, moves to `docs/contributing/` and the file links to it.

## ARCHITECTURE.md

Short enough that every regular contributor reads it. Start with the problem, then a map of coarse modules that answers "where is the thing that does X". Name important files and types without linking them, since links go stale. State invariants, above all the ones that are an absence of something, and the boundaries between layers. Leave out how each module works inside. Write only what is unlikely to change. A repository with its own architecture notes (a `lat.md/` graph, a book) uses those and does not add this file.

## docs/

Sort pages by what the reader is doing (the Diataxis split):

1. Tutorial: a lesson that takes a newcomer through one working result.
2. How-to guide: steps for a reader who has a specific goal.
3. Reference: a description of the machinery, such as keys, flags, and formats.
4. Explanation: background and reasons.

Keep the source of these pages in the repository, also when a site renders them. A wiki or an external site is a separate history: a pull request that changes behavior cannot change the page in the same commit, and a checkout of an old tag does not have the pages that describe it.

Keep the four kinds apart. A how-to page that stops to explain design, or a reference table that turns into a walkthrough, serves neither reader. Contributor and internals pages sit in their own folder (`docs/contributing/`, `docs/internals/`), away from user pages.

## Moving content

1. Extract by line range, so tables, commands, and numbers arrive unchanged.
2. Leave a pointer where the content was: one or two sentences and a link.
3. Search the repository for the old heading and file name, in docs, code comments, CI, and architecture notes, and update each hit.
4. Fix image and link paths that were relative to the old file.
5. Run `scripts/docs_check.py` and the repository's own link or docs checks.

## Sources

Read on 2026-12-10.

1. `astral-sh/uv`: a root `BENCHMARKS.md` (results, reproduction, troubleshooting) and a README with one chart and a link to it.
2. `BurntSushi/ripgrep`: `GUIDE.md` and `FAQ.md` beside the README; `crates/ignore/README.md` is about 60 lines of description, docs link, usage, and example.
3. `tokio-rs/tokio`: a short `CONTRIBUTING.md` that points into `docs/contributing/`; `tokio-util/README.md` is about 13 lines.
4. `databento/dbn`: the library README is about 45 lines and points to docs.rs, and the CLI crate's README holds the usage reference.
5. `apache/arrow-rs` and `bytecodealliance/wasmtime`: short per-crate READMEs that point to the main docs, and contributor pages apart from user pages.
6. `tigerbeetle/tigerbeetle`: `docs/` split into start, concepts, coding, operating, reference, and internals.
7. `simdjson/simdjson`: performance in `doc/performance.md` and `benchmark/`, with prose figures and charts in the README.
8. matklad, "ARCHITECTURE.md": https://matklad.github.io/2021/02/06/ARCHITECTURE.md.html
9. Diataxis: https://diataxis.fr/
10. standard-readme (title, short description, install, usage, contributing, license last): https://github.com/RichardLitt/standard-readme
11. GitHub community health files: https://docs.github.com/en/communities/setting-up-your-project-for-healthy-contributions/creating-a-default-community-health-file
12. Cargo `readme` field: https://doc.rust-lang.org/cargo/reference/manifest.html#the-readme-field

Market-data, trading, queue, and messaging projects, read on 2026-12-10. Of the 25 projects, 5 have result tables or charts in the README, 1 gives one figure in prose, and 19 give none.

13. `nautechsystems/nautilus_trader`: no figure in the README. A root `BENCHMARKING.md` states the policy, and each crate has `benches/BENCHMARKS.md` with environment, measurement controls, reproduction, method, and results. Crate READMEs are about 55 lines: feature flags, a docs link, license. Guides are in `docs/` (concepts, how-to, developer guide, integrations) and a site renders them.
14. `exchange-core/exchange-core`: latency percentiles in the README with the hardware, the message mix, and the test commands, and a note that the table was measured on an older release.
15. `rigtorp/SPSCQueue` and `eclipse-iceoryx/iceoryx2`: results in the README with the machine named beside them. iceoryx2 keeps run commands in `benchmarks/README.md` and design documents in `doc/design-documents/`.
16. `aeron-io/aeron`, `LMAX-Exchange/disruptor`, `JCTools/JCTools`, `mgeier/rtrb`: a short README with no figures. The harness is in the repository or, for Aeron, in a separate benchmarks repository, and its README has run commands only. Aeron's guide, design pages, and configuration reference are in the GitHub wiki.
17. `OpenHFT/Chronicle-Queue` and `nicholassm/disruptor-rs`: the README is the whole guide and holds the result tables. Chronicle's is about 1,500 lines.
18. `ccxt/ccxt`, `hummingbot/hummingbot`, `barter-rs/barter-rs` (`barter-data`): the supported exchanges are a table in the README.
19. `real-logic/simple-binary-encoding` and `databento/dbn`: the format specification is outside the README. SBE has the schema file in the source tree and the rest in the wiki, and DBN links to a page on the vendor's site.
20. `crossbeam-rs/crossbeam`: each crate has its own README (about 95 lines: usage, compatibility, license) and `CHANGELOG.md`.
