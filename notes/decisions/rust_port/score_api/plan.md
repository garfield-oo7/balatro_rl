# Score API: plan (draft for the owner, 9 Nov 2026, 12:30 SGT)

The plan comes from the built-in advisor tool (Fable), consulted once on `facts.md`. This thread (Opus 5.5) wrote it
up and checked each claim against the source cited in `facts.md`. **Nothing here is built until the owner approves.**

## 1. The idea in one paragraph

Today every "what-if" board is a copy of the game sent from Rust to Python as text, edited, and sent back. 42404f6 never
had to do that: for the bounds it swapped in a stand-in RNG that always rolls the extreme value (`pure_score.py:79-95`).
The plan adds the same stand-in to jackdaw's Rust RNG, plus three small setters for the other edits (The Hook,
Cerulean Bell and the discard menu's hand swap). Each one works on a `clone()`. A board then costs a clone (about
0.02 ms) instead of a decode and a rebuild (about 2.8 ms). Nothing in the game rules changes: with the mode off and the
setters unused, the engine runs exactly as before.

## 2. API design

### 2.1 Rust core

1. **Bound roll mode**, on `Rng` (`up:crates/jackdaw-core/src/rng.rs`):
   - new runtime field `bound: Option<RollBound>` (`Low` / `High`), stored next to `tails` and `primed`;
   - it is not part of the state: it stays out of `PartialEq` and out of the snapshot, so `state_hash` does not see it.
     `Clone` carries it, so the trial clones of a bound board are bound too;
   - `random(key)`: with a bound set, return `1 - 2^-52` (Low) or `0.0` (High) **without calling `seed()`**. No stream
     is created or advanced, as with `_BoundRandom`;
   - `random_range(key, min, max)`: return `min` (Low) or `max` (High) directly;
   - `seed()`, `element_index` and `shuffle` do not change, so card and pack choices still use the real streams;
   - call sites covered with no edit: `card.rs:1004, :1057`, `scoring.rs:602`, `joker/api.rs:147`, `batch_b.rs:116`.
2. **Setters**, in `debug.rs` next to `debug_set`. Each one must give exactly the board that `replace_state` gives for
   the matching dict edit (the Stage 2 route). It does not have to match Lua's own `Blind:disable`; that difference is
   documented:
   - `debug_set_blind_disabled(bool)`: writes the raw `disabled` flag;
   - `debug_clear_forced_selection()`: clears `forced_selection` on every hand card and removes those ids from
     `rt.highlighted`. This is the filter at `lib.rs:166-183`; without it the Bell's refusal stays;
   - `debug_set_hand(sort_ids)`: the hand becomes the given cards in that order, taken from the hand or the deck. The
     deck becomes the old deck minus the taken cards, followed by the old hand cards not taken, in hand order. This is
     Stage 2's formula (`rust_score.py:489-494`). Cards are moved as they are: no flip and no `attach`. A deck card
     lands face up, because the snapshot stores deck cards as `facing: "front"` (probe on `py-rust023`, seed 780001,
     after SelectBlind: 44 of 44 deck cards and 8 of 8 hand cards `front`).
     `rt.highlighted` is filtered as `replace_state` filters it. Then the `perma_debuff` pass and `update_cards()` run,
     as in `from_state` (`game.rs:239-248`). An unknown or repeated id, or a phase other than `selecting_hand`, is an
     error and leaves the game unchanged.

### 2.2 Bindings and Python wrapper

- `_core.Game`: `roll_bound` getter and setter (`None`, `"low"`, `"high"`), `debug_set_blind_disabled`,
  `debug_clear_forced_selection`, `debug_set_hand`.
- `jackdaw/core/game.py`: the same four methods, plus `preview_play(cards, rolls=None)`. `rolls="low"` / `"high"` scores
  the play on a bound clone. This is the user-facing form upstream would document.

### 2.3 Not in scope (the current route stays as the fallback)

Removing face-down cards from the board, the independent (NOPEEK) RNG, and boards in another phase keep the current
`to_dict` + `replace_state` route. Those results are then equal to Stage 2's by construction. Stage 3's shop boards (the
pad route, candidate jokers) are out of scope; a `set_area` primitive for them is a later decision.

## 3. The port's side (`scripts/rust_score.py`)

The new route is chosen per `Scorer` when the wheel has the API (a capability check, `hasattr(Game, "roll_bound")`).
Otherwise, or for a fallback case, the current route runs unchanged.

- base board: `live.clone()`, then the edits **in `Scorer.__init__`'s order** (`rust_score.py:486-501`):
  1. `debug_set_hand(ids)` for the discard swap;
  2. `debug_set(hands=...)` for the legacy view;
  3. `debug_set_blind_disabled(True)` under The Hook;
  4. `debug_clear_forced_selection()` under the Bell, on the resulting hand only.

  On Stage 2's route, a forced card that the swap sends to the deck keeps its flag. Any other order would change
  `state_hash` on those boards;
- high board: the base board with `roll_bound = "high"`; low board: `roll_bound = "low"`. One low board per Scorer is
  enough, because the low edit no longer depends on the combo;
- `_LowPlan`, the stream search and `_check_rolls` are not used on the new route. The checks guarded against two
  things: a stream edit that did not cover every roll, and an "impossible" 1e308 effect firing on a 0.0 roll. The
  bound mode edits no stream and leaves `probabilities_normal` and the odds as they are, so neither can happen. The
  negative controls stay (section 4);
- `adapt`, `is_static_deterministic` and the Tooth flag read the `hand`, `jokers` and `blind` views. Each is a small
  decode, not the 40 kB snapshot. `full=True` still reads the stepped clone's `to_dict`; only the gate tests use it.

**Layer 1 and layer 2.** About half the run07 gain needs no wheel at all: on an honest board with no Hook, Bell or
face-down card the dict is not edited, so the board can be `live.clone()` today (`facts.md` section 2). That part is a
Stage 2 code change for the coordinator, gated the same way. The wheel is needed for random boards, The Hook, the Bell
and the discard menu's swaps. Section 7 gives the two layers separate estimates.

**Where the code lives.** The Python route change is committed on this thread's branch `jackdaw-score-api`, as its own
commits on top of the Stage 2 gate commit (612cb85). The coordinator folds it into `jackdaw-rust-upgrade`; Stage 2b
re-gates Stage 2's and Stage 3's recorded A and T outputs when it lands (section 9).

## 4. Tests

### 4.0 The oracle (first step, before any build)

1. Copy the oracle inputs out of `/tmp/jru/stage2_*` into `~/.cache/jru_score_api/oracle/` with a sha256 manifest. The
   copy is read-only on the source, and a reboot would otherwise delete them.
2. Record the **current route's outputs** on `py-rust023` (official wheel), as JSONL with a hash. Each record is keyed
   by state, combo, view and pass (legacy score; honest low and high; discard low), with every `COMPARED_FIELDS` value,
   `full=True` included. The records cover:
   - the A gates on the 2.1, 2.2 and 2.3 data;
   - the menus and features of the T replays;
   - C's 300 games per config (trajectory hash plus per-step menus).

   This recording is the bit-for-bit oracle. The 42404f6 comparison tests stay as a second check.
3. Recording at 6f77ea2 now is a dry run. The final recording is redone at Stage 2's gate commit, 612cb85
   (Stage 2 passed its council there), and Stage 3's recorded A and T outputs are re-gated at Stage 3's own gate
   commit.

### 4.1 The patched wheel adds capability only

On the patched wheel, with the route forced to the current one:
- the whole port suite, `JRU_P1_STRICT=1 tests/test_rs_*.py`, gives the same pass count as on the official wheel at the
  same commit, with no test changed;
- the oracle recording comes out byte-identical.

The local **unpatched** build must pass the same check first, so that the toolchain itself is proven before the patch
is measured.

### 4.2 The new route reproduces Stage 2

- New route = oracle on every state × combo × view × pass × field;
- T tapes: same trajectory hashes and per-step outputs;
- C's 300 games: same.

The discriminating cases are the 2.3 fixtures with The Wheel, Crimson Heart, the Bell or The Hook (the draw after the
play runs under the bound), the Lucky fixtures at normal 1, 4, 8 and 16, Bull and Bootstraps with Lucky money, Glass,
Misprint and 8 Ball. Any difference stops the work. It is diagnosed and goes to the owner; it is never patched around.

### 4.3 Negative controls (Stage 2's style)

- bound off on the low board: the low bound differs on the chance fixtures;
- Hook left enabled (the Steel-hand fixture): totals drop;
- Bell not cleared: the play is refused;
- `debug_set_hand` with the deck order reversed: a deck reader (Blue Joker) still agrees, and a drawn-card check
  differs. This shows the order is the one written.

### 4.4 Equivalence tests (new; also go upstream)

For each setter, the setter on a clone and `replace_state` of the matching edited snapshot must give the same
`state_hash`, the same highlighted cards and the same `preview_play` on every combo. `rt.highlighted` is not in the
snapshot, so `state_hash` does not check it. It is checked through `bot_view` and by behaviour: a play without the
formerly forced card is accepted on both boards. These run on boards from upstream's
own fixtures, and in the port on the 2.1/2.3 states.

### 4.5 Upstream's own checks

`cargo test`, `uv run pytest`, `cargo fmt --all --check`, `cargo clippy --workspace --all-targets -- -D warnings`,
`ruff check`, `ruff format --check`. The frozen fixtures must not change (`CONTRIBUTING.md`: a fixture change means a
behaviour change). Rust unit tests cover the bound values, no stream advance, the min and max of `random_range`, a
clone carrying the bound, and `state_hash` unchanged by the bound.

## 5. The local wheel and its provenance

- Worktrees in `~/personal_projects/jackdaw-wt/`:
  - `score-api-023`: branch `score-api/v0.2.3` from tag `v0.2.3`, for the local wheel;
  - `score-api-dev`: branch `score-api/dev` from `upstream/dev` 06b1ada, for the PR.

  `~/personal_projects/jackdaw-balatro` itself is not switched, committed to or changed (a `git worktree add` only
  registers the worktree).
- Build on Linux with the toolchain already there: `~/.cargo/bin` on PATH for the build only, `rustup` 1.98.1, maturin
  from the uv cache in a build venv. `taskset` on 2 cores, `CARGO_BUILD_JOBS=2`. Two wheels:
  - an **unpatched** build of `v0.2.3`, used only to prove the toolchain;
  - the patched build.
- Label: the Python distribution version becomes `0.2.3+scoreapi.<commit>` (a PEP 440 local version) in
  `pyproject.toml` only. `Cargo.toml` stays `0.2.3`, so no Rust code or `_build_info()` output changes. `scripts/check_version.py`
  is an upstream CI check and is not run on the local branch. Two checks before 4.1:
  - Confirm that maturin builds with the two versions different. If it refuses, the label goes in the wheel's
    `MANIFEST` only and the version stays `0.2.3`.
  - Grep `tests/` and `scripts/` for readers of jackdaw's version or dist metadata, so that a failure caused only by
    the label is classified before anyone reads it as a regression. Known reader: `tests/golden.py:18-19` reads
    `direct_url.json`'s commit. It is a main-suite helper, not used by `tests/test_rs_*.py`. The step 13 bench labels
    engines from package metadata, which is wanted.
- Stored in `~/.cache/jdrust/wheel023_scoreapi/` with a `MANIFEST` listing:
  - the jackdaw commit and its diff hash;
  - rustc and maturin versions;
  - the build command;
  - the wheel's sha256;
  - the sha256 of the unpatched control wheel.
- Installed into a **new** venv, `~/.cache/jdvenvs/py-rust023-scoreapi` (Python 3.13, numpy 2.5.4, gymnasium 1.4.0 as
  `py-rust023`). `py-rust023`, `py-42404f6` and `.balatro/` are not touched.
- Plain build, not PGO, for the first measurement (owner question 3).
- MacBook: rustup with 1.98.1 and maturin are installed at fold-in time (owner question 2). The Mac wheel is built
  there from the same commit, its sha256 is recorded, and a parity subset is run on it.

## 6. Speed measurement

The official wheel is a PGO build and a local build is not, so a single comparison would mix the patch's effect with
the build's. Four arms, all with `stage2/build/speed13/bench_speed2.py`'s protocol: random legal play,
`default_rng(0)` actions, 20,000 steps, 3 repeats interleaved, median and range, one core
(`taskset -c <k>`, `OMP_NUM_THREADS=1`), reset seeds 780001 and up, each one asserted:

| Arm | Wheel | Route | Shows |
|---|---|---|---|
| 1 | official 0.2.3 | current | the step 13 baseline, re-measured today |
| 2 | local unpatched | current | the PGO or build effect alone (trajectory hash must equal arm 1) |
| 3 | local patched | current | that the patch costs nothing when unused |
| 4 | local patched | new | the gain |

Rows: run07 env, run10 env, legacy scored menu, as in step 13, plus 42404f6 for the ratio. Random play stays in Ante 1
with almost no random boards. A **cost-per-call row** on installed 2.1 golden random-board states (284 states, as in
Follow-up 1) shows the random-board gain. Each row goes through the `benchmark-checklist` skill. The Mac column is
added at fold-in.

## 7. Estimate of the speed-up (an estimate, not a measurement)

Worked from step 13's bench numbers (hand play is 79% of steps, other steps about 1.1 ms) and Follow-up 1's shares, on
Linux random play. A plain local build may run the engine part somewhat slower than the PGO wheel; that is not counted
here.

| Env | Today | Layer 1 (Python only, no wheel) | Layers 1 + 2 (the API) | 42404f6 |
|---|---:|---:|---:|---:|
| run07 | 271 | about 550-600 (the base board is a clone: about 2.6 ms saved of a 4.4 ms hand-play step; the `deck` view stays) | about 550-650 on Ante 1 random play: almost no random boards there, so little more than layer 1 | 1,067 |
| run07, random boards only (cost per decision) | about 22 ms (probe, inflated) | unchanged | about 2-4 ms (one clone and two previews per combo; no reads after the play) | about 0.8 ms |
| run10 | 34.5 | about 50 (one shared live read instead of 12.7; Stage 2's own estimate) | about 120-200 (the 12.7 board rebuilds and 11.7 reads per decision go; about 5-7 ms per hand-play step remains) | 158 |

Trained policies hold more jokers than random play, so they meet more random boards. There layer 2 matters more than
the random-play rows suggest. The measured numbers (section 6) replace this table.

## 8. The upstream pull request and its council

1. Port the commits to `score-api/dev` (expected to apply cleanly; `facts.md` section 5). Add the CHANGELOG
   "Unreleased" line, a short section in the Python API docs for `preview_play(rolls=...)` and the setters, and the
   Rust and Python tests from section 4. No `ACTION_VERSION` bump.
2. Run upstream's full checklist (section 4.5) on Linux.
3. Council: two fresh read-only reviewers in parallel, given the diff, `CONTRIBUTING.md`, this plan and the test output,
   not this thread's conclusions:
   - GPT-6.1-Sol through T3 `delegate_task` (`providerInstanceId` `codex`, reasoningEffort high, serviceTier priority);
   - Claude Opus 5.5 (`claudeAgent`, effort high).

   Each writes to `notes/decisions/advisor/rust_port/score_api_pr_<reviewer>.md`. Filing needs both to agree. Up to
   three rounds; after that the owner decides.
4. Push only `score-api/dev` to the owner's fork (`origin` = garfield-oo7) and open **one** PR against
   `TylerFlar/jackdaw-balatro` `dev`. Then call `link_pull_request`. PR #45 and the Aura work are not touched.
5. The PR goes in only after the local proof (section 4.2) passes, so the PR text can cite a real use with
   bit-equality evidence.

## 9. Plan amendment (text proposed for `jackdaw_rust_upgrade_plan.md`)

> **Amendment A1 (score API), proposed 9 Nov 2026, approved by the owner on <date>.** Section 10 says speed is not part
> of "done". Stage 2 measured the honest-menu recipes at 0.19-0.25x of 42404f6 (`stage2.md` decision 16). This
> amendment adds an optimisation step, **Stage 2b**. Stage 2b re-gates Stage 2's and Stage 3's recorded A and T outputs
> when it lands. It blocks neither stage: Stage 3 builds on the current `rust_score` route (`stage3.md` decision 2).
>
> - **What changes.** `rust_score.Scorer` builds its boards on `clone()` with a patched jackdaw wheel's bound roll mode
>   and setters (`score_api/plan.md` section 2). The current route stays for the cases the setters do not cover, and
>   whenever the API is absent.
> - **Gate.** Bit-equality, on the new route, to the outputs recorded on the current route: Stage 2's at its gate commit
>   612cb85 (the A gates 2.1/2.2/2.3, the T replays and C, every compared field) and Stage 3's recorded A and T outputs,
>   taken at Stage 3's own gate commit. Plus:
>   - the whole port suite unchanged on the patched wheel with the old route;
>   - the same suite with the new route;
>   - both reviewers.
>
>   Any difference is an owner question.
> - **Provenance (amends section 8).** Until an upstream release contains the API, the engine is a local build labelled
>   `jackdaw 0.2.3+scoreapi.<commit>`. Its source commit, toolchain and sha256 are in
>   `~/.cache/jdrust/wheel023_scoreapi/MANIFEST`, and it is built on each machine from the same commit. Section 8's
>   hashed-URL pin cannot hold a local wheel. Until activation (Stage 6), the port's venvs install the wheel by file path
>   and sha256. Stage 6 activates either an upstream release that contains the API, re-checked by the same gate, or a
>   hosting route the owner approves separately. Every manifest records the label; data and checkpoints from the local
>   build carry it.
> - **Speed** stays outside "done". The measured table (four arms, `score_api/plan.md` section 6) is reported with the
>   Stage 2b gate.

## 10. Order of work after approval, and its cost

| Step | What | Box |
|---|---|---|
| 1 | Oracle copy and recording on `py-rust023` (dry run at 6f77ea2) | 2 Linux cores, about 1 h |
| 2 | Worktrees; unpatched build; toolchain proof (4.1 on the unpatched wheel, arm 2's trajectory hash) | 2 cores |
| 3 | Rust changes, Rust tests, bindings, wrapper; patched build; 4.1 | 2 cores |
| 4 | Python route on `jackdaw-score-api`; 4.2-4.4 | 2 cores |
| 5 | Speed, four arms | 1 core at a time |
| 6 | PR branch, upstream checks, council, filing, link | 2 cores |
| 7 | At fold-in: Mac install, Mac wheel, Mac parity subset and speed column | Mac, up to 6 processes |

The agent time is about 1-2 days. The largest unknown is step 4: if a setter does not reproduce `replace_state`
exactly, that case moves to the fallback route and goes to the owner as a finding. Steps 1-6 need no install. Step 7
needs the Mac install.

**Who builds it.** After the owner approves, a new build thread is started from this plan (the owner's standing
orchestration rule). It gets its own worktree, and its run thread watches the speed arms. This facts-and-plan thread
builds nothing.

## Addendum 1 (9 Nov 2026, 13:30 SGT): checkpoint-driven speed rows and the retraining forecast

From the Stage 2 council (Opus round 1, R2, `notes/decisions/advisor/rust_port/stage2_opus.md`), forwarded by the
coordinator. It adds to section 6 and changes nothing else.

**Why.** Step 13 measured random Ante 1 play, which met 2 random boards in 3,942 decisions. On Rust a random board costs
13.3 ms against 0.76 ms on 42404f6, so random-play rows understate both today's cost and the API's gain.

1. **Checkpoint-driven rows**, before and after the API (`score_api/build/bench_driver.py`):
   - drivers run07_s1 and run10_s1 (`runs/run07_s1/final.zip` sha256 `252968ae...`, `runs/run10_s1/final.zip`
     `668c6fcb...`; read from the oracle copy, equal bytes), `MaskablePPO.load(..., device="cpu")` and
     `predict(deterministic=True)` only: inference, not training;
   - arms 1 and 4 at least, 2 and 3 if they fit;
   - steps/s, and the cost per decision split into deterministic and random boards, with their counts;
   - reset seeds from 780001-789999, each asserted;
   - each driver must give the same trajectory hash on every arm; a difference is a finding, not noise;
   - Linux now, one process at a time on core 5 (the coordinator's CPU limit); the Mac column at fold-in, with no Mac
     install before the owner's OK.
2. **Retraining forecast on the owner explainer page** (`notes/decisions/rust_port/stage2/explainer/index.html`): Stage 7
   at today's measured speed and with the API, from the checkpoint-driven numbers, against the plan's 30-40 h (scope B)
   and 80-120 h (scope A) (`jackdaw_rust_upgrade_plan.md:164`). The arithmetic is shown (steps per recipe, the env's
   share of wall time, 6 workers) and both figures are labelled estimates. Edited on this branch only, through the
   `technical-writing` and `unslop` skills, not republished from here; the coordinator merges it.

## Addendum 2 (9 Nov 2026, coordinator): Stage 2 passed; Stage 3 does not wait

Stage 2 passed its council (`stage2.md` header, 612cb85 on `jackdaw-rust-upgrade`). Stage 3 builds on the current
`rust_score` route and does not wait for the API (`stage3.md` decision 2). So:
- Stage 2b re-gates Stage 2's and Stage 3's recorded A and T outputs when it lands (wording changed in sections 3, 4.0
  and 9). The fold-in gate adds Stage 3's A and T records, taken at Stage 3's gate commit, on the new route.
- The final oracle recording is at 612cb85, with the route commits moved onto it.
- The API stays additive: the old route stays, `api_available()` and `BALATRO_SCORE_ROUTE` choose the new one.
- Seeds: Stage 3 holds 790001-799999. This thread stays in 780001-789999, and its seed checks reject 790001-799999 as
  well as the panel and the pilot.
