# Score API: owner decisions (9 Nov 2026)

The owner approved every recommendation in `plan.md` ("Go with all the recommended approach"), recorded at about
12:40 SGT. What each answer means for the build:

| # | Question | Answer | Rule taken from it |
|---|---|---|---|
| 1 | Approve the plan | approved as written | build `plan.md` sections 2-10; amendment A1 (section 9) is approved text |
| 2 | Mac install now or at fold-in | at fold-in | Linux only until the coordinator folds Stage 2b in; then rustup 1.98.1 + maturin on the Mac (step 7) |
| 3 | Plain build or PGO | plain first | no `llvm-tools`; PGO only if the measured gap is reported and the owner asks |
| 4 | Where the wheel lives for Stage 6 | (A) an upstream release, with (C) a local file + sha256 until then | no GitHub push except the PR branch; no fork release |
| 5 | Scope | Stage 2 menus only | no `set_area` or shop-board primitive |
| 6 | Python-only half to the coordinator | yes, after Stage 2's council | sent as a suggestion with the same bit-equality gate; not merged by this work |
| 7 | When to file the PR | after the local bit-for-bit proof (plan 4.2) passes | council of two, both agree, then file and `link_pull_request` |

## Owner decisions, 9 Nov about 17:50 SGT ("Yes to both", relayed by the Rust port coordinator)

| # | Question | Answer | Rule taken from it |
|---|---|---|---|
| 8 | Mac install now (replaces answer 2) | approved now | rustup with Rust 1.98.1 (user level, `~/.cargo`) and maturin on the MacBook; control and patched wheels built there into new venvs under `~/jru/venvs`, sha256 recorded, the unpatched Mac build checked against the official macOS wheel's behaviour as on Linux. The heavy checks (gates, speed arms, the checkpoint-driven run07_s1 / run10_s1 rows) move to the Mac; the Linux core-5 rule stays. Mac budget: at most 4 processes, in this thread's own mirror `~/jru/wt_sapi` and its own data folder; never `~/jru/wt`, `~/jru/wt_A`, `~/jru/wt_B`. Seeds 780001-789999 only |
| 9 | Extend the scope to the shop's what-if boards | yes, as a second step, once the first part is proven (gate 4.2 bit-equal plus its council) | plan it first (facts, advisor, plan) and bring the plan to the owner and the coordinator before building; additive (the `from_dict` pad route stays, a capability check selects the new route); its oracle is Stage 3's recorded shop-board, valuation, BoardSequence and lookahead outputs (Stage 3 notes_4567.md, notes_89.md when they exist); the main target is the lookahead teacher (about 3,700 board builds per decision, stage3/facts.md section 8). The first part's upstream PR stays one PR; whether the shop step joins it or goes in a follow-up PR is an owner question in that plan |

## Owner instruction, 9 Nov about 18:10 SGT (relayed by the Rust port coordinator)

The owner's words: "build this same mechanic onto rust so that, we don't have to call the python engine even our own
wrapper at all." It is about the "worst luck" what-if boards.

| # | Instruction | Rule taken from it |
|---|---|---|
| 10 | The what-if computation runs inside Rust; Python only receives the results | The proof in progress is not disturbed: gates 4.1 / 4.2 and the PR council finish as planned. Then the second-step plan (decision 9, the shop boards) adds a **batch call**: given a game and a list of combos, Rust returns every combo's low and high bound fields in one call; the same for the shop boards and the lookahead nodes where the facts allow. Additive (the current routes stay behind a capability check), bit-equal to the Stage 2 / 3 recorded outputs. Planned as facts, advisor, plan, then brought to the owner and the coordinator before building. The plan measures the Python-to-Rust crossings per decision left after each step (today's dict route, the score API route, the batch call) |

## Owner instruction, 9 Nov about 18:20 SGT (relayed by the Rust port coordinator)

The owner's words: "message everything that is using the council method currently to just switch over to the sol 6,1
for the code review and not use opus anymore".

| # | Instruction | Rule taken from it |
|---|---|---|
| 11 | Every council or independent review is one reviewer, GPT-6.1-Sol | T3 `delegate_task`, `providerInstanceId` `codex`, model `gpt-6.1-sol`, reasoningEffort high, serviceTier priority; read-only; a new `delegate_task` with a distinct `clientRequestId` per round, carrying the earlier findings. No Opus 5.5 reviewer (none was queued or started by this thread). Pass: Sol says AGREE with no open objection; at most 3 rounds, then the owner. Every Sol claim is checked against the code before acting. The score API's PR council before filing is Sol only (replaces plan section 8.3's two reviewers). The built-in advisor tool stays; no Fable sub-agents |

## Review rule changed (owner, 9 Nov about 18:20 SGT, relayed by the Rust port coordinator)

Owner's words: "message everything that is using the council method currently to just switch over to the sol 6,1 for
the code review and not use opus anymore".

| Before | From now on |
|---|---|
| Upstream PR council of two (GPT-6.1-Sol and Opus 5.5), both agreeing (plan section 8, step 3) | **One reviewer: GPT-6.1-Sol** through T3 `delegate_task` (`providerInstanceId` `codex`, model `gpt-6.1-sol`, reasoningEffort high, serviceTier priority), read-only; a new `delegate_task` with a distinct `clientRequestId` and the earlier findings each round |
| Pass: both reviewers agree | **Pass: Sol says AGREE with no open objection**; at most 3 rounds, then the owner |
| Opus 5.5 reviewer | **none**; Opus reviews already finished stay on the record |

Unchanged: every Sol claim is checked against the code before it is acted on; the built-in advisor tool is still used;
no Fable sub-agents or threads. The build thread (mcp:9edc5e71) received the same message from the coordinator.

## Owner instruction, 9 Nov about 18:20 SGT (amendment A5, `plan_amendments.md` 81b5af3 on `jackdaw-rust-upgrade`)

The owner's words: "ensure that at the very least match or even better outperform the old python engine ... I moved
over to rust cause of the speed improvement".

| # | Instruction | Rule taken from it |
|---|---|---|
| 12 | Speed is a gate before Stage 6: the Rust port matches or beats 42404f6 on the same machine and method | Main row: training-env steps/s on checkpoint-driven play (run07_s1, run10_s1 drivers, stage2/build/c12/); secondary rows: shop C cost per visit, lookahead cost per decision. This thread, in order: (1) finish the first part's gates undisturbed; (2) measure the main row before and after the API on the Mac and on Linux; (3) profile one checkpoint-driven run07 step end to end, with the share in the engine step, the what-if boards, observation and feature encoding, the wrapper and StateCache, and policy inference; (4) bring the profile with a plan for what to move into Rust next (the batch call of decision 10, the encoding, or other) to the owner and the coordinator. Nothing beyond the first part is built before the owner approves. The plan's own estimate (run07 about 550-650 steps/s against 1,067) says the first part alone will probably not meet the gate |
| 13 | Fewer tests (amendment A6) | The proof stays the A / T / C bit-equal comparisons and the suite; no extra scaffolding |

## Owner answers, 9 Nov about 18:40 SGT (`plan_amendments.md` 8c771cb on `jackdaw-rust-upgrade`)

| # | Answer | Rule taken from it |
|---|---|---|
| 14 | The speed gate (decision 12) does not block Stage 6 | Stage 6 (main switches to Rust) does not wait for it; the gate is a precondition of Stage 7: no retraining starts until checkpoint-driven run07_s1 / run10_s1 steps/s match or beat 42404f6. This thread's measurement and profile work is unchanged and sits on the path to retraining |
| 15 | A8: built for Rust, not copied from Python | Outputs stay bit-equal; where our layer copies a Python-engine pattern (whole-state dicts, edit-and-reload, per-board decode), the target is Rust's native route. The next-step plan uses the Stage 3 builders' lists of kept Python-shaped patterns (stage3/build/notes_4567.md, notes_89.md) together with this thread's profile |

## Owner answers, 10 Nov 2026 (to the build thread's A5 step 4 questions)

| # | Answer | Rule taken from it |
|---|---|---|
| 16 | Option (a): a small Rust call returning the draw pile's rank and suit; and "Don't touch the jackdaw balatro python engine anymore" | Build plan_speed.md step 1 only. No further edits to jackdaw's Python package (`python/jackdaw/**`): the new call is Rust plus its PyO3 binding on `jackdaw._core.Game`, and our `hand_features.deck_features` reads it through `game._g`, keeping the old read as the fallback. Option (c) (native views in the wrapper) and any `_from_json` change are off the table. Steps 2-3 of plan_speed.md wait for a later decision |
| 17 | Linux column: the recommended approach | The Mac column stands for decision 12 now; Linux is measured at fold-in |

## Owner priority change A9, 10 Nov about 00:45 SGT (relayed by the coordinator; `plan_amendments.md` bac8e45 on `jackdaw-rust-upgrade`)

The owner's words: "It's ok for the games to play out a little differently, what's more important is to implement all
of the features and start training on rust. Optimisation and everything else can follow once we are actually
retraining the seeds on rust."

| # | Change | Rule taken from it |
|---|---|---|
| 18 | The speed gate (decisions 12 and 14) is no longer a precondition of training | Speed work is optional. plan_speed.md step 1 goes ahead in parallel because the owner said yes to it (decision 16); steps 2-3 wait |
| 19 | The 42404f6/Rust trajectory splits do not block and are not diagnosed here | The coordinator routes 780004 step 44 into Stage 3 step 10 |
| 20 | Order of this thread's remaining work | The upstream PR (one Sol round), the retraining forecast on the explainer page, then plan_speed.md step 1 |

## Owner decision, 10 Nov 2026: the fully native observation

| # | Decision | Rule taken from it |
|---|---|---|
| 21 | "Ok build out the fully native rust build": our observation features (honest summary, play menus and their what-if boards, run10's discard menu, the 42404f6 layout fixes, and whatever else the training env computes in Python per step) move to Rust, so a step hands Python one finished float buffer, ideally inside a Rust vector env | Its own thread and worktree (branch `rust-native-obs`), under the owner's standing flow: facts, then the advisor, then a plan back to the owner before anything is built. Bit-identical observations to the current route, proved by the oracle. The deck call (plan_speed.md step 1) is parked on jackdaw branch `score-api/deck-call` (b09b3c9) and not built further. A9 still holds: this runs in parallel and blocks neither Stage 3 nor retraining. Seeds: the native thread takes 785001-789999; this build thread keeps 780001-784999 |

## Owner instruction, 10 Nov 2026: build the native observation in parallel, no approval gate

| # | Instruction | Rule taken from it |
|---|---|---|
| 22 | "Try to build using multiple subagents in parallel and see what can be done ... The main idea is to have everything rust native. No need to ask me for approval if there are no blocking questions" | The native thread (`rust-native-obs`) goes facts, advisor plan, build without waiting for the owner, unless a question blocks. It splits the build across parallel Opus 5.5 sub-agents (no Fable), each on its own piece in its own worktree, with an integration step and the bit-equality oracle as the gate. Machine limits stay: Mac at most 4 processes in total across all sub-agents (builds and runs serialized through one queue); no builds or runs on Linux (editing code there is fine). Reviews: GPT-6.1-Sol |

## Owner instruction, 10 Nov 2026: Sol reviews in fast mode

| # | Instruction | Rule taken from it |
|---|---|---|
| 23 | "all sol reviews to run in fast mode" (owner, 10 Nov) | Every GPT-6.1-Sol review uses `serviceTier: priority` (T3's "Fast", 2x speed) with reasoningEffort high; already the case for the PR review round 1 (`sapi-pr-sol-r1`), and sent to the native thread |
