# Plan: move balatro_rl from jackdaw 0.2.3 to 1.3.0 before the No-AO baseline trains

16 Dec 2026, written about 22:00 SGT. Nothing is built, rebuilt or launched. This plan is for the owner and for the
builder. It applies the owner's rows of 16 Dec in `notes/decisions/v3/decisions.md`: the evaluation route (`:55`),
the upgrade (`:56`), 30M steps (`:52`) and rule (d) (`:58`). Facts come from `facts.md` beside this plan (cited as
`facts:LINE`). Two new measurements, the boss-round probe and the exposure and night-cost count, are cited as
"boss probe" and "exposure count". Their scripts and outputs are only in the session scratchpad (see "Evidence and
limits" at the end), so copy them beside this plan before the scratchpad is cleared.

**Owner, 17 Dec about 03:05 SGT: Rust lane only, no Python cross-check.** "we are retiring the Python engine, and we're
not even going to use it for cross referencing the evaluation results, and we're going to rely only on the rust
engine." The Python lane (official wheel plus our Python wrappers) is not upgraded and scores nothing new, the
No-AO baseline included. The game-for-game check is dropped. Upgrade work starts only when the owner says so.
Sections and units below that upgrade or use the Python lane are superseded; rewrite them when work starts.

## Build order, Rust lane only (current, 17 Dec)

The owner's go came at about 10:20 SGT on 17 Dec, after the L and S tests finished. This list replaces section 9.

**Status, 17 Dec about 12:00 SGT: checkpoint 1 (units 0 to 5) done**, reviewed by Neon and Astra 6.3 with no
blockers (`notes/decisions/advisor/upgrade130_cp1_{neon,astra}.md`). Commits da28e623 (unit 0), ab384f1d (unit 2),
074ff32e (units 3-4), c2b89b54 (unit 5: pytest 907 passed, 0 failed; cargo 18 of 18). Left from units 4-5 for after
unit 6: the digest re-pin in `tests/closed_round_digest.py` and G7. Review findings carried into unit 6: the panel
cache identity must name the route, module sha256, jackdaw commit and the joker-order check (Astra); `v3_eval` must
refuse a manifest with no digest (Astra); `BlindRecorder` reads `view("last_score")` (Neon); never regenerate
`E_inject.json` on 1.3.0. Into unit 8: the native manifest has no `official` key, so the smoke checks
`jackdaw_source_commit`, `v2_digest`, the module sha256 and a clean `native/` instead (Neon).
The Python lane is retired (owner, 03:05 SGT): G3, G6, the Aura guard in `compat_env.py` and the score-route work
in the evaluation workers are dropped. G1, G2 (native lane), G4, G5 and G7 stay. Builds and tests run in the day;
the smoke, training and evaluation need the night window and the owner's approval.

| Unit | Work | Check at the end |
|---|---|---|
| 0 | G1 references on 0.2.3, on this head, in `py-v3co`, before any rebuild | Done 17 Dec: golden 2,361 records, sha256 2246e65b, identical to the base; lossless dump `archive/upstream_jackdaw/g1/lossless_023.jsonl.gz` (sha256 236e874e); `base_fixtures` 0 differences outside the excluded columns, `O_fixtures` 0 of 866,680 values; `cargo test --release` 18 of 18 binaries pass; Python tests in `g1/pytest_023.log`. Files in `g1/` |
| 1 | Create `py-j130` (section 2) with the 1.3.0 wheel from `.venvs/wheels/` | wheel sha256 8c0598e5; `import balatro_wrappers` works (the trainer imports `jackdaw.env.*` at `balatro_wrappers.py:63,74-75`, so the wheel stays installed as a library even though no game is played through it) |
| 2 | Native lane: move `native/third_party/jackdaw` aside to `native/third_party/jackdaw-cb107f4` (nothing deleted; its removal goes to the owner as a path list); clone v1.3.0 from `archive/upstream_jackdaw/jackdaw_v1.3.0_8a26e59a.bundle`; `fetch_jackdaw.sh` SHA; `JACKDAW_SHA`; the two one-line fixes; `Cargo.lock`; build into `py-j130` | `cargo check --all-targets` with both feature sets; `cargo test --release` against unit 0 (expected red: `base_fixtures`, `O_fixtures`, from the v1 encoder); E_inject 8 of 8; module sha256 recorded. From here `py-v3co` loads the 1.3.0 module and is not used again |
| 3 | Python code the Rust lane still runs: `_view` to `view` at the sites on the trainer, scoring and recorder paths (`rust_score.py:609-628`, `public_view.py:165`, `blind_recorder.py:118`); `OFFICIAL_WHEELS` gains 1.3.0; `requirements-rust.txt` | the unit 5 tests pass on 1.3.0 |
| 4 | G2 on the native lane: golden and lossless dump on 1.3.0, every difference explained in `repin.md`. Python-route records in the golden script are informational only | only the expected v1 columns and the v3 boss-round inputs differ |
| 5 | G4 re-pin, G5 tests, G7 identity. Tests that compare against the Python lane (lockstep parity) skip with a reason naming the 17 Dec decision; no test file is deleted without a path list | all listed tests pass or skip with a reason |
| 6 | The scoring adapter: `v3_eval` plays on the native route, and the same recorders read the native game through the adapter. Then the joker-order check, on the native route. **Both land before the baseline trains**: the code digest hashes every native `.rs` file and 12 Python files (`public_view.py:617-640`), and `v3_eval` refuses a model whose digest differs (`v3_eval.py:294-301`), so a later change to any of them would lock out the baseline's models | unit tests for the adapter (recorder rows against the native game's own state: blinds beaten, hands, game end) and for the joker-order check (on/off gives identical games; the shortcut equals the full search up to 6 jokers) |
| 7 | Checklist leftovers (section 4): tests and scripts that assert 0.2.3, data folders, results page | Done 17 Dec (2523f31f): each item ticked with its commit; the run-root item waits for the smoke |
| 8 | The baseline's job copy, venv and launch scripts (section 7, scoring on the native route); one fresh blocker-only review | Scripts, draft pre-registration and dry run done 17 Dec (`notes/decisions/v3/noao_baseline/`); `prelaunch_check.sh` passes on this worktree. The job copy and `py-v3noao` wait for the push (`make_job_copy.md`); the review is checkpoint 3 |
| 9 | **Smoke (owner's approval, night)**: short training and a panel on about 10 non-panel deals | manifest shows `runs/jackdaw_1.3.0`, the new digest, `JACKDAW_SHA` 8a26e59a; the panel runs end to end on the adapter |
| 10 | **Train the No-AO baseline to 30M (owner's approval each night)**; 2 nights | 3 finals verified in `artifacts.jsonl` |
| 11 | **Evaluate on the native route (owner's approval)**: V3_DEV, 1,000 deals per copy, arm V3, joker-order check on | panel validity; `ao_check` shows no AO; this is the baseline's result |
| 12 | The 10-minute speed trial (owner's approval) before deciding on pairs (decision 3) | steps/s per copy with 6 copies, memory |

## Decision needed

Owner, 17 Dec about 00:30 SGT: items 1 to 4 accepted as recommended. Item 5 waits until the L and S analysis is
finished; units 0, 1 and 3 can go ahead before it, unit 2 cannot (`decisions.md`, row "Upgrade plan and open
card-order points").

1. **Upgrade order.** Move both lanes to 1.3.0. Train the No-AO baseline on 1.3.0. Score it on both lanes game for
   game. Then retire the Python lane for new versions. Options: (a) both lanes first, or (b) the native lane only,
   with the Python lane left on 0.2.3. Recommended: (a).
2. **Inputs in Wheel, House, Mark and Fish rounds.** 1.3.0 changes two groups of v3 inputs there. Options: (a) accept
   1.3.0's values and report the disabled-boss case upstream, or (b) restore 0.2.3's values in our own code.
   Recommended: (a).
3. **Two versions side by side.** Options: (a) pair versions only if the 10-minute speed trial shows at least
   495 steps/s per copy with 6 copies, and memory fits; otherwise run them one at a time, (b) always pair them, as
   decided on 16 Dec, or (c) always run them one at a time. Recommended: (a).
4. **Equal steps or equal games.** Sub-steps count toward the 30M budget. Options: (a) 30M steps for every version,
   so versions with many sub-steps play fewer games, or (b) the same number of games as the baseline, which costs
   more nights. Recommended: (a).
5. **Replace the 0.2.3 engine source in this worktree.** `native/third_party/jackdaw` is a git-ignored clone at
   cb107f4. The upgrade replaces it with v1.3.0. This removes files, so it needs your approval of the path list in
   unit 2. Options: yes, or build in a separate job copy instead. Recommended: yes. The old clone can be remade from
   `archive/jru/native_obs/jd_cb107f4.bundle`.

The score route of the Python lane is not on this list. The plan chooses the "dict" route, set in code in every
evaluation worker process and recorded per job (section 4, unit 3). The dict route has never run on the 1.3.0 wheel,
so G5 and the G1, G2 and G6 records test it there before the baseline is scored.

## Reasons for the recommendations

**1. Both lanes first.** The adapter check compares two ways of playing the same games. If the two lanes ran
different engines, they would also differ wherever the engine changed:
- on #84 slices (facts:39-48),
- on Aura, if a guard were missed (facts:62),
- in the four boss rounds (boss probe).

Differences caused by the adapter itself would then be hard to tell apart from those (facts:150, Option 3 risk).
With both lanes on 1.3.0, any difference left is the adapter's or a lane bug. There is a second gain. Both lanes then
run the public v1.3.0 source with no local patch, because upstream shipped our score API in 0.2.4 (facts:31, 74). The
baseline's first result comes from the Python lane, which works today. So if the adapter check fails, the baseline
result is not lost.

**2. Accept 1.3.0's boss-round inputs.**
- The baseline and every version train from scratch on 1.3.0, so none of them has learned the old values.
- The exposure is small. The exposure count estimates about 200 to 350 affected decisions in A2's record, out of
  about 398,000. The estimate rests on assumed face-down shares. The upper bound is 3,036 decisions.
- Restoring the old values means new Rust code in our observation layer, plus a twin in Python, for that small effect.
- One case may be an upstream bug. Under a boss disabled by Chicot, 1.3.0 blanks the discard histogram even when no
  card is face down. Reporting it upstream serves goal 3.

**3. Pair only if it pays.** Six copies side by side have never been measured on the Mac. Pairing saves nights only
at 495 steps/s per copy or more (2,970 steps/s in total). The 3-copy total is about 2,070 to 2,260 steps/s. Memory
would be about 20.5 to 23.4 GB on a 24 GB Mac (exposure count, part 2). The speed trial in the build plan
(`build_plan.md:381-382`) settles both questions.

**4. Equal steps.** You chose "30M since that is what we did" (`decisions.md:52`). The build plan's readout already
reports games played per 30M steps (`build_plan.md:357-358`). Equal games would raise a version's nights by its
steps-per-game ratio. For Hand moves that ratio could reach 2 at one move per decision (exposure count, part 2).

**5. Replace the clone here.** The orchestrator's brief builds the crate editable from this worktree.
`fetch_jackdaw.sh` refuses a clone at another commit and asks for it to be removed (`native/fetch_jackdaw.sh:15-20`).

## Words used

- **Lane**: one complete path from engine to agent; facts.md calls it a route. The **native lane** is our Rust crate,
  used for training. The **Python lane** is the official jackdaw wheel plus our Python wrappers, used for evaluation
  today (facts:12).
- **Engine**: jackdaw's game rules, written in Rust (facts:8).
- **Wheel**: a packaged Python install file. The official jackdaw wheel holds the compiled engine.
- **venv**: a separate Python install with its own packages, under `.venvs/`. In this worktree `.venvs` is a symlink
  to `~/personal_projects/balatro_rl/.venvs`.
- **Editable install**: the venv loads our module from the source folder, so a rebuild changes what every venv that
  points there loads.
- **Pin**: a fixed version, hash or expected value written in code or a test.
- **Golden record**: a recorded replay of fixed deals in which every step's outputs are hashed
  (`notes/decisions/v3/v31/golden_v123.py`). The base is 2,361 records, sha256 2246e65b
  (`notes/decisions/v3/v31/launch_log.tsv:5,9`).
- **Digest**: a hash of our observation code, stored in each model's manifest. The evaluator refuses a model whose
  digest differs from the checkout's (facts:13; `scripts/v3_eval.py:294-301`).
- **Game for game**: the same model plays the same deals greedily on both lanes. The recorded games are then compared
  row by row.

## 1. Order of the work, and why

1. The L and S tests finish tonight on 0.2.3, in `jobs/v31/run` with `py-v31run`. Nothing in this plan touches them
   (`decisions.md:56`).
2. Record the 0.2.3 references on this worktree's head with `py-v3co`, before any rebuild (unit 0).
3. Upgrade both lanes to 1.3.0 together:
   - native: the two one-line Rust fixes (facts:72-73);
   - Python: the 7 `_view` call sites (facts:83), the Aura guard in `compat_env.py` (facts:86), and the score route
     set in code (facts:85).
4. Pass the gates in section 3.
5. Train the No-AO baseline on 1.3.0 (2 nights, with your approval).
6. Score the baseline on the Python lane, as A2 was scored. That is its result.
7. Score it again on the native lane through the adapter. Compare the two game for game.
8. Once the check passes, retire the Python lane for new versions. The card-order versions are then built and scored
   on the native lane only.

Why both lanes move together: see reason 1 above.

## 2. Environment

**New venv: `.venvs/py-j130`.** It is the build-and-test venv for this worktree. Build it with the recipe the v3 jobs
used (`notes/decisions/v3/night1_plan.md:16`; `ablation_a2/brief.md:46-47`):
1. `uv venv .venvs/py-j130 --python 3.13`.
2. Install the packages of `requirements-rust.txt` except jackdaw, plus `maturin==1.16.0`.
3. Install the official 1.3.0 wheel by sha256:
   - file: `jackdaw-1.3.0-cp312-abi3-macosx_11_0_arm64.whl`;
   - sha256: `8c0598e549dbee37f31d2147766fd49477d9bb070279ed052d84d6e5458f4b3e` (facts:84; checked again on the
     scratch copy tonight);
   - durable source: the v1.3.0 release on `github.com/TylerFlar/jackdaw-balatro`, written in
     `requirements-rust.txt` with a `#sha256=` fragment, as lines 10-11 do for 0.2.3. Keep a copy in `.venvs/wheels/`.
     The scratch copy is not durable.
4. Build our crate editable from this worktree into `py-j130`:
   `cd native && VIRTUAL_ENV=$H PATH=$H/bin:$HOME/.cargo/bin:/opt/homebrew/bin:$PATH maturin develop --release --uv`,
   with `H` = `.venvs/py-j130`. Record the sha256 of `_native.abi3.so`.

**Never touch:**
- `py-v31run`: it runs tonight's L and S tests. Its module is in `jobs/v31/run`.
- `py-v3co`: this worktree's 0.2.3 build.
- `py-v3a2`, `py-v3` and the job copies under `jobs/`.

**Consequence for `py-v3co`.** Its `balatro_native.pth` points at this worktree's `native/python`, and
`maturin develop` writes `_native.abi3.so` there (`native/pyproject.toml`, `python-source = "python"`). After unit 2,
`py-v3co` loads the 1.3.0 module beside the 0.2.3 wheel, even though nothing in the venv folder changed. From then on
`py-v3co` is not a 0.2.3 build. Do not use it for tests. This is why unit 0 records every 0.2.3 reference first.

**Baseline job copy.** Training runs from a job copy with its own venv, as A2 did: `jobs/v3a2/run` with `py-v3a2`
(`ablation_a2/launch_log.tsv:4`). Proposed names: `jobs/v3noao/run` with `.venvs/py-v3noao`, built from the pushed
upgrade commit by the same recipe.

## 3. Gates

The old gate was "golden record unchanged". It cannot hold across an engine change. These gates replace it.

**Score route in every gate.** Run every golden record, lossless dump and smoke in G1, G2, G3 and G6, on both
engines, with `BALATRO_SCORE_ROUTE=dict` exported, and write the route into each output's header. Under "auto" the
route is dict on 0.2.3 and API on 1.3.0 (facts:85), so an old-against-new comparison would cross a change of route as
well as a change of engine. With the route fixed, G2 compares engines only, and the dict route, the one the
baseline's result uses, runs on 1.3.0 before unit 9. Until then it has run on 0.2.3 only: facts:85's 1.3.0 run was
in "auto" (`upgrade_facts/vfy_route_130.txt`). The environment variable reaches spawned children; `set_route` does not.

**G1. 0.2.3 references, before the rebuild** (unit 0, on this head with `py-v3co`):
- `golden_v123.py ROOT OUT v1,v2,v3`. Compare it with the base 2246e65b. If it differs, explain why before going on.
  That would be a change on this branch, not the upgrade.
- A lossless dump of the same games: a scratch copy of `golden_v123.py` that writes every key's full values instead
  of hashes. The golden record stores only hashes (`golden_v123.py:26-27, 52-55`), so without this dump a difference
  can be found but not explained.
- The `base_fixtures` and `O_fixtures` outputs (0 differences at cb107f4, facts:64).
- The Python-lane smoke of 300 scripted games, as in facts:84. The earlier outputs are in the scratchpad only.

**G2. Golden record, old against new, with every difference explained.** Rerun the golden record and the lossless
dump on 1.3.0 in `py-j130`. These causes are expected:
- **v1**, both lanes: the encoder columns from facts:64. These are hand column 11, `global[159:211]`,
  `global[230:232]`, some Stone-card columns and `global[227:229]`.
- **v2**: not measured. Explain any difference.
- **v3**, native lane: only `global[159:211]` and `global[230:232]`, only in Wheel, House, Mark and Fish rounds:
  - with a live boss: after a play, before any discard, with no face-down hand card;
  - under a boss disabled by Chicot: every step after a play or a discard;
  - and the observation at game over.

  No other key should change. State hash, reward, mask and info should also stay the same (boss probe: 0 such
  differences on 493,364 lines).
- **v3**, Python lane: not measured. The boss probe was a Rust probe.
- A #84 slice before the first hand, if a golden game has one. This is unlikely in these short games.

Any other difference stops the upgrade until it is explained.

**G3. Forced-boss lockstep of both lanes, on 1.3.0.** This is a new check, added because the boss probe covered the
native lane only:
- Both lanes play the same games step by step, using `debug_force_boss` for Wheel, House, Mark and Fish.
- Each boss is played live and disabled by Chicot, with the three scripts the probe used.
- Every v3 key must match between the lanes.

This finds a lane mismatch before the baseline trains, not after two nights. Example: the Python twin of `hidden_mode`
might blank the histogram differently from `public.rs:649-659`.

**G4. Re-pin**, each with a written reason in `repin.md` beside this plan:
- **The golden record on 1.3.0.** Record its sha256 and counts. It becomes the flag-off base for the card-order
  versions (`build_plan.md:367-368`).
- **`base_fixtures` and `O_fixtures`**
  (`native/crates/balatro_native/tests/{base_fixtures,O_fixtures}.rs`). They stay red after the fixes: 7,932 and
  1,624 differences, all from the v1 encoder (facts:64, 78). Never overwrite the recorded fixture files in the
  archive. Either exclude the changed columns, with each exclusion explained, or record new fixtures into a new
  folder.
- **The digest test** (`tests/closed_round_digest.py`). Add the 1.3.0 change as a new approved transition, the way
  the earlier ones were added (its docstring).

**G5. Tests on the new build**, in `py-j130`:
- `cargo test` for the crate, all targets. Expect all 8 E_inject cases to pass (facts:62).
- The Python test files that import `balatro_native`. Nobody has run them on 1.3.0 (facts:98). Generate the list with
  `grep -l -E "^\s*(import|from) balatro_native|importorskip\(.balatro_native" tests/*.py`. facts.md counts 31; this
  grep lists 36 on today's head. Run the grep's list, not a number.
- The score-route tests, which the grep misses because they import `jackdaw` and `rust_score`, not
  `balatro_native`: `tests/test_rs_score_api.py` (dict against API bit for bit on Glass, The Wheel, the Bell and
  Lucky boards), `test_rs_score_bounds.py`, `test_rs_score_compat.py` and `test_native_C_dict_route.py`. Each one
  forces the dict route, and `test_rs_score_api.py` has never run on an official wheel: it skips without the score
  API, which the 0.2.3 wheel lacks. 1.3.0's jackdaw-py changed `replace_state` (#47, facts:31), which the dict route
  calls (`rust_score.py:233-237, :658`). They need fixture folders from environment variables and skip without them.
  Point the variables at the archive copies, read only:
  - `JRU_S2DATA=~/personal_projects/balatro_rl/archive/step4_unique/tmpdata/stage2_testdata` (needs `fixtures/` and
    `golden/honest/`);
  - `JRU_S54DATA=~/personal_projects/balatro_rl/archive/step4_unique/tmpdata/stage2_54` (needs
    `fixtures54.jsonl.gz`);
  - `NOBS_FX_DIR=~/personal_projects/balatro_rl/archive/jru/native_obs/data/fx1`.

  The first two are the archived `/tmp/jru` copies, the tests' default paths; `fx1` is the `~/jru/native_obs` copy
  that `test_native_C_dict_route.py:9` names. Other copies exist under `archive/`; if a test fails on one, check the
  copy against the disk manifests before blaming the upgrade. Run with `-rs` and treat any skip in these four files as a failure.
- The minimum tests (`notes/minimum_tests.md`, items 1, 5 and 6 now; items 2 to 4 at the smoke and the panel).
- The No-AO baseline's test files: `tests/test_ao_rule.py`, `test_v3_ao1.py`, `test_v3_eval.py`,
  `test_v3_integration.py`, `test_shop26c_eval.py`, `test_v3_trainer.py`.
- `test_native_E_inject` failed on A2's base because the 0.2.3 official wheel has no `debug_set_hand`
  (`notes/decisions/v3/v31/launch_log.tsv:5`). The 1.3.0 wheel has it (facts:74). Report whether it now passes.

**G6. Python-lane smoke.** The 300 scripted games give the same observations, masks, rewards and info as the G1
record. This time it runs with the real rename and the Aura guard, not the scratch shim (facts:84). Both the G1
record and this run use `BALATRO_SCORE_ROUTE=dict`, and the output header shows the route.

**G7. Engine identity (proposed).** The digest does not hash `native/third_party` (facts:115). A later upgrade that
edits none of our files would pass the digest check unnoticed. Add two checks:
- `v3_eval` refuses a model whose manifest `engine.jackdaw_source_commit` (`train_ppo_baseline.py:934`) is not the
  installed module's `JACKDAW_SHA`.
- A test asserts that `JACKDAW_SHA` equals `git -C native/third_party/jackdaw rev-parse HEAD`. The constant is typed
  by hand (facts:92).

## 4. Checklist: pins, tests, scripts and data folders

From facts:92-97, plus items found while writing this plan. Each item is marked:
- **change**: the value moves to 1.3.0;
- **add**: 1.3.0 is added beside 0.2.3;
- **closed**: it guards a closed 0.2.3 round. Keep the guard. A test of it skips on 1.3.0 with a reason that names
  the version.

Native lane:
- [x] (ab384f1d) change: `native/fetch_jackdaw.sh:10`. Use the commit `8a26e59a9675eb4bb63a3ae94ca9cf43f1e6e975`, not the tag.
  The tag object is `4712615b`, and the script compares `rev-parse HEAD`. Update the comment at lines 2-3. Source:
  a clone of `github.com/TylerFlar/jackdaw-balatro`, kept as a bundle in `archive/`.
- [x] (ab384f1d) change: `native/crates/balatro_native/src/py.rs:573` `JACKDAW_SHA`.
- [x] (ab384f1d) change: `native/crates/balatro_native/src/engine.rs:109`, `..Default::default()`
  (`fix_engine_scoretrace.diff`).
- [x] (ab384f1d) change: `native/crates/balatro_native/src/table.rs:217`, Aura before "needs a target" (`fix_table_aura.diff`).
- [x] (ab384f1d) change: `native/Cargo.lock`. Regenerated by cargo: jackdaw crates 0.2.3 to 1.3.0 and one new dependency
  line (scratch build).
- [x] (ab384f1d) change: the comments in `native/crates/balatro_native/Cargo.toml:15`, the `native/pyproject.toml`
  description, and `train_ppo_baseline.py:923-925`.

Python lane:
- [x] (074ff32e) change: `Game._view` to `Game.view` in `scripts/rust_score.py:609,621,624,627,628`, `scripts/public_view.py:165`
  and `scripts/blind_recorder.py:118` (facts:83). The 0.2.3 wheel lacks `view`. Old results are re-checked on old
  checkouts, so no compatibility shim is needed.
- [x] superseded (Rust lane only, owner 17 Dec 03:05): `compat_env.py` is unchanged; its Python-lane Aura cases skip on 1.3.0 with that reason (c2b89b54). Was: change: `scripts/compat_env.py:347`. Check Aura before `if needs:`, so the `AURA_EXPAND` branch keeps listing
  editionless cards only (facts:62, 86). Test it with an editioned card in hand.
- [x] superseded (Rust lane only): `v3_eval` scores on the native route only (055dce29), so no worker runs `rust_score`'s route. Was: add: the score route set in code, in every worker process. Why:
  - On 1.3.0, "auto" moves to the API route by itself (`rust_score.py:88`, facts:85).
  - The API route was shown equal to "dict" on early-game boards only.
  - "dict" is the route every earlier evaluation used. It is also the independent check against the native lane's
    score API, which the lockstep tests already hold.
  - An environment override is recorded in no identity (`rust_shop_panel.py:1009-1011`).

  How. A call to `set_route` in the parent alone does nothing for the games. The route is a module global read from
  `BALATRO_SCORE_ROUTE` at import (`rust_score.py:88`), and `set_route` (`:117-125`) changes it only in the calling
  process. `v3_eval.play` plays the games in a `ProcessPoolExecutor` whose only initializer is `cap_torch_threads`
  (`v3_eval.py:344-363`). The start method on this Mac is spawn (py-v3co, Python 3.13.14, checked 16 Dec). So each
  worker re-imports `rust_score` and gets "auto", which is the API route on 1.3.0. Nothing in `rust_shop_panel.py`
  or `rust_scripted_shop.py` calls `set_route`. Build it this way:
  - The pool initializer takes the route and calls `rust_score.set_route(route)` beside `cap_torch_threads`.
    `play` passes "dict", and the evaluation entry records it in `v3_eval.json` (the `pin` document).
  - `run_job` writes `rust_score.score_route()`, read inside the worker, into each job's result.
  - The readout refuses a job whose recorded route differs from the pinned one.
  - A test runs `play` with 2 spawned workers on 2 deals and asserts that every job reports "dict".
- [x] (da28e623) change: `requirements-rust.txt:10-11` to the 1.3.0 macOS wheel with `#sha256=8c0598e5...`. Keep the 0.2.3
  lines in a separate file for rebuilding old setups. The Linux line goes: the Linux box is retired (AGENTS.md).
- [x] (ab384f1d) add: `scripts/balatro_wrappers.py:533-536` `OFFICIAL_WHEELS`. Add the 1.3.0 wheel and keep the 0.2.3 entries,
  so old manifests still read as official.

Tests and scripts that assert 0.2.3 (facts:93-94). Read each one and mark it change or closed:
- [x] (c2b89b54) change: `tests/test_rs_scripts.py:116,121,122`
- [x] (c2b89b54) change: `tests/test_rs_first_campaign.py:71,79,98`; the 0.2.3 `previous_versions` pin stays
- [x] closed, no change: `tests/test_shop26c_close.py:307` (now `:305`) asserts the closed round's own `APPROVED_DEPS` constant, not the installed wheel, so it passes on 1.3.0
- [x] closed, no change: `scripts/shop26_stage_c.py:1017,1046`, `scripts/shop26_expected_identity.py:39`, `scripts/shop22_check.py:99-101`.
  They refuse anything but the official 0.2.3 wheel, which is right for re-checking those closed rounds.

Digest and identity:
- [x] (84c47c39) `tests/closed_round_digest.py`: a new transition (G4).
- [x] (055dce29 `v3_eval` refuses another `JACKDAW_SHA`; bd351f0a a native `--resume` too; 2523f31f `tests/test_jackdaw_pin.py`) the engine identity check in `v3_eval` and the `JACKDAW_SHA` test (G7).

Data folders:
- [ ] (unit 9, the smoke: `notes/decisions/v3/noao_baseline/smoke.sh` checks it) Run folders become `runs/jackdaw_1.3.0/` by themselves, from the wheel version (`balatro_wrappers.py:596`).
  Check them in the smoke.
- [x] (2523f31f) add: `scripts/reevaluate.py:250`, add "1.3.0" to `VERSIONS`. New rows go to `data/jackdaw_1.3.0/` (`:253-256`).
- [x] (2523f31f) change: `scripts/export_win_panel.py:55` defaults to `data/jackdaw_0.2.3/`. New exports must name the 1.3.0
  folder. Now the default is the installed engine's folder (`reevaluate.data_dir`).
- [x] (2523f31f) change: `scripts/build_results_page.py` reads `data/jackdaw_0.2.3/` (`:361, :718`). The page must show 1.3.0
  rows and label each row's engine version. Those lines are static text about closed Rust rounds. The v3 rows had no
  card: a new one reads `V3_ROW_FILES` (0.2.3 rows in `data/v3/`, 1.3.0 rows in `data/jackdaw_1.3.0/`) and labels
  each row; `ablation_a/export_rows.py` files a v3 evaluation by the engine its pin records.

## 5. Consequences

**Existing v3 models cannot be scored on the upgraded checkout.**
- The two Rust fixes change the digest (facts:76).
- So do the Python edits, because `compat_env.py`, `rust_score.py` and `public_view.py` are among the hashed files
  (`public_view.py:619-640`).
- `v3_eval` then refuses every model trained before the upgrade (`v3_eval.py:294-301`).
- A2 is already refused on this branch: its digest is 72f24886, this branch's is aa91023f (facts:115).
- Such models are scored on an older checkout and setup, or not at all. A2's recorded result stays as it is
  (`decisions.md:53, 56`).

**The baseline against A2 is a descriptive comparison, not a one-change test.** Three things differ between them:
- AO is off. This is the change the baseline measures.
- The engine moves from 0.2.3 to 1.3.0.
- The training runs are new, and copies of one recipe vary a lot (AGENTS.md, Glossary).

How much the engine change could touch, counted on A2's V3_DEV record (3,000 game-copies, greedy, with AO on):
- **#84 slices**: 4 of 3,000 game-copies (0.13%) had a different first hand (facts:44). Measured.
- **Boss-round inputs**:
  - about 200 to 350 of about 398,000 decisions (under 0.1%), almost all under The Wheel and The Mark. Estimated
    from assumed face-down shares;
  - upper bound: 3,036 decisions, in 1,912 game-copies (exposure count).
- **Chicot-disabled bosses**: 0 in A2's record. A new agent may meet them more often.
- **Limit**: the agents without AO will choose differently, so these are orders of magnitude, not a forecast
  (facts:48).

The engine's share of any win-rate difference is therefore likely small, but it is not measured. The readout says so.

**v1-observation models see different inputs on 1.3.0.** v1 covers every result before shop09 (`README.md:42-43`).
`base_fixtures` alone shows 7,932 differences (facts:64). To re-check any of them, rebuild a 0.2.3 setup. Never score
them on 1.3.0.

**L and S stay on 0.2.3** in their job copy, and their results say so (`decisions.md:56`).

## 6. Redo on 1.3.0 what the card-order plan established on 0.2.3

The build plan's engine facts were read on the 0.2.3 tree in `jobs/v3a2/run/native/third_party/...`
(`build_plan.md:49-52`). Re-check every row of its "Engine facts" table, and every file:line cite, in
`native/third_party/jackdaw` once it is at v1.3.0. Re-run the probes too: Hanging Chad, Shoot the Moon with Baron,
and Blueprint (`build_plan.md:56-60`).

How much each cited file changed between v0.2.3 and v1.3.0. These are diff line counts from the scratch trees, so
the cites have shifted. Do not compute new line numbers by arithmetic. Open each range.

| Cited file (`jackdaw-core/src/`) | Changed lines | Seen while counting (re-check, not claims) |
|---|---|---|
| `packs.rs`, `shop.rs` | 0 | unchanged |
| `scoring.rs` | 2 | the Glass roll uses `chance` |
| `action.rs` | 6 | `trace.clear()`, `settle_juice()` after a step. `jackdaw-env/src/action.rs` also exists: cite the crate |
| `consumables.rs` | 7 | Death also copies `wheel_flipped` |
| `joker/mod.rs` | 5 | Loyalty Card `juice` |
| `blind.rs` | 12 | The Wheel's roll uses `chance`. `wheel_flipped` is cleared at round end |
| `run.rs` | 23 | not read |
| `flow.rs` | 24 | #84: a sliced joker is removed before the deal. Discard trace events |
| `consumables/hand.rs` | 44 | Tarot card changes turn cards over, which clears `wheel_flipped` on a face-down card |
| `area.rs` | 52 | not read |
| `round.rs` | 80 | `settle_juice`, cash-out rows |
| `legal.rs` | 119 | sells go through `can_sell`. The default selection holds the Bell's forced card (0.2.6, facts:53) |

Specific re-checks:
- **Face-down cards and Tarots.** On 1.3.0 a Tarot used on a face-down card marks it seen through `wheel_flipped`.
  Re-check how our `hidden_mode` (`public.rs:649-659`), which reads `is_face_down`, and the Python twin treat such a
  card in Tarot targets.
- **Aura.** Upstream 0.4.0 (#69, fca135d) made `consumable_target_info` return `(1, 1, true)` for Aura. It added
  `takes_card` (v1.3.0 `jackdaw-env/src/action.rs`), which allows only a card without an edition. Under the Bell,
  Aura's one card is the forced card, "as before" (upstream CHANGELOG 0.4.0). The engine still refuses Aura on an
  editioned card (v1.3.0 `consumables.rs:242-249`). Tarot targets' rules agree with all of this
  (`build_plan.md:155-157, 193-200`):
  - Aura needs an editionless card;
  - under the Bell, Aura is offered only when the forced card has no edition;
  - its target is then the forced card.

  Under `--tarot-steps` the legal-finish check may use upstream's `takes_card`. With every flag off, our table keeps
  its own fix (check Aura first), so the flag-off golden record holds.
- **Cerulean Bell.** Tarot targets always sends explicit targets that include the forced card
  (`build_plan.md:198`). So the 0.2.6 change to default selection does not reach it, as facts:53 says for today's
  tables. Our Bell guard stays necessary (facts:54).
- **Adapter.** On 1.3.0 the native lane can also read `last_discard` and `last_cash_out` (1.2.0) and `replace_views`
  (1.3.0) (facts:120).
- **Stale cites in the build plan.** `v3_eval.py:256-262` (`build_plan.md:352`) is now `:294-301`.
  "Probes ran on the py-rust023 wheel" (`:51`) needs a 1.3.0 rerun. Several sections still say "on both routes"
  (observation key, table entries, score check). After the route decision these become native only. Update them when
  the card-order build starts.

## 7. The No-AO baseline's launch scripts are written after the upgrade

They depend on what the upgrade changes, so write them only after the gates pass. Copy the A2 job pattern
(`notes/decisions/v3/ablation_a2/`: `env.sh`, `supervisor_v3a2.sh`, `guard_v3a2.sh`, `install_night.sh`,
`prelaunch_check.sh`, `dryrun.sh`, `fake_*.sh`) with these changes:
- run root `R=runs/jackdaw_1.3.0` (`env.sh:9` has `runs/jackdaw_0.2.3`);
- the job venv in `PY` (`env.sh:8`);
- drop `--joker-layer ao1` (`env.sh:38`, `build_plan.md:293`);
- no `--stop-at` (owner, 14 Dec, `decisions.md:33`); `env.sh:10` sets 07:40;
- `--keep-ckpt-at` for the 15M checkpoint (`build_plan.md:345-347`);
- the prelaunch check records the new digest and `JACKDAW_SHA` 8a26e59a. The smoke manifest must show both, plus
  `official: True` for the 1.3.0 wheel;
- the supervisor's evaluation step scores arm V3 on the Python lane with the score route set to "dict" in every
  worker (section 4), and its readout refuses any job whose recorded route is not "dict".

**Built 17 Dec (unit 8): `notes/decisions/v3/noao_baseline/`.** Two items above changed with the Rust-lane decision
and the checkpoint reviews. The native manifest has no `official` key, so the wheel is checked live in
`prelaunch_check.sh`, and the smoke checks the manifest's `engine` block (Neon, checkpoint 1). The evaluation runs on
the native route through `v3_eval` (unit 6), followed by `ao_check`. There is no score route to pin.
`night_plan.md` has the scripts and the two nights, `hypothesis.md` the draft pre-registration, and
`make_job_copy.md` the job copy.

## 8. Night cost

Exposure count, part 2. Labels as given there. The window is A2's supervisor window, 23:00 to 07:40, which is 520
minutes. You asked for no baked stop time (`decisions.md:33`), and AGENTS.md allows until 08:00. Ending at 08:00 gives
540 minutes, which changes no count below. If you let a run go on in the day, as you did for A2, the calendar gets
shorter.

| Input | Value | Label |
|---|---|---|
| A2, 3 copies | 30,007,296 steps in 12.1 h, 688 steps/s per copy on average (`ablation_a2/launch_log.tsv`, `readout.md:107`) | measured |
| Ablation A, 3 copies | 754 steps/s per copy (`ablation_a2/night_plan.md:43`) | measured |
| Evaluation and curves per recipe | about 30 min | measured |
| 6 copies side by side | 345 to 377 steps/s per copy if the total holds; about 300 if worse | assumed, never measured |
| Memory with 6 copies | 20.5 to 23.4 GB of 24 GB | per copy measured, total assumed |

| Item | Copies | Time for 30M | Nights | Label |
|---|---|---|---|---|
| No-AO baseline alone | 3 | 11.1 to 12.1 h | 2 | measured speed |
| Pair 1: Tarot targets + Play order | 6 | 22.1 to 24.2 h (about 27.8 h if worse) | 3 (4 if worse) | assumed |
| Pair 2: Hand moves + Joker moves | 6 | same | 3 (4 if worse) | assumed |
| **Baseline + four versions in pairs** | | | **8 (10 if worse)** | assumed |
| Baseline + four versions in pairs, if 6 copies reach 495 steps/s each | 6 | about 16.8 h per pair | 6 | condition |
| Baseline + four versions one at a time, each starting at 23:00 | 3 | 11.6 to 12.6 h each with evaluation | 10 (2 each) | my arithmetic from the measured speed |
| Same, each starting as the last one ends | 3 | 58 to 63 h in all | about 7 to 8 | my arithmetic from the measured speed |

Notes:
- The exposure count's row "each version alone" gives 8 nights without packing. That matches the four versions
  without the baseline. With the baseline it is 10.
- Sub-steps count toward the 30M, because `--timesteps` counts PPO transitions. So nights stay the same to first
  order, and games per 30M fall. Estimated games per 30M against the baseline (assumed rates):
  - Tarot targets: about 100%.
  - Play order: 50 to 83%.
  - Hand moves: 80% at 0.25 moves per decision, 50% at 1.
  - Joker moves: 61% at 0.25, 29% at 1.
- The speed of the move versions themselves is not measured.

## 9. Build order, with a check at the end of each unit (superseded by "Build order, Rust lane only" above)

The build starts on 17 Dec, after L and S (`decisions.md:43`). Builds and tests run in the day. Training and
evaluation run only with your approval (AGENTS.md, Compute).

| Unit | Work | Check at the end |
|---|---|---|
| 0 | The No-AO tooling as committed (`build_plan.md:297-311`). Its tests pass on 0.2.3 in `py-v3co`. Record the G1 references and the pre-upgrade commit | G1 files saved with sha256; golden compared with 2246e65b |
| 1 | Create `py-j130` (section 2) | jackdaw 1.3.0 imports; wheel sha256 8c0598e5 |
| 2 | Native lane: replace `native/third_party/jackdaw` with v1.3.0 (**your approval: path list**); the two fixes; `JACKDAW_SHA`; `Cargo.lock`; build into `py-j130` | `cargo check --all-targets` passes with both feature sets (facts:72); `cargo test` passes except `base_fixtures` and `O_fixtures`; E_inject 8 of 8; module sha256 recorded |
| 3 | Python lane: the `_view` rename, the Aura guard, the score route in every worker (section 4), `OFFICIAL_WHEELS`, `requirements-rust.txt` | G6 identical, run with the dict route; the worker route test passes; `engine_provenance()` gives `official: True` for 1.3.0 |
| 4 | Checklist items in section 4 | each item ticked with its commit |
| 5 | Gates G2 to G5, and G7 if accepted | every difference explained in `repin.md`; all listed tests pass |
| 6 | The baseline's job copy, its venv, and its launch scripts (section 7); a fresh review round of blockers only (AGENTS.md, "No Sol reviews") | `prelaunch_check.sh` passes; dry run passes |
| 7 | **Smoke of the real job (your approval)**: a short training run and a panel on about 10 non-panel deals (`minimum_tests.md` item 2) | it starts, saves and passes its gates; manifest shows `runs/jackdaw_1.3.0`, the new digest, `JACKDAW_SHA` and `official: True`; every panel job reports score route "dict" from inside its worker |
| 8 | **Train the No-AO baseline to 30M (your approval each night)**; 2 nights | 3 finals verified in `artifacts.jsonl` |
| 9 | **Evaluate on the Python lane (your approval)**: V3_DEV, 1,000 deals per copy, arm V3; `ao_check` shows no AO; the joker-order check runs (owner, 17 Dec; `build_plan.md`, "Joker-order check") | panel validity (`minimum_tests.md` item 4); every job's recorded score route is "dict"; this is the baseline's result |
| 10 | The adapter, built while unit 8 trains (`build_plan.md`, "Evaluation and tooling"). Then **evaluate the same models on the native lane (your approval)** | game for game: the same 3,000 games, compared row by row, with zero unexplained differences |
| 11 | Retire the Python lane for new versions. The card-order versions are built native only, after the section 6 re-checks | `build_plan.md` updated; the 10-minute speed trial run (**your approval**) before deciding on pairs (decision 3) |

You approve each of these: the removal in unit 2, the smoke, every night's launches, and every evaluation. Everything
else is build work.

## Evidence and limits

These files are only in the session scratchpad,
`/private/tmp/claude-501/-Users-garfield007--t3-worktrees-balatro-rl-a2-two-step-tarot-cfa6d62d2c14528c/0c89ef5d-264e-42e9-9df3-90622554ac6f/scratchpad/`:
- under `upgrade_plan/`: the boss probe (`zz_boss_probe.rs`, `boss_diff.py`, `blank_check.py`, `boss_diff_out.txt`,
  `bossF_diff_out.txt`, `boss_diff_verbose.txt`) and the exposure count (`count_facedown_bosses.py`,
  `leading_plays.py`, `strict_check.py`, `steps_per_game.py`, `hand_types.py` and their `_output.txt` files);
- under `upgrade_facts/`: the trees `tree_v0.2.3` and `tree_v1.3.0`, the upstream clone, and the 1.3.0 wheel.

Copied into `evidence/` beside this plan on 16 Dec, about 22:20 SGT: the probe and count scripts and their summary outputs. Not kept: the raw gzipped probe logs (about 240 MB) and `boss_diff_verbose.txt`; rerun the probe to remake them.

Limits of the measurements:
- The boss probe ran at Ante 1, on the native lane only.
- It never exercised Stone cards or a mid-round disable by Luchador.
- How often the four bosses appear in real play was counted from A2's record, which was played with AO on.
- The face-down shares in the exposure estimate are assumed.
- Six-copy speed and memory are not measured.
- The dict score route has not run on the 1.3.0 wheel. facts:85's 1.3.0 run was in "auto", which took the API
  route. G1, G2, G5 and G6 cover it (section 3).
