# agent-playbook

My setup for AI coding agents: engineering rules, language skills, a spec-driven workflow, and orchestration subagents. It installs as a Claude Code plugin. The skills and `AGENTS.md` also work in Cursor, Codex, Copilot, OpenCode and other agents that read `SKILL.md` or `AGENTS.md`.

I use this setup in my own daily work, and it took shape over a long stretch of real projects before it moved into this repo. Each week a scheduled agent reads the official release notes and checks the version references (each skill's release ladder, the JVM tool compatibility table, and the crate versions behind the low-latency pages). A reviewer on the highest model tier available re-checks every change against its source, and the result arrives as a pull request that I review before merging.

## Contents

The agent-playbook plugin is in `plugins/agent-playbook/`, and the paths in this table are relative to it. The repo root contains only the marketplace, so claude.ai can sync each plugin on its own.

| Path | What it does | Works in |
|---|---|---|
| `AGENTS.md` | Engineering rules: comments, tests, code growth, simplicity, search order, terminology | any agent |
| `skills/golang`, `skills/rust`, `skills/tauri`, `skills/cpp`, `skills/java`, `skills/kotlin` | Language skills with a routing table into `references/` and a post-write gate | any agent |
| `skills/jvm` | JVM platform shared by Java and Kotlin: Gradle, Maven, JUnit, Mockito, MockK, Spring, profiling, version compatibility, jdtls and kotlin-lsp navigation | any agent |
| `skills/software-design` | Language-agnostic naming, function size, types and construction (plain data or class, constructors, factories, builders, composition or inheritance, state machines, classic patterns), modularity, and architecture (SOLID, layered, MVC, hexagonal, DDD, CQRS, microservices) | any agent |
| `skills/services` | Cross-language rules for code that calls other systems or stores status: timeouts and deadlines, retries with backoff and jitter, idempotency keys, deduplicating consumers, guarded status changes, the transactional outbox, sagas and workflow engines, circuit breakers, bulkheads, rate limits; config loading, log levels and redaction, metrics and label cardinality, tracing, health checks, and graceful shutdown; input parsing, injection, per-object authorization, password hashing, webhook signatures, and SSRF | any agent |
| `skills/money` | Rules for code that computes, stores, or moves money: integer minor units or decimals and never binary floats, currency and scale on every amount with one conversion function per boundary, rounding rules taken from the business documents, allocation that keeps the total, double-entry postings that sum to zero, reversals instead of edits, balance checks inside the write, holds, instruction records and reconciliation for payouts, and audit trail options for the project to choose from | any agent |
| `skills/migrations` | Changes that running code or other teams still depend on: expand and contract for schema changes during rolling deploys, lock-safe operations on large tables, batched backfills, versioning and deprecation for APIs and messages others consume, and where the rule against backwards compatibility stops | any agent |
| `skills/repo-docs` | Layout of a repository's own documentation: what a root README and a package README hold and in which order, and what moves to `BENCHMARKS.md`, `CONTRIBUTING.md`, `ARCHITECTURE.md`, or `docs/`; shared section names across package READMEs; how to move content without losing references; a script that checks README and BENCHMARKS files for length, heading structure, and sections that belong in another file | any agent |
| `skills/prd` | Writes and reviews a product requirements document in `specs/<slug>/prd.md`: objective, current and success metrics, numbered user stories with testable requirements, flows and screen states, out of scope, non-functional requirements, a phased rollout, open questions; keeps a team's own PRD template when it has one, and hands `PRD-*` ids to `spec-driven` | any agent |
| `skills/ui-ux` | Interface design structure: token layers and naming, component separation, variant and state sheets, screen inventories with the ideal, empty, loading, error, and partial states, how to lay out a Claude Design canvas (component sheets, flow maps, change notes) or Design System artifact, and how to start from a codebase that has no system or designs; reads a PRD when there is one and works without it | any agent |
| `skills/test-cases` | Writes and reviews test cases in two forms: a combined product and engineering suite (user-visible checks beside system checks, with a run record) and an engineering-only test design that maps requirements to named automated tests; derives conditions by partitions, boundaries, decision tables, and state transitions; cites `PRD-*` and `REQ-*` ids when they exist | any agent |
| `skills/conventional-commits` | Conventional Commits headers for commits and PR titles, one-line commits with no AI attribution, a PR body layout, branch names, and stacked PRs for features over about 400 changed lines, with plain git or GitHub's `gh stack` extension; the repo's commitlint config, PR template, and history take precedence | any agent |
| `skills/low-latency` | Hot-path rules for any language (measure first, one writer, no per-message allocation, overflow policy, wait strategy, thread placement), with Rust pages for disruptor, crossbeam and rtrb, bytes and zerocopy, io-uring, measurement (criterion, hdrhistogram, loom, Miri), and CPU pinning | any agent |
| `skills/spec-driven` | Spec writing and implementation protocol, with templates and relay prompts | any agent |
| `skills/design-sweep` | Reviews the design friction agents log in `.agents/friction.md`, groups it by cause, proposes redesign options without changing code, and files one issue per group you approve | any agent |
| `skills/prose-check` | Local scan for AI-like writing: the vale-ai-tells rules (v1.37.0, MIT, vendored) through Vale or a built-in Python port, plus cross-sentence checks for repeated openings, colon reveals, closers, and templates across UI strings; see [Prose check](#prose-check) | Claude Code, claude.ai |
| `skills/orchestration-layers` | Dispatch ladder, model tier per handoff, model disclosure, parallel scheduling | Claude Code |
| `agents/` | `planning-subagent`, `implement-subagent` | Claude Code |
| `hooks/` | Injects `AGENTS.md` and a humanizer rule card at session and subagent start; reminds to load the Go, Rust, C/C++, Java, Kotlin, or JVM skill and run its post-write gate the first time matching code is edited or built, and points to the low-latency skill and its matching pages on the first read in a Rust repo whose `Cargo.toml` depends on a latency crate; asks you before risky moments: a new dependency, or a package it pulls in, with a malware or known-vulnerability advisory (OSV), an install script, or a version published less than 7 days ago (`AGENT_PLAYBOOK_MIN_AGE_DAYS`, publish times from deps.dev), checked on lockfile changes before `npm ci`, `pnpm install`, `yarn`, or `bun install`, and on `npm install <pkg>` or `pnpm add <pkg>` after resolving it in a temporary copy of the project, a skill, plugin, or MCP install (SkillSpector), a commit that adds a secret (gitleaks), a `git add` or `git commit` that would put the local friction log or a design-sweep report into git, a risky workflow edit (zizmor), and any push, publish, or deploy, including `gh stack push`, `submit`, `sync`, `link`, and `merge` (a `git push` without force or delete, or a `gh pr merge` without `--admin`, into a GitHub repository listed in `AGENT_PLAYBOOK_TRUSTED_REPOS` as comma-separated `owner/name` skips the prompt); asks before destructive database work (`DROP`, `TRUNCATE`, `DELETE` or `UPDATE` without `WHERE`, MongoDB drops, Redis `FLUSHALL`, migration resets and rollbacks) and before writes to a database host that is not local, in `psql`, `mysql`, `mongosh`, `redis-cli`, and other clients and in database MCP tools (`AGENT_PLAYBOOK_DB_GUARD=off` turns this off; ORM code and SQL built at runtime are not covered); marks repositories the agent clones, fork PR branches it checks out, and pulls that bring in files which run code on open, lists those files (folder-open tasks, install scripts, `.claude` hooks, devcontainer commands), and asks before the agent opens such a repo in an editor, installs, builds, tests, or runs its scripts, and before a recursive clone on a git older than the CVE-2025-48384 fixes; asks before a `gh pr create` whose diff passes 400 changed lines (`AGENT_PLAYBOOK_PR_MAX_LINES`, lockfiles not counted) or whose title or branch name breaks the Conventional Commits and `<type>/<slug>` rules, and before a `gh stack init`, `add`, `submit`, or `link` that would create a branch outside those rules, push a layer over the limit, or open PRs with generated titles, and before a `git cherry-pick` that copies a commit from one branch of a stack onto another, which leaves the stack unmergeable until it is rebased; records the branches and worktrees the agent creates and, at the end of a turn, lists those whose PR merged (or, where `gh` can't tell, whose remote branch is gone) so the agent removes the worktrees and deletes the branches locally and on the remote, leaving other sessions' work alone; in repos with `lat.md/`, injects the sections matching each prompt and runs lat's end-of-session check only when the session changed files; memory-search reminder; after a write to a `README.md` or `BENCHMARKS.md`, runs the `repo-docs` layout check and hands back what to fix (`AGENT_PLAYBOOK_DOCS_CHECK=off` turns this off); after a Markdown, text, HTML, JSX/TSX, Vue, or Svelte write, runs the `prose-check` scan on the written lines and hands the flagged ones back for revision; before a message or document leaves through Slack, Jira, Confluence, Gmail, Notion, Claude Docs, Google Docs, Google Slides, a commit body, or a `gh` PR or issue body, stops a flagged one once with its findings (an identical resend goes through); before an Artifact publish, stops once when the agent has not loaded the humanizer skill since its last compaction, then checks the local files and stops only for findings new to that file | Claude Code |
| `../session-hud` | Separate plugin in the same marketplace: a usage row under the prompt (context, rate limits, cost) and a TODO list shared by every session, see its [README](plugins/session-hud/README.md) | Claude Code |
| `../vetted-skills` | Separate plugin in the same marketplace: the seven `better-*` interface skills, `interface-review`, Waza `ui`, Kami, and `modern-web-guidance`, each copied from a pinned commit after a SkillSpector scan, see [Vetted third-party skills](#vetted-third-party-skills) | Claude Code, claude.ai |

## Install (Claude Code)

The hooks need `sh`, `python3`, `jq`, and `git` on `PATH`. Without `jq` the language reminder does not appear; everything else still works. The dependency check calls the public OSV API (`api.osv.dev`) and needs network access; when it is unreachable the check is skipped.

1. Add the marketplaces, then install agent-playbook:

   ```
   /plugin marketplace add blader/humanizer
   /plugin marketplace add 0x67/agent-playbook
   /plugin install agent-playbook@0x67
   ```

   agent-playbook declares [humanizer](https://github.com/blader/humanizer) as a dependency. The install also brings in `humanizer@humanizer`. Claude Code installs dependencies only from marketplaces you have added, which is why that line comes first. If you skip it, agent-playbook installs but does not load; adding the humanizer marketplace afterwards installs it and fixes that.
2. Start a new session. Nothing else to configure: the hooks inject `AGENTS.md` and the humanizer rule card, and skills and subagents show up with the plugin prefix (`agent-playbook:golang`, `agent-playbook:planning-subagent`).
3. Optional: add any of the extras below.

Update with `claude plugin marketplace update 0x67` and `claude plugin update agent-playbook@0x67`.

## Other agents

Cursor, Codex, Copilot, OpenCode and the rest get the skills through the [skills CLI](https://github.com/vercel-labs/skills), and the rules by copying `AGENTS.md` into a project or the tool's global rules file:

```
npx skills add 0x67/agent-playbook
```

Hooks and subagents are Claude Code only, so nothing injects the rules automatically, and the humanizer plugin is not there. `AGENTS.md` covers that gap: its own writing rules apply without the humanizer skill.

## Optional extras

Each extra is used when present. It works without it. [docs/benchmarks.md](docs/benchmarks.md) has measured token and cost numbers for every part of the setup, including what did not pay off.

| Extra | What it adds | Install (macOS; other platforms in each project's docs) | Without it |
|---|---|---|---|
| [fff](https://github.com/dmtrKovalenko/fff) MCP | Exact text and file search, first in the `AGENTS.md` search order | `brew install dmtrkovalenko/fff/fff-mcp`, then `claude mcp add-json -s user fff '{"type":"stdio","command":"fff-mcp","args":["--no-update-check"],"alwaysLoad":true}'` (`alwaysLoad` keeps its three tools out of tool search, so agents use them without a lookup first) | Built-in Grep and Glob; the agent says why |
| [Semble](https://github.com/MinishLab/semble) MCP | Semantic code search | `uv tool install 'semble[mcp]'`, then `claude mcp add-json -s user semble '{"type":"stdio","command":"semble","args":[],"alwaysLoad":true}'` (needs [uv](https://docs.astral.sh/uv/); launched through `uvx` instead, each running server holds uv's cache lock, so `uv cache prune` cannot run while sessions are open) | Text search only |
| [codebase-memory](https://github.com/DeusData/codebase-memory-mcp) MCP | Callers, callees, routes, and types from a code graph before multi-file reads | Install the `codebase-memory-mcp` binary per its README, then `claude mcp add -s user codebase-memory -- codebase-memory-mcp` | More file reads |
| LSP plugins from [claude-plugins-official](https://github.com/anthropics/claude-plugins-official) | `gopls-lsp`, `rust-analyzer-lsp`, `clangd-lsp`, `jdtls-lsp`, `kotlin-lsp` back the `LSP` tool the Go, Rust, C/C++, and Java/Kotlin skills prefer | `/plugin marketplace add anthropics/claude-plugins-official`, then `/plugin install clangd-lsp@claude-plugins-official` (same for the others); the language server must be on `PATH` | Grep-based code navigation |
| [rtk](https://www.rtk-ai.app/) | Compresses shell command output before it reaches the model. Claude Code already cuts outputs over about 30 KB to a short preview, and rtk can shrink such an output back under that limit so more of it ends up in context; an A/B run in [docs/benchmarks.md](docs/benchmarks.md) cost 46% more for that reason | `brew install rtk`, then `rtk init -g --hook-only` (`--agent cursor` and others for other tools). Claude Code does not treat the rewritten commands as read-only and asks before each one; add the read-only wrappers to `permissions.allow`, such as `Bash(rtk git status:*)`, `Bash(rtk git diff:*)`, `Bash(rtk git log:*)`, `Bash(rtk ls:*)`, `Bash(rtk grep:*)`, and `Bash(rtk read:*)`, and leave out `rtk find`, which passes `-delete` and `-exec` through | Full command output, more tokens |
| [lat.md](https://www.npmjs.com/package/lat.md) | `lat` CLI for `lat.md/` architecture graphs | `npm i -g lat.md` | The lat reminder does not appear in repos without `lat.md/` |
| [caveman](https://github.com/JuliusBrussee/caveman) | Terse chat replies. Measured: answers about 10% shorter, no cost saving, and about 5.9k extra prompt tokens per session | `/plugin marketplace add JuliusBrussee/caveman`, then `/plugin install caveman@caveman`; its `[CAVEMAN]` status line badge is optional, and the mode works without it | Normal replies; nothing in agent-playbook depends on it |
| [gitleaks](https://github.com/gitleaks/gitleaks) | Stops a commit that adds a key or token: the `security-guard` hook asks you first | `brew install gitleaks` | Commits are not scanned for secrets |
| [SkillSpector](https://github.com/NVIDIA/skillspector) | Scans a skill repo, plugin marketplace, or new `SKILL.md` before it is installed, and asks you when it is not rated safe | `uv tool install git+https://github.com/NVIDIA/skillspector.git` | Skill and plugin installs are not scanned; `claude mcp add`, `curl \| sh`, and git-URL installs still ask |
| [Vale](https://vale.sh) | Lints prose the agent writes for AI-like patterns, using [vale-ai-tells](https://github.com/tbhb/vale-ai-tells) v1.37.0 (MIT, vendored with tuned rule levels) for the `prose-check` skill and hook; runs offline | `brew install vale` | The skill's Python port runs instead: 132 of the 137 rules, about 97% of Vale's findings on the files compared |
| [zizmor](https://github.com/zizmorcore/zizmor) | Checks GitHub Actions workflow edits for injection and permission problems before they are written | `brew install zizmor` | Workflow edits are not checked |
| [better-writing and better-typography](https://github.com/jakubkrehel/skills) | Reviews of interface copy (buttons, errors, empty states, plurals, capitalization) and of how text renders (type scale, line-height, weights, `tabular-nums`, wrapping). Neither overlaps with humanizer, which covers prose. Measured: no gain on common UI problems, about 45% more cost ([docs/benchmarks.md](docs/benchmarks.md)) | `/plugin install vetted-skills@0x67` (pinned at commit `1eb03d2`, where SkillSpector rates both skills safe; the plugin also adds the other five `better-*` skills, `interface-review`, Waza `ui`, Kami, and `modern-web-guidance`). Other agents: `npx skills add jakubkrehel/skills --skill better-writing --skill better-typography`; the full repo scans HIGH because of other skills, so install only these two. Once installed they load on their own for UI copy and typography work, or on demand with `/better-writing` and `/better-typography` | General UI review from the model alone |
| [Kami](https://github.com/tw93/Kami) | Typesets documents from templates into PDF, PNG, and editable PowerPoint: resumes, one-pagers, long documents, letters, slide decks, social cards, and landing pages. Not measured here | `/plugin install vetted-skills@0x67` (pinned at commit `e82bb39`), or upstream with `/plugin marketplace add tw93/Kami`, then `/plugin install kami@kami`. SkillSpector rates it CRITICAL at `e82bb39`; the findings read on 2026-11-09 were CJK text, HTML template comments, cleanup of its own temp files, and install hints. It checks GitHub for a newer release once a day, and downloads CJK fonts and a math renderer the first time they are needed. PDF output needs WeasyPrint, and math needs Node.js 20 or 22 | Documents as plain Markdown or HTML, with no layout system |
| [Waza `ui`](https://github.com/tw93/Waza) | Builds and restyles pages and components, and polishes them from screenshots of the rendered UI. Not measured here | `/plugin install vetted-skills@0x67` (pinned at commit `5821754`, where SkillSpector rates `ui` safe), or upstream with `/plugin marketplace add tw93/Waza`, then `/plugin install waza-ui@waza`. Install only the skills you want: the `waza` bundle also adds its own rules, and its `read` skill can send search queries to DeepSeek when `DEEPSEEK_API_KEY` is set | UI work from the model alone |
| [modern-web-guidance](https://github.com/GoogleChrome/modern-web-guidance) | The Chrome team's 209 guides on current web platform features, such as popovers, anchor positioning, view transitions, autofill, Core Web Vitals, and passkeys. The agent searches them with an npm CLI before HTML, CSS, or browser JavaScript work. Not measured here | `/plugin install vetted-skills@0x67` (pinned at commit `4dd9683`, with every CLI call rewritten to `DISABLE_TELEMETRY=1 npx -y modern-web-guidance@1.0.0`; upstream runs `@latest` and sends each search query to Google). SkillSpector rates it CRITICAL at `4dd9683`; the 14 findings read on 2026-11-16 were phrase matches in guide text and code samples, plus one mixed-script flag. The first search downloads the 16.5 MB package from npm, and the CLI needs Node.js 22 or later. The skill tells the agent to run it first on every web UI task and to end each such reply with a `### Modern Web Guidance` section | Web UI work from the model alone |
| session-hud (this repo) | Usage row under the prompt and a shared TODO pane (`/todo`) | `/plugin install session-hud@0x67` | The built-in status line and `/usage` |
| [tech-debt-skill](https://github.com/ksimback/tech-debt-skill) | Tech debt audits | `npx skills add ksimback/tech-debt-skill` | Nothing; agent-playbook does not reference it |

## Untrusted repositories

A repository can run code as soon as it is opened: a `.vscode/tasks.json` task set to run on folder open, a devcontainer `initializeCommand`, or Claude Code hooks in `.claude/settings.json`. Fake job tests and compromised maintainer accounts have used the first. The `clone-guard` hook covers repos the agent clones. For repos you clone and open yourself:

1. In VS Code, set `"task.allowAutomaticTasks": "off"` and keep Workspace Trust on. An unknown folder then opens in Restricted Mode.
2. Cursor has Workspace Trust off by default. Turn it on with `"security.workspace.trust.enabled": true`.
3. In Claude Code, accept the trust prompt only for repos you know, and install Claude Code updates as they come out.
4. Open unknown repos in a devcontainer or a VM, and keep git at 2.50.1 or later for recursive clones.

## Model tiers

Each subagent declares a default tier in its frontmatter, and both `planning-subagent` and `implement-subagent` run on sonnet; the orchestrator raises a unit to opus by the rules in `orchestration-layers`. Set `CLAUDE_CODE_SUBAGENT_MODEL=sonnet` in the `env` block of your Claude Code settings so a spawn without a model does not inherit the session model. Code review uses the built-in `/code-review` skill. `agent-playbook:orchestration-layers` has the table for choosing a tier per handoff. To pin the version an alias resolves to, set `ANTHROPIC_DEFAULT_OPUS_MODEL`, `ANTHROPIC_DEFAULT_SONNET_MODEL`, `ANTHROPIC_DEFAULT_HAIKU_MODEL`, or `ANTHROPIC_DEFAULT_FABLE_MODEL` in the `env` block of your Claude Code settings.

## Vetted third-party skills

`plugins/vetted-skills` holds copies of eleven third-party skills taken from fixed commits, so Claude Code and claude.ai load the exact version that was scanned. `scripts/vendor-skills.json` lists each skill's repo, folder, and commit.

1. `scripts/vendor-skills.py` downloads each pinned commit, scans the skill folder with `skillspector scan --no-llm`, and replaces the copy only when SkillSpector recommends SAFE.
2. A skill rated above that needs an `accepted` block with the same commit, the accepted severity, and the review date. Kami and `modern-web-guidance` have one for their CRITICAL ratings.
3. `--bump` moves every pin to the head of the upstream default branch first, so Kami fails after a bump until someone reviews the new commit. `--only <name>` limits the run to one skill.
4. An entry's `replace` map rewrites text in the skill's Markdown files before the scan. `modern-web-guidance` uses it to pin its CLI to 1.0.0 with telemetry off. A bump stops at an entry with `replace` until someone checks the pins against the new commit and sets `sha` by hand.
5. The script also lists frontmatter that claude.ai ignores or strips, such as extra keys or angle brackets in a description.


In claude.ai, add this repo under Customize, Add marketplace, Add from a repository, then install `agent-playbook` and `vetted-skills`. claude.ai syncs on each push to `main`. Only the skills work in chat; hooks and subagents do not run there.

## Prose check

`skills/prose-check` flags writing patterns that readers often take as machine-written (stock phrasing, contrast formulas, templated sentences) at the word, sentence and paragraph level, and across sets of UI strings. It is a style check: it cannot tell whether a person or a model wrote a text, because human engineering blogs from before 2022 score in the same range as Claude output ([benchmarks](docs/benchmarks.md#large-corpora)). Text stays on the machine, or in claude.ai's sandbox when the skill runs there.

**Setup**

1. Nothing beyond `python3` is required: the skill's Python port runs the vale-ai-tells rules without Vale.
2. `brew install vale` lets the skill and hooks run Vale itself, which adds the five `sequence` rules the port skips.
3. With `uv` on `PATH`, `scripts/run.sh` loads the `regex` module (pinned to 2026.11.9 and downloaded once into uv's cache). The port then compiles the 14 lookbehind patterns that Python's `re` rejects. Without uv, `python3 -m pip install --user regex==2026.11.9` does the same.

**When it runs**

1. `/prose-check FILE...`, or a request to check some writing, runs it on demand. Markdown and text files are read as prose. HTML, JSX/TSX, Vue, Svelte, PowerPoint and JSON files have their strings extracted first, then each string and the whole set are checked.
2. After a Write or Edit to a prose or UI file, the flagged lines in that edit go back to the agent. JSON and PowerPoint files are left out of this hook.
3. Before a Slack, Jira, Confluence, Gmail, Notion, Claude Docs, Google Docs or Google Slides send or write, a flagged message is stopped once with its findings, and so is a commit message with a body (`git commit -m` or `-F`) or an inline `gh pr` or `gh issue` body. A header-only commit is too short to check. Sending the identical text again goes through, which is how text the user wrote gets sent unchanged.
4. Before an Artifact publish, the local files go through the same check. A publish is stopped only for findings that file has not shown before, so a finding kept on purpose does not block every later publish.
5. In claude.ai the skill arrives through the marketplace sync and runs the port in code execution when asked, without the hooks.

**Maintenance**

1. `scripts/vendor-vale-style.py` downloads the pinned vale-ai-tells release and regenerates the rule JSON that the port reads. It needs PyYAML.
2. `scripts/prose-parity.py FILE...` then compares the port with Vale and exits 1 when the port reports fewer than 90% of Vale's findings.

Speed, agreement with Vale, and side-by-side samples are in [docs/benchmarks.md](docs/benchmarks.md#prose-check). The samples live in `docs/samples/prose-check/`.

## Evals

`plugins/agent-playbook/evals/` holds a `claude plugin eval` suite with one case per skill trigger and standing rule. Each case runs with and without the plugin, and the report shows what the plugin changes. Run `plugins/agent-playbook/evals/run.sh`, adding `--case <name>`, `--runs <n>`, or `--model <alias>` as needed. Eval sandboxes load only the plugin under test, and agent-playbook will not load without its humanizer and fable dependencies, and the script evals a temporary copy with those dependencies removed. Results go to `plugins/agent-playbook/evals/results/`, which git ignores. Cases run one at a time by default. With `--concurrency` above 1, cases that start together each pay the shared prompt prefix as a cache write instead of reading it, which makes the run cost more.

## License

MIT. `plugins/agent-playbook/hooks/humanizer-card.md` condenses rules from [blader/humanizer](https://github.com/blader/humanizer) (MIT).
