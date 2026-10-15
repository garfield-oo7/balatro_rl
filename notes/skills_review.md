# Skills review: mattpocock/skills and pstack

Review date: 2026-10-15. Scope: every skill in two public skill repositories, judged against one question: does it concretely improve writing Python RL code, running experiments, documenting and teaching, reviewing code, managing this repo, or building the explainer pages? Adopted skills live under `.claude/skills/<name>/`; nothing else in the repo was touched and nothing was committed. Licence texts and commit hashes are in `.claude/skills/ATTRIBUTION.md`.

## 1. Repositories found

| Asked for | Resolved to | Confidence | Runners-up considered |
|---|---|---|---|
| Matt Pocock's skills | https://github.com/mattpocock/skills, MIT, commit `49dd158d1076134a641b33efb035946536778336` (2026-10-09, "wizard: template fixes"). 38 `SKILL.md` files under `skills/{engineering,productivity,misc,in-progress}` (`deprecated/` is empty). | High. The only `mattpocock` repo whose content is agent skills; the README names it as the source of his `grill-me`, `tdd`, `handoff` etc. | `mattpocock/skills-wizard` (a scaffolding tool, not skills). |
| "poteot (pstack)" | **Poteto** = Lauren Tan (GitHub `poteto`). pstack is a Cursor plugin, canonical source https://github.com/cursor/plugins, directory `pstack/`, MIT (Lauren Tan), plugin version 0.15.25, monorepo commit `e5136d82418d2db3165ea1050d17577cd618cc05` (2026-10-15, "pstack: restate four overspecified principles as reasoning, not rules"). 54 `SKILL.md` under `pstack/skills/`, 3 under `pstack/automations/benny/skills/`, 2 agent definitions under `pstack/agents/`. | High on the author and the plugin. The spelling "poteot" is a transposition of "poteto"; "pstack" is her plugin's name. Medium on which checkout to call canonical: the plugin is published from the cursor/plugins monorepo, not from a repo under her account. | https://github.com/backnotprop/pstack, a Claude Code port that syncs upstream (commit `6f131f137de64fdaf928278c0fd9ecec520ccbee`, "Sync upstream cursor/plugins/pstack @ e5136d8"); its diffs against upstream only reword the model-settings and transcript paths and it still carries Cursor model slugs, so copies were taken from the canonical tree. `steipete` was checked and rejected: his repos are `agent-rules`, `claude-code-mcp`, `Peekaboo`; none is called pstack. |

Clones (shallow, sparse for the monorepo), all siblings of `balatro_rl`, all treated as untrusted data (read only; no script from them was executed; the Python that read them ran with `-I`):

- `/Users/garfield007/personal_projects/mattpocock-skills`
- `/Users/garfield007/personal_projects/poteto-pstack` (only `pstack/` checked out)
- `/Users/garfield007/personal_projects/pstack-mirror-backnotprop` (used only to diff against upstream)

## 2. Verdicts, every skill

Legend: **as-is** = copied unchanged except the attribution line; **changed** = adapted; **no** = not relevant. "User" and "model" give the invocation mode as installed (`disable-model-invocation: true` means the user calls it by `/name`; model means Claude can reach it on its own when the description matches).

### 2a. mattpocock/skills (38)

| Skill | What it does, when it triggers | Verdict | Reason |
|---|---|---|---|
| engineering/ask-matt | Answers "what would Matt do" from his published opinions. | no | Persona skill; nothing project-specific to gain. |
| engineering/code-review | Reviews a diff against the originating spec and the repo's coding standards, Fowler smells, delegates sub-reviews. | changed, as `review-diff` (model) | Core reviewing skill. Renamed because `code-review` collides with a Claude Code built-in (mattpocock's own `.out-of-scope/harness-name-collisions.md` says to rename the copy). Spec source and standards rewired to this repo. |
| engineering/codebase-design | Deep modules, design-it-twice, interface seams; triggers on "where should this live", refactors, new modules. | changed (model) | Directly useful for the wrapper, env factory, and evaluator seams. TS examples replaced by Python ones; this repo's seams named. |
| engineering/diagnosing-bugs | Hypothesis-driven debugging loop with a human-in-the-loop script, ADR on resolution. | changed (model) | Debugging an RL env is exactly this loop. Adds fixed-seed replay, greedy trace, smoke train, and `--raw` differential as loop steps. |
| engineering/domain-modeling | Ubiquitous language, glossary, ADRs, bounded contexts. | changed (model) | The project already suffers from overloaded terms (round, won, baseline, level). Single context; `GLOSSARY.md` at root; ADRs in `notes/adr/`. |
| engineering/grill-with-docs | Interrogates a plan against the project's own docs. | as-is (user) | Works unchanged; the docs are `0x_*.md` and `notes/`. |
| engineering/implement | Picks the next ticket from a tracker and implements it. | no | Ticket-tracker driven; this repo has none. |
| engineering/implement-spec | Implements a spec file end to end. | no | Overlaps the roadmap-driven flow the main session already uses; the spec format assumes to-spec. |
| engineering/improve-codebase-architecture | Multi-session architecture improvement program with a tracker. | no | Too large for a two-script codebase; codebase-design covers the useful part. |
| engineering/pr | Opens a PR with a templated body. | no | Repo commits to main; no PR flow. |
| engineering/prototype | Throwaway prototype in `.scratch/`. | no | Smoke trains already serve this; the `.scratch/` convention is not used here. |
| engineering/research | Background research agent that writes a report. | changed (model) | Useful for "what did project X do" questions. Checks `02_`/`03_`/`04_` and `notes/research/` first; source-trust ladder added; output path fixed. |
| engineering/retro | Session retrospective that proposes rule and standards changes. | changed (user) | Fits the learn-as-you-go goal. AGENTS.md/CODING_STANDARDS.md mapped to `CLAUDE.md` and review-diff; "pre-training sanity" and "measurement honesty" categories added. |
| engineering/setup-matt-pocock-skills | Installs his skill set and conventions into a repo. | no | Installer for his layout. |
| engineering/tdd | Red-green-refactor with test and mocking guides. | changed (model) | Needed once `tests/` exists. pytest, `.balatro/bin/python`, project seams; pstack's "when a failing test is impractical" folded in to resolve the name collision. |
| engineering/to-spec | Turns a conversation into a spec document. | no | Roadmap and notebook entries are the project's spec format. |
| engineering/to-tickets | Splits a spec into tracker tickets. | no | No tracker. |
| engineering/triage | Triages tracker tickets. | no | No tracker. |
| engineering/wayfinder | Routes the user to the right mattpocock skill. | no | Router for his set; the adopted set is different. |
| engineering/wizard | Walks a human through manual setup steps with a shell template. | changed (model) | Phase 0 (Steam, Lovely, Steamodded, balatrobot) is manual; values go to `notes/phase0_log.md`. |
| productivity/grill-me | Asks hard questions until the plan is solid. | as-is (user) | Good before any experiment design. |
| productivity/grilling | Questioning technique reference the other grill skills share. | as-is (model) | Dependency of grill-me and grill-with-docs. |
| productivity/handoff | Writes a handoff note for the next session. | as-is (user) | Sessions here are long and get compacted; unchanged. |
| productivity/teach | Multi-session curriculum: mission, reference, lessons, learning records. | changed (user) | The project is a curriculum. Workspace mapped onto roadmap, primer, explainer pages, `notes/learning_records/`. |
| productivity/to-questionnaire | Converts open questions into a questionnaire doc. | no | grill-me covers the need. |
| productivity/wait-what | Stops and explains what just happened. | as-is (user) | Useful for an RL learner. |
| productivity/writing-for-agents | How to write skills and CLAUDE.md. | as-is (model) | Needed to maintain this skill set. |
| misc/git-guardrails-claude-code | Hook script that blocks dangerous git commands. | as-is (model) | Protects an unversioned-by-hobbyist repo; the script is copied, not installed (installation is a settings change for the main session). |
| misc/migrate-to-shoehorn | Migrates tests to the shoehorn TS library. | no | TypeScript. |
| misc/scaffold-exercises | Scaffolds course exercise folders. | no | Course tooling. |
| misc/setup-pre-commit | Installs a pre-commit stack for TS. | no | TypeScript tooling; a Python equivalent is a one-liner. |
| in-progress/chief-of-staff | Daily planning assistant. | no | Not engineering. |
| in-progress/claude-handoff | Older handoff variant. | no | Superseded by handoff. |
| in-progress/loop-me | Repeats a task on a schedule. | no | Nothing here loops on a schedule; training runs are launched by hand. |
| in-progress/setup-ts-deep-modules | TS module layout setup. | no | TypeScript. |
| in-progress/writing-beats | Prose rhythm notes. | no | Fiction-writing craft; technical-writing and unslop cover prose here. |
| in-progress/writing-fragments | Sentence fragment style notes. | no | Same. |
| in-progress/writing-shape | Essay shape notes. | no | Same. |

### 2b. pstack (54 skills, 3 benny skills, 2 agents)

| Skill | What it does, when it triggers | Verdict | Reason |
|---|---|---|---|
| poteto-mode | Cursor-wide operating mode: model routing table, 23 playbooks, principle index. | no (principles section adopted into `principles`) | Cursor-specific routing; the one reusable part is the principle index. |
| poteto-help | Lists pstack commands. | no | Help for the Cursor plugin. |
| architect | Multi-model architecture debate. | no | Depends on `arena` and model slugs. |
| arena | Runs the same prompt across several models and compares. | no | Multi-model harness feature Claude Code does not have. |
| swarm | Parallel sub-agent task swarm with control UI. | no | Cursor `control-ui`; the Agent tool covers fan-out. |
| interrogate | Adversarial requirements interrogation. | no | Duplicate of grill-me. |
| how | Explains how a subsystem works via explorer and explainer sub-agents. | changed (model) | Onboarding onto jackdaw, SB3, and the wrappers. Agent tool replaces `Task`; jackdaw source path added. |
| why | Finds design rationale across seven data sources with an epistemics framework. | changed (model) | The epistemics framework is the best thing in either repo for an RL project that reports numbers. Cut to the three sources this project has. |
| teach | Explains a thing plainly now, diagram by diagram, via how and why. | changed, as `explain-plainly` (user) | Renamed to avoid the collision with mattpocock's `teach`; RL terms linked to the primer; image generation replaced by SVG or Mermaid. |
| tdd | Short TDD skill with "skip the test when impractical" rule. | no (folded into mattpocock `tdd`) | Same name; the one rule it adds that the other lacks is now a section of the adopted tdd. |
| benchmark-checklist | Seven questions a measured number must answer. | changed (model) | Every `data/runs.csv` row is a benchmark. Examples rewritten for steps/s, paired-seed panels, CIs; macOS tools. |
| blast-radius | What a change breaks beyond the diff, with proof by running code. | changed (model) | Wrapper, reward, mask, and seed changes have exactly the hidden blast paths this skill hunts. |
| bro | "Explain like I'm a bro" rephrase. | no | Duplicate of wait-what. |
| correct | Finds repeated agent mistakes and makes them impossible at the highest level. | changed (user) | The run01 post-mortem is a mistake class waiting to be encoded. Operator becomes the user; rule table in `CLAUDE.md`. |
| create-verification-skill | Builds a per-project skill that verifies work against the running app. | no, revisit later | Worth doing once the live-game (balatrobot) path is in use; too early now. |
| maintain-verification-skill | Keeps that skill current. | no, revisit later | Same. |
| figure-it-out | Autonomous "just solve it" mode. | no | Conflicts with the learn-as-you-go goal. |
| in-your-own-words | Agent restates the request before acting. | as-is (user) | Cheap misunderstanding check before an experiment. |
| ketchup | Catches a session up on what changed. | no | Claude Code's own session continuity and handoff cover it. |
| make-bot-ui | Builds a bot control UI. | no | Cursor control-ui feature. |
| no-comments | Strips code comments. | no | Conflicts with annotated teaching code. |
| recall | Searches agent transcripts for past decisions. | no | Cursor `agent-transcripts` paths; show-me-your-work's audit covers the Claude Code equivalent. |
| reflect | Post-task reflection that edits pstack itself. | no | Edits the plugin; retro covers reflection here. |
| setup-pstack | Installs the plugin. | no | Installer. |
| sharpen | Tightens a prompt or question before sending it. | as-is (user) | Useful for research prompts and sub-agent briefs. |
| show-me-your-work | TSV decision log with transcript audit and independent review. | changed (model) | An experiment campaign needs a trail; log goes to `notes/decisions/`. |
| technical-writing | Diátaxis, Google style, STE, Global English layers. | changed (model) | Primer, notebook, and pages are all documentation. Repo document-to-mode mapping added; PR pointer dropped. |
| typescript-best-practices | TS style. | no | TypeScript. |
| unslop | Removes AI-writing tells. | changed (model; frontmatter only) | Every page and notebook entry benefits; body unchanged. |
| automate-me | Builds a Cursor automation. | no | Cursor automations. |
| principle-attack-the-premise | Test a shared premise after two fixes fail. | changed (bundled) | Two reward tweaks that both stall is the exact case. |
| principle-boundary-discipline | Validate at boundaries, trust inside. | changed (bundled) | `raw_state`, RPC, CLI flags are the boundaries. |
| principle-build-the-lever | Build the tool, not the hand-made result. | changed (bundled) | `evaluate.py` over ad-hoc numbers. |
| principle-encode-lessons-in-structure | Turn repeated instructions into checks. | changed (bundled) | Pairs with `correct`. |
| principle-exhaust-the-design-space | Explore many UI options. | no | UI-focused. |
| principle-experience-first | Product feel first. | no | UI-focused. |
| principle-explain-the-number | Name the limiter before trusting a number. | changed (bundled) | Short form of benchmark-checklist. |
| principle-fix-root-causes | Trace to the first wrong state. | changed (bundled) | General. |
| principle-foundational-thinking | Types and data shapes before logic. | changed (bundled) | Observation and action encodings. |
| principle-guard-the-context-window | Route bulk to sub-agents. | changed (bundled) | 250 KB training logs. |
| principle-laziness-protocol | Smallest change, bias to deletion. | changed (bundled) | General. |
| principle-make-operations-idempotent | Converge under retries. | changed (bundled) | Resume from `ckpt/`; CSV writers. |
| principle-migrate-callers-then-delete-legacy-apis | Delete legacy paths after migrating callers. | no | Would delete the `--raw` path that keeps run01 reproducible. |
| principle-minimize-reader-load | Fewer layers, less hidden state. | changed (bundled) | General. |
| principle-model-the-domain | Encode the domain in structure. | changed (bundled) | Game phases, reward table, action registry. |
| principle-never-block-on-the-human | Proceed without asking. | no | Conflicts with the learning goal; asking before experiment decisions is right here. |
| principle-outcome-oriented-execution | Plan multi-phase migrations by outcome. | no | Too large for this codebase. |
| principle-prove-it-works | Verify against the real artifact. | changed (bundled) | Panel result, not "it runs". |
| principle-redesign-from-first-principles | Integrate as if foundational. | changed (bundled) | General. |
| principle-separate-before-serializing-shared-state | Remove sharing before locking. | changed (bundled) | Parallel envs and seed prefixes. |
| principle-sequence-verifiable-units | Small units each ending in a check. | changed (bundled) | Sweeps of runs. |
| principle-subtract-before-you-add | Remove dead weight first. | changed (bundled) | General. |
| principle-test-behavior-not-implementation | Assert observable behavior. | changed (bundled) | `info` keys, reward, mask. |
| principle-type-system-discipline | Make illegal states unrepresentable. | changed (bundled) | Dataclasses, Enum, Literal in Python. |
| automations/benny/reproduce-and-fix-issues | Bot that reproduces GitHub issues and opens fix PRs. | no | Cursor automation for a public repo with issues. |
| automations/benny/setup-benny | Installs that bot. | no | Same. |
| automations/benny/triage-issue-reports | Bot that triages issue reports. | no | Same. |
| agents/comment-sicko.md | Cursor agent persona for PR comment review. | N/A | Not a skill; Cursor agent definition. |
| agents/poteto-agent.md | Cursor agent persona for poteto-mode. | N/A | Not a skill; Cursor agent definition. |

Totals: 38 + 54 + 3 = 95 skills reviewed, 2 agent files noted. Adopted: 9 as-is, 19 changed as standalone skills (one of which, `principles`, bundles 19 principle leaves and one section of poteto-mode), 1 folded (pstack tdd). Installed folders: 28.

## 3. Skills added and what changed

Every `SKILL.md` has, on the first line after the frontmatter, `Adapted from <repo url> (<path>, MIT, commit <sha>)` followed by either "Copied unchanged." or a "Changes:" sentence. Support files copied unchanged keep their source text; adapted support files carry the same header. The directory also holds `ATTRIBUTION.md` with both MIT licence texts.

### As-is (9)

`grill-me`, `grill-with-docs`, `grilling`, `handoff`, `wait-what`, `writing-for-agents` (with `SKILL-MECHANICS.md`) from mattpocock; `git-guardrails-claude-code` (with `scripts/block-dangerous-git.sh`, not wired into settings) from mattpocock; `in-your-own-words`, `sharpen` from pstack.

### With changes (19 folders)

| Skill (mode) | Source | Changes |
|---|---|---|
| review-diff (model) | mattpocock code-review | Renamed. Spec lookup order: user-given path, then the matching lab-notebook entry (What/Command/Why/Observed/Learn), then the roadmap exit criterion plus the `data/runs.csv` row, then ask. Standards from `CLAUDE.md` (if present), script docstrings, `notes/design_ideas.md`. Fowler smell baseline kept; an RL smell baseline added (library-label trust, idle-action escape, train/eval drift, seed collision, reward leak, unexplained number, number in markup, comparability drift). Sub-reviews via the Agent tool. |
| codebase-design (model) | mattpocock | Python examples (`run_panel(policy, env_factory, ...)`, a pure `step_reward(prev, cur, cfg)`); the project's seams named (`reset/step/action_masks`, `RunWrapper`, jackdaw `DirectAdapter`/`BridgeAdapter`, the `policy(obs, mask)` callable). `DEEPENING.md`, `DESIGN-IT-TWICE.md` unchanged. |
| diagnosing-bugs (model) | mattpocock | Loop steps add fixed-seed replay, greedy-policy trace, metric recomputed from `raw_state`, a 32k-step smoke train, and a `--raw` vs wrapped differential. ADRs at `notes/adr/`; routes perf to benchmark-checklist, regression tests to tdd, missing seams to retro. `scripts/hitl-loop.template.sh` unchanged. |
| domain-modeling (model) | mattpocock | Single bounded context; `GLOSSARY.md` at the root; ADRs in `notes/adr/` created lazily; the project's overloaded terms (round, won, baseline, level) as the worked examples. `ADR-FORMAT.md`, `GLOSSARY-FORMAT.md` adapted the same way. |
| research (model) | mattpocock | Background Agent; checks the three survey docs, `notes/design_ideas.md`, and `notes/research/*` before searching; a source-trust ladder (paper with protocol > repo with eval script > README claim > forum post); report saved to `notes/research/<slug>.md`. |
| retro (user) | mattpocock | AGENTS.md and CODING_STANDARDS.md mapped to `CLAUDE.md` and review-diff's standards; two categories added (pre-training sanity checks, measurement honesty); session logs at `~/.claude/projects/<slug>/*.jsonl`; repeated mistakes routed to `correct`. |
| tdd (model) | mattpocock, plus one section of pstack tdd | pytest under `tests/`, run with `.balatro/bin/python -m pytest -q`; project seams listed; "When a failing test is impractical" from pstack; refactor step points to review-diff, naming to codebase-design. `tests.md`, `mocking.md` rewritten for pytest and the `policy(obs, mask)` seam. |
| wizard (model) | mattpocock | Scoped to Phase 0 manual steps; recorded values go to `notes/phase0_log.md`; the template's secret and variable helpers noted as unused. `template.sh` unchanged. |
| teach (user) | mattpocock | Workspace mapped: mission = `05_recommended_roadmap.md`; reference = `01_rl_primer.md`, `site/rl_primer.html`, `GLOSSARY.md`; resources = `02_`/`03_` docs; lessons = `site/*.html` and notebook Learn blocks, in house style with `data-source` numbers; learning records = `notes/learning_records/NNNN-<slug>.md` (format inlined); preferences = `notes/design_ideas.md`. |
| how (model) | pstack | `Task` replaced by the Agent tool (`Explore` explorers, `general-purpose` explainer, no model pinning); jackdaw's installed source path given. Two reference prompts unchanged. |
| why (model) | pstack | Seven MCP sources cut to three (this repo; upstream jackdaw, balatrobot, sb3-contrib via `gh`; published write-ups); category mapping for the unchanged reference prompts; Preserve/Change/Avoid/Risk step kept. `epistemics.md`, both prompts, `sources/code-archaeology.md` unchanged. |
| explain-plainly (user) | pstack teach | Renamed; model config dropped; RL terms defined on first use and linked to the primer; Mermaid or SVG instead of image generation. |
| benchmark-checklist (model) | pstack | Examples are steps/s, mean blinds, win rate, paired-seed panels with the `evaluate.py` CI; macOS tools (`sysctl`, `top`, `py-spy`); notebook-entry rule in place of the PR-body rule. |
| blast-radius (model) | pstack | `arena` step replaced by a second independent sub-agent; the project's blast paths listed (comparability of `data/runs.csv`, shared env factory, `info` keys, seed pairing, jackdaw action numbering). |
| correct (user) | pstack | Operator is the user; rule table in `CLAUDE.md`; lab-notebook post-mortems as the first source of mistake classes, with the four classes already seen once. |
| show-me-your-work (model) | pstack | Log at `notes/decisions/<campaign>.tsv`; transcript audit uses Claude Code's session directory; cross-model review becomes a reviewer sub-agent; example rows are this project's runs. `log.sh` and the TSV template unchanged. |
| technical-writing (model) | pstack | PR playbook pointer dropped; repo documents mapped onto Diátaxis modes; indentation rule changed to "match the file"; worked example is `--seed-offset`. |
| unslop (model) | pstack | Frontmatter only: description with triggers so other skills can call it. Body unchanged. |
| principles (model) | pstack poteto-mode (Principles section) and 19 `principle-*` leaves | One index skill with the 19 leaves as `references/*.md`; links rewritten to the bundle; each leaf's "when it applies" line kept as a header; the five leaves not adopted and the reason for each listed at the end. |

Invocation modes: user-invoked (`/name`) are explain-plainly, correct, teach, handoff, grill-me, grill-with-docs, wait-what, in-your-own-words, sharpen, retro. All others are model-invoked.

Verification run before writing this report: a `python3 -I` parser confirms every folder has a `SKILL.md` with valid frontmatter, `name` equal to the folder, a description, and the attribution line first in the body (28 of 28); greps find no remaining Cursor tool names, model slugs, `poteto-mode` routing, tracker, AGENTS.md or `.scratch/` conventions outside attribution lines and the unchanged why reference prompts (which the adapted why maps explicitly); every skill-to-skill reference resolves to an installed folder; `git status --short` shows only `.claude/skills/` and this file.

## 4. Further changes to suit this project

None of the adopted skills covers the four workflows the project repeats most. These are the proposals, most useful first. Each is small enough to write from the adopted skills as patterns.

1. **`experiment` skill (model-invoked, with a `/experiment` entry).** Owns the loop that run01 and run02 went through by hand: name the run (`runs/<name>/`), state the hypothesis and the single change from the parent run, launch with `nohup ... > runs_<name>.log`, check the first 50k steps for the sanity signals (`balatro/blinds_beaten` above the random baseline, mean episode length below the truncation cap, `approx_kl` stable), evaluate with the paired panel, append the `data/runs.csv` row, write the notebook entry from a template whose Observed block cites `data-source` fields, and log a `show-me-your-work` row. It should refuse to compare against a parent run whose wrapper, reward table, or `max_steps` differ without saying so in the entry. The sanity thresholds belong in a small `RunSanity` dataclass in `scripts/`, not in prose.
2. **`eval-protocol` skill (model-invoked).** Encodes the paired-seed rule: every agent on a panel uses the same `--seed-offset` and `n_seeds`, greedy and sampled are reported separately, the CI formula and the n go with every number, a 95% CI overlap means "no measurable difference", and training seeds are distinct from panel seeds (the `seed_prefix` in `make_base_env` versus the `100_000` offset). It should also say when to grow the panel (when the CI is wider than the effect you care about) and keep `data/eval_summary.csv` as the only place the numbers land. benchmark-checklist is the general checklist; this is the project's instance of it.
3. **`page-numbers` lint and skill (model-invoked).** A script `scripts/check_page_numbers.py` that parses each `site/*.html` and fails on any text node containing a digit that is not inside an element with `data-source`, inside `<code>`, inside a `<time>`, or on an allow-list (years, section numbers, the step-cost constants explained in the primer). `site/dashboard_index.html` already passes by construction; `site/lab_notebook.html` still carries typed figures ("580 steps/s", "0.17 blinds"), so the main session needs to decide whether the rule is dashboard-only or site-wide before the lint goes red on the notebook. The skill wraps the script and the `data-source`/`data-field`/`data-where` conventions so a page edit knows the contract. Wire it to `correct`'s rule table once `CLAUDE.md` exists.
4. **`read-ppo-log` skill (model-invoked).** Reads a `runs_<name>.log` or a TensorBoard event file through a sub-agent (the file is too large for the main context) and returns the handful of facts that matter: steps/s and its trend, `balatro/blinds_beaten` and `run/ante` at fixed checkpoints, `approx_kl`, `clip_fraction`, `entropy_loss`, `explained_variance`, and whether `rounds_beaten` and `blinds_beaten` disagree (the run01 trap). It should pair each scalar with the one-line interpretation from `01_rl_primer.md` so the user learns what a healthy curve looks like. A `scripts/summarize_run.py` that produces the same table from `runs/<name>/tb/` is the lever the skill should build first.

Smaller follow-ups the adopted skills assume:

- Create `CLAUDE.md` (the `correct` rule table, the commands review-diff and tdd expect, the no-numbers rule) and `GLOSSARY.md` (domain-modeling's format; seed it with round, blind, ante, won, baseline, level, panel, greedy).
- Decide whether to install `git-guardrails-claude-code/scripts/block-dangerous-git.sh` as a PreToolUse hook in `.claude/settings.json`; the script is copied but not wired.
- Revisit pstack's `create-verification-skill` once the balatrobot live-game path is in use; a verification skill that drives the real game is the right tool then and not before.
- A short router skill (writing-for-agents calls this a router) listing when to reach for experiment, eval-protocol, review-diff, diagnosing-bugs, and explain-plainly would replace the routing that `poteto-mode` and `wayfinder` did in their home repos.
