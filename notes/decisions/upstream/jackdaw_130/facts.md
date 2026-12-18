# jackdaw 0.2.3 to 1.3.0: facts for the upgrade decision

Kept in git on 16 Dec 2026, about 21:40 SGT. Paths under `upgrade_facts/` point at the session scratchpad, which is not kept; the two diffs and the two counting scripts with their outputs are copied beside this note.

16 Dec 2026. Three survey agents looked at the question from three sides: game rules, code cost, and the Python route. A separate verifier re-checked every claim. This note uses only claims the verifier confirmed. Where the verifier corrected a number or refuted part of a claim, the corrected version is used and the refuted part is marked "not confirmed". All paths are relative to the repository unless they start with `upgrade_facts/`, which means `/private/tmp/claude-501/-Users-garfield007--t3-worktrees-balatro-rl-a2-two-step-tarot-cfa6d62d2c14528c/0c89ef5d-264e-42e9-9df3-90622554ac6f/scratchpad/upgrade_facts/`.

Words used below:
- **Engine**: jackdaw's game rules (deck, jokers, scoring, shop). It is written in Rust.
- **Crate**: a Rust package. Ours is `native/crates/balatro_native`. It holds our observation, our 2,304-action table and our training env.
- **Wheel**: a packaged Python install file. The official jackdaw 0.2.3 wheel contains the compiled Rust engine plus upstream's Python env code.
- **Mask**: the list of actions that are legal in the current state. The agent can only pick masked-in actions.
- **Route**: one complete path from engine to agent. The **native route** is our crate (used for training). The **Python route** is the official wheel plus our Python wrappers (used for evaluation).
- **Digest**: a hash of our source files, stored in each model's manifest. Evaluation refuses a model whose digest does not match the current code.

## Short answers

1. Both routes already run the same Rust engine source. The builds differ slightly: the wheel is plain 0.2.3; our crate is 0.2.3 plus our score API commit.
2. One rule changed between our pin and 1.3.0 (#84, Dagger and Madness slices). It changed the first hand in 4 of 3,000 game-copies in A2's record.
3. Code edits are small (2 one-line Rust fixes, 7 Python call sites, 1 Python Aura guard), but the pin, test, folder and digest list is longer, and the Python tests that import our module have not been run on 1.3.0.
4. Dropping the Python route removes the independent check and needs an adapter that feeds the native env into the existing recorders. All v3 evaluation runs on the Python route today.
5. The policy (SB3 and torch) stays Python by necessity, for training and evaluation.

## 1. Do both routes already run the game rules in Rust?

Yes. There is one engine source, written in Rust, and two separate env layers on top of it.

- The Python route is the official 0.2.3 wheel's Rust engine, with upstream's Python env layer and our wrappers on top. Evidence: `scripts/compat_env.py:1-12`, `scripts/evaluate.py:51-64`, `scripts/balatro_wrappers.py:133-147`.
- The native route links the vendored jackdaw crates directly. Evidence: `native/crates/balatro_native/Cargo.toml:14-17`, `native/fetch_jackdaw.sh:10` (SHA cb107f4).
- The two are not the same build. cb107f4 is upstream v0.2.3 (cb8bb1b) plus two local commits. 597d581 adds our score API (bounded chance rolls and three analysis setters). cb107f4 itself changes only a pyproject label. Evidence: `git log` in `native/third_party/jackdaw`; `git cat-file -t cb107f4` in the upstream clone gives "Not a valid object name".
- 597d581 touches 7 jackdaw-core files. Its commit message says no rule changes while no bound is set. Evidence: `git diff --stat cb8bb1b cb107f4`. This rests on the commit message; no game-for-game test was run for it in this check.
- Upstream later shipped the same score API in 0.2.4 (#46, #47). Our 597d581 core matches upstream's code: a non-comment diff of all 7 patched core files, cb107f4 against v0.2.4, is identical. #47's only code change is in jackdaw-py `replace_state`, which our crate does not use (we call our own copy, `engine.rs:79`). Evidence: verifier's diff; `bounds.rs:128`.
- So the rule range that matters for an upgrade is ef2d76f..v1.3.0. Evidence: `git describe --contains ef2d76f` gives v0.2.4^2~1; tree diff of ef2d76f against our jackdaw-core shows only comments plus the `DeckTemplate::made_with` refactor from 06b1ada.

## 2. What upstream changed that changes how games play, and how often

### One rule change: #84 (commit 42fe4e5, released in 1.1.0)

- In v0.2.3..v1.3.0, 13 commits touch jackdaw-core and none touch jackdaw-data (the card and joker tables). Only 42fe4e5 changes how runs play. Evidence: `git log v0.2.3..v1.3.0 -- crates/jackdaw-core` (13) and `-- crates/jackdaw-data` (0). Upstream's parity digests (`tests/fixtures/parity_cases.json`, ef2d76f to v1.3.0) lose only 4 entries: three from 42fe4e5, one from 32bfc24 (a Bell default, see below). CHANGELOG 1.0.0, 1.2.0 and 1.3.0 say "plays the same runs"; only 1.1.0 lists a rule fix.
- What #84 does: when Ceremonial Dagger or Madness destroys ("slices") a joker at the start of a blind, the joker is now removed before the first hand is dealt. Before, it was removed after the deal. Evidence: 42fe4e5 `flow.rs` `new_round_body` queues `Event::RemoveCard` before `Event::NewRoundShuffle`; `batch_d.rs` drops the old removal.
- Effect 1 (documented upstream): a sliced hand-size joker (Juggler, Troubadour, Turtle Bean, Merry Andy, Stuntman) now changes the first hand. Example from the CHANGELOG: a sliced Juggler deals 8 cards, not 9. Evidence: CHANGELOG 1.1.0 "Fixed"; test renamed to `test_the_victims_hand_size_goes_before_the_deal`.
- Effect 2 (not in the CHANGELOG): Amber Acorn shuffles the jokers three times at the start of the blind. Those shuffles used to run with the sliced joker still present. Now the joker is gone first, so the shuffle covers one joker fewer and the final order differs. Only Dagger can cause this, because Madness does nothing on boss blinds. Amber Acorn is an Ante 8 showdown boss, so it can happen at Red Deck White Stake. Evidence: v1.3.0 `event.rs:284-288`, `blind.rs` ~135-141, `game.rs:356-361` (first in, first out queue); parity case `test_stays_first_after_amber_acorns_shuffles` changed from e49b1f92685bc6bd to 531294f716f059b3.

How often, measured on A2's V3_DEV record (3 copies x 1,000 deals, `jobs/v3a2/run/eval/v3_0_short_30M_dev/results.json`):
- A hand-size slice: 4 of 3,000 game-copies, all a sliced Stuntman. Deal 1100859 at Ante 5 Big in s1, s2 and s3; deal 1100120 at Ante 4 Boss (The Window) in s3. Two different methods gave the same 4. Evidence: `upgrade_facts/count_slices_output.txt`, `count_victims_output.txt`, verifier's `vfy_mine/recheck2.py` and `recheck3.py`.
- Amber Acorn with Dagger on the board: 0 of 190 Acorn blinds.
- Upper bound on blinds with any slice: 236 (116 Dagger slices, 120 Madness non-boss entries). Dagger was in 23 game-copies, Madness in 24.
- None of the sliced jokers had an effect at the first hand drawn (no Certificate, DNA or Trading Card among them).
- Limits: greedy play with AO1 on (the old scripted joker reorder). New work runs without AO, and the agent's joker choices will differ, so these are estimates of order of magnitude, not a forecast.

### Changes that look like rule fixes but do not reach our games

- **Cerulean Bell, 0.2.5** (ebe6030, 946bb28): fixes upstream's own Gym action table (`gym.rs` and `gymnasium_wrapper.py`). Our crate never uses `jackdaw_env::gym`, `ActionTable` or `FreeMoves` (grep). Our Python route subclasses `BalatroGymnasiumEnv` (`compat_env.py:186`) but overrides `_enumerate_actions` and carries its own `_card_combos` and `_card_actions` (`compat_env.py:68-118, 298-366`).
- **Cerulean Bell, 0.2.6** (32bfc24): changes the default card selection when an action names no target. Our tables always name explicit targets for consumables that take cards (`table.rs:111-118, 216-220`; `compat_env.py:98-106, 343-350`), and we use Vanilla legality, not Filtered. So we never ask for the default.
- **The engine rule behind the shop04c_s2 Bell crash is unchanged** up to v1.3.0. `consumable_highlight` and `can_use_consumeable_with` have identical bodies in both trees. So our own guard stays necessary after any upgrade. Evidence: whole-file diff of `action.rs` and `consumables.rs`; `notes/decisions/rust_port/shop04/crash/replay_output.txt`.
- **Our guard covers both routes today**, every observation version included. Native: `native.rs:591-611` (`action_masks` calls `agent_mask`, which calls `wrapper_mask`), guard at `table.rs:300-334`. Python: `balatro_wrappers.py:87` `BELL_GUARD = True`, applied around `:353-358`. A2's manifests record `bell_guard 1`. `cargo test ... table::` gave 5 passed; `tests/test_shop05_bell_guard.py` gave 30 passed, 31 skipped (they need the native module). A2's 157 Bell blinds ended 120 beaten and 37 lost, with no dead end.
- **0.4.0 drag-aware free-move cap**: acts through `forbid_free_moves`, which our table never uses (`table.rs:14-15`).
- **New fields** (`wheel_flipped`, `juice`, `view_epoch`, Tarot flip events): game logic only writes them; only view, rebuild, snapshot and trace code reads them. Evidence: grep of v1.3.0 jackdaw-core and jackdaw-env src outside `player_view.rs`, `rebuild.rs`, `snapshot.rs` and `trace.rs` finds only assignments (e.g. `pools.rs:399`, `blind.rs:522`, `consumables.rs:396`); `settle_juice` (`round.rs:24-48`) reads juice only to update juice.
- **Sell masks** now go through `can_sell`, which is the same as before for vanilla (consumables are never eternal). `MAX_COUNTS`, `ENTITY_WIDTHS` and `D_GLOBAL` are unchanged. Evidence: non-comment diff of local and v1.3.0 `jackdaw-env/src/mask.rs`; `can_sell` in `legal.rs` (85c9461); `MAX_COUNTS` at `env.rs:24` and `D_GLOBAL` 235 at `observation.rs:42` (cb8bb1b) and `:68` (v1.3.0).

### Two upgrade changes that hit our own code (not rule changes)

- **Aura** (0.4.0, fca135d). Upstream's `consumable_target_info` now says Aura needs a target `(1,1,true)`. Both our tables check "needs a target" before our own Aura branch, which lists only cards without an edition (`table.rs:216-228`; `compat_env.py:343-353`). After the upgrade, unedited, they would also offer Aura on cards that already have an edition. The engine refuses that (`consumables.rs:241-248`). Measured on the native route: the `E_inject aura_hand` test gives 467 entries instead of 465 (`upgrade_facts/test_v130_all.log:127`). The Rust fix (check Aura before "needs a target", `upgrade_facts/fix_table_aura.diff`) was applied in a scratch copy; with it, all 8 E_inject cases pass (`upgrade_facts/vfy_test_E.log`). Python route: the 1.3.0 wheel returns `(1,1,True)` for Aura, so `compat_env.py:347` takes the same wrong branch (`upgrade_facts/tools/aura_py.py`); the matching one-line guard there was neither applied nor tested. Not checked: whether a refused Aura ends the episode or crashes; `env.rs:284` notes `on_refusal='raise'`, so a raise is likely.
- **Base observation encoder** (0.3.0, player view only). Our observation starts from jackdaw's `Encoder::encode` (`env.rs:88-90`).
  - Measured for v1 observations: `base_fixtures` gives 7,932 differences (hand column 11 "times played" 6,266; discard histogram `global[159:211]` 1,481; draw outs `global[230:232]` 139; a few in Stone-card columns and `global[227:229]`). `O_fixtures` gives 1,624. Both are 0 at cb107f4. Evidence: `upgrade_facts/test_v130_all.log:591` (BYCOL line) and `:517`; `upgrade_facts/vfy_test_all.log:444`; `upgrade_facts/test_base_all.log:247`. v1 covers every result before shop09 (README.md:42-43), not only run07, run10, shop02 and shop03.
  - Measured for v3: on 3,688 fixture snapshots the raw encoder differs on 1,339, yet the v3 base observation is identical on all 3,688. A native v3 probe (17,438 steps plus 1,200 resets, hand cap 8 and 32) matched every observation part, mask, reward and info. Evidence: `upgrade_facts/snap_base.txt` vs `snap_try.txt`; `upgrade_facts/drift_base.txt` vs `drift_try.txt` (identical line for line). Limit: probe games are short (median about 14 steps, max 54).
  - Predicted from code, not measured: v3 inputs do change in one case. Our "Open" mode passes the encoder's discard histogram (and probably the outs) through unchanged (`public.rs:649-659`, `:458+`). v1.3.0 blanks the histogram for the whole round when the boss is The Wheel, The House, The Mark or The Fish (`observation.rs:692-699, 826-830`). So in those boss rounds, after a hand is played but before any discard or face-down card, v3 inputs would differ. Two verifiers reached this independently. How often it happens was not counted.

## 3. What upgrading our crate and the Python route to 1.3.0 would cost

### Native route (Rust)

- Compiling our unchanged crate against v1.3.0 gives exactly one error: `engine.rs:109`, because `ScoreTrace` gained `discard` and `cash_out`. The fix is `..Default::default()`. After it, `cargo check --all-targets` passes with default features and with `python,mimalloc_v2`, with no warnings. Evidence: `upgrade_facts/check_default.log`, `vfy_check_a.log`, `vfy_check_b.log`.
- Plus the one-line Aura fix above.
- Our 597d581 score API does not need to be carried forward: upstream has it since 0.2.4 (v1.3.0 `debug.rs:264, 275, 282, 293, 317`; `rng.rs:489`; CHANGELOG 0.2.4). Note: `preview_play` exists only in Python, not in Rust. One verifier notes upstream's version also bounds The Wheel of Fortune (CHANGELOG 0.2.4) and that `debug_set_hand` now also clears `wheel_flipped`; another found the core code of the 7 patched files identical at v0.2.4. Our use is not affected either way: c_combos, c_injected, G1-B and memo give 0 differences.
- Upstream moved `replace_state` into jackdaw-core (`game.rs:278-289`). Its version keeps the roll bound; our copy (`engine.rs:84-112`) drops it, which is harmless today because `bounds.rs:187` sets the bound after the call at `:128`. Our `pool.rs` copy misses upstream's worker-park fix, a performance fix only (`git diff cb8bb1b v1.3.0 -- crates/jackdaw-env/src/pool.rs`, +26 lines).
- The two Rust fixes edit `table.rs` and `engine.rs`, so the code digest changes (`public_view.py:619-640` hashes every native `.rs` file). `v3_eval.py:294-301` then refuses every existing v3 model on the upgraded checkout, even though their v3 inputs measured unchanged.
- With both fixes, on our fixtures: A-replay 3,588 steps, keep_sets 2,000, memo, G1-B bounds, c_combos 5,200 and c_injected 3,995 all give 0 differences. Stepping all 3,112 injected Aura and Bell table entries gives identical results on both builds; 529 of those are Bell refusals, identical on both, so they test refusal parity, not a stepped state. Evidence: `upgrade_facts/vfy_test_all.log`, `inj_base.txt` vs `inj_try.txt`.
- After the fixes, `base_fixtures` and `O_fixtures` stay red until they are re-pinned (the v1 encoder change above).

### Python route

- Of 51 jackdaw imports that work on 0.2.3, all 51 still exist in 1.3.0 (static check). 31 other imports were already broken on 0.2.3 (the retired Python engine). The private wrapper names `compat_env.py` uses are byte-identical. Evidence: `upgrade_facts/py_imports.json`.
- One rename breaks the route: `Game._view` became `Game.view` (same body). Call sites: `scripts/rust_score.py:609,621,624,627,628`, `scripts/public_view.py:165`, `scripts/blind_recorder.py:118`. Unpatched, all 300 smoke games fail at step 1 (`upgrade_facts/pysmoke_130.txt`).
- With only that rename aliased, the official 1.3.0 wheel (sha256 checked against the release) ran our Python v3 env identically to 0.2.3: 4,374 steps plus 300 resets, every observation, mask, reward and info matched. A scripted policy, not an evaluation, and no game met an Aura. Evidence: `upgrade_facts/pysmoke_023.txt` vs `pysmoke_130shim.txt`; wheel sha256 8c0598e5...4b3e matches the v1.3.0 release digest.
- The Python scorer changes route by itself on 1.3.0. `rust_score.py:131-135` uses the "API route" whenever the analysis setters exist. The 0.2.3 wheel lacks them, so today every project venv uses the "dict route". Observed: 2,476 dict calls on 0.2.3, 2,476 API calls on 1.3.0, identical traces, on early-game boards only (`upgrade_facts/vfy_route_023.txt`, `vfy_route_130.txt`). `BALATRO_SCORE_ROUTE=dict` would keep the old route.
- The same one-line Aura guard is needed in `compat_env.py:347` (shown by `upgrade_facts/tools/aura_py.py`; not yet written or tested).
- A broad API migration of the Python route is not confirmed: the survey claimed one, and the verifier found every name still present (only the rename above).

### Pins, folders and tests

- The survey's "about 15 lines" estimate and its pin list are not confirmed: the verifier found both understated. Items the verifier confirmed:
  - `native/fetch_jackdaw.sh:10`, `py.rs:573` (`JACKDAW_SHA`, a hand-typed constant), Cargo.toml and pyproject.toml comments, `requirements-rust.txt:10-11`, `balatro_wrappers.py:533-536` (`OFFICIAL_WHEELS`).
  - Tests that assert 0.2.3: `tests/test_rs_scripts.py:116,121,122`; `tests/test_rs_first_campaign.py:71,79,98`; `tests/test_shop26c_close.py:307`.
  - Scripts that assert 0.2.3: `scripts/shop26_stage_c.py:1017,1046`; `scripts/shop26_expected_identity.py:39`; `scripts/shop22_check.py:99-101`.
  - Data pipeline: run folders `runs/jackdaw_<version>` (`balatro_wrappers.py:596`); `scripts/reevaluate.py:250` (no '1.3.0' in VERSIONS) and `:253-256` (new rows go to `data/jackdaw_1.3.0/`); `export_win_panel.py:55` defaults to `data/jackdaw_0.2.3/`. The results page and exports read `data/jackdaw_0.2.3`.
  - Editing `table.rs` and `engine.rs` changes the code digest (`public_view.py:619-640`), which `tests/closed_round_digest.py` pins, and which `v3_eval` checks against each model's manifest.
  - `train_ppo_baseline.py:934` records `JACKDAW_SHA` in the manifest.
- Steps nobody ran: rebuilding the native wheel; the Python tests that import `balatro_native` (31 files import it; 44 mention it); G1-S (skipped in both builds); late-ante and rare-boss states beyond the fixtures.
- Comparability: because of #84, panels on 0.2.3 and 1.3.0 are not strictly paired on deals where a slice happens (about 4 in 3,000 game-copies in A2's record). The predicted v3 input change under Wheel, House, Mark and Fish would add more unpaired games; not counted.

## 4. What dropping the Python evaluation route would remove, and what replaces it

What it removes:
- A second, independently written env, observation, table and wrapper layer, and the official public wheel as the evaluation engine. It does not remove a second engine.
- The independent check. In the first campaign the owner chose the official release "so the record names a public file", because the score API was local then (`notes/decisions/rust_port/first_campaign/plan.md:17-21, 48-49`; `owner_answers.md:10`). Amendment A12 (10 Nov) moved training to native and kept the official wheel as "the evaluation engine and the fallback" (`notes/decisions/rust_port/plan_amendments.md:221-230`). The council noted that native evaluation loses that independent check (`council_verification.json:108`). What has lapsed on 1.x is the need for a local jackdaw patch, since the score API is upstream. Inference: a native-only evaluation still runs our own locally built module, so its record would name a public jackdaw tag plus our build hash, not a public file.

What depends on the Python route today: all of v3 evaluation.
- `v3_eval.py:361-364` sends each copy to `rust_shop_panel.run_job`, which builds `evaluate.make_env` (`rust_shop_panel.py:434, 535`) and stacks `BlindRecorder(CrashCaptureWrapper)` (`:540`), `MechanicsWrapper` (`:544-545`) and `HandEventWrapper` (`:546`), then calls `play_seed` (`:573`). `v3_eval` has no native evaluation path.
- `BlindRecorder` needs a `RunWrapper`, the snapshot dict, the action table, the live Game's `_view('last_score')`, `rw._phase()` and the info keys `run/won` and `run/dead_end` (`blind_recorder.py:91-96, 107-108, 118, 150-153`).
- `MechanicsWrapper` needs `rw.scripted`, `FactoredAction` fields, `jackdaw.env.ActionType`, raw snapshot areas, `obs['v3']` and `obs['global']`, and three info keys (`v3_eval.py:110-173`).
- `HandEventWrapper` and `exec_row` read live Python Game attributes (`rust_shop_panel.py:112-125, 142-146`). `CrashCaptureWrapper` reads are fail-soft (`crash_capture.py:213-237`).
- `play_seed` for the V3 arm touches `_max_steps`, `rw.swaps`, `rw._phase()`, `rw.action_table`, snapshots, `ctrl.observe` and `note_step` (`rust_scripted_shop.py:170, 1363, 1939-2024, 2121, 2360, 2448`). Most of its 21 `rw.cache.game` uses are in retired scripted-arm branches.
- Tests pinned to the Python route: 13 files that play both routes in lockstep (e.g. `test_v3_parity`, `test_v3_public`, `test_v3_reward`), the golden record `notes/decisions/v3/v31/golden_v123.py`, official-wheel provenance tests (`test_rs_first_campaign.py:76-99`), and `check_make_env` tests (`test_v3_eval.py:225-232`). A loose grep finds about 100 test files that build Python-route envs.
- Provenance: `engine_provenance()` reports `official: True` only for a listed wheel with a matching sha256 (`balatro_wrappers.py:533-577`; observed True today, sha cded1ff5). It is enforced in Round 31 dispatch, `round24_replay.py:181-182` and the shop26 scripts. `v3_eval`, `ao_check` and `finalize_panel` never check it. The survey's claim that it is enforced "only" in Rounds 31-33 is not confirmed.
- The digest hashes 12 Python-route files plus every native `.rs` file, but not `native/third_party` (`public_view.py:619-640`). `v3_eval.py:294-301` refuses a mismatched digest. Deleting a listed Python file makes `digest()` raise. Editing them changes the digest, so every existing model becomes un-evaluable on that checkout (A2 already is on this branch: today's digest aa91023f, A2's 72f24886).

What replaces it:
- The build plan's adapter: give the native env a `RunWrapper`-shaped face that feeds the same recorders, then check it game for game against the Python route on the No-AO baseline (`notes/decisions/v3/two_step_tarot/build_plan.md:317-327`).
- The native module already exposes what an adapter needs: snapshot, state_hash, phase, game_seed, step_count, table_tuples, wrapper_state_json (`py.rs:383-422`). The Python `NativeEnv` class exposes only reset, step, action_masks, inject_snapshot, table_tuples, episode_count and native (`native_env.py:142-175`).
- A native recorder can use the engine's `view(section)` reads today, without upgrading: they exist at 0.2.3 (`snapshot.rs:788`), as does `last_play` (`trace.rs:267`). Only `last_discard`, `last_cash_out` (1.2.0) and `replace_views` (1.3.0) are new.
- Not checked: whether a JSON-based `last_score` read matches `_view('last_score')` on non-finite numbers.
- Upstream's own Rust `GymEnv` and `VectorEnv` cannot replace our crate. They have a fixed observation, 500 actions with their own sampler, and a 4-field config. They cannot carry obs v3, the 2,304-action table, our sampler, the menus, the visit cap or reward v3 (v1.3.0 `env.rs:24, 99-106`; `gym.rs:33`).

## 5. What stays Python

By necessity:
- The policy. Training is Stable-Baselines3, sb3-contrib and torch (`requirements-rust.txt:14-16`; `v3_policy.py:34-39`). Evaluation loads and runs the same policy (`rust_shop_panel.py:532` `MaskablePPO.load`; `rust_scripted_shop.py:2087` `model.predict`). Game stepping is already Rust: `NativeVecEnv` steps all envs on a Rust thread pool with Python's lock released (`native_vec_env.py:1-4`; `py_vec.rs:175, 202`).
- A Rust-only trainer would mean rewriting MaskablePPO, the V3 policy and the checkpoint format, which breaks every model file. It is not needed to take upstream engine fixes. (Judgment consistent with the code; not tested.)

By current wiring, not necessity:
- Native training still calls `engine_provenance()` and `jackdaw_commit()` before recording its own native provenance, so the wheel must be installed (`train_ppo_baseline.py:920-944, 964-966, 975`).
- Run and data folder names come from the installed wheel's version (`balatro_wrappers.py:596`; `reevaluate.py:253-256`).
- The evaluation recorders and `play_seed` (section 4).

## Options

Already recorded: `notes/decisions/v3/decisions.md` (commit 4ab5f3cb, 16 Dec about 21:00 SGT) has the owner's choices to score new versions on the native route only, after one game-for-game check against the Python route on the No-AO baseline, and to move to 1.3.0 before the No-AO baseline trains. The options below are listed neutrally. No verified time figure exists, so time is given as counted work items. Hours are not estimated.

**Option 1. Stay on 0.2.3 for this experiment series, upgrade after.**
- Work now: none for the engine.
- Risk: the series keeps Bell and Aura behaviour as tested, and every result in it stays paired with A2 on the same engine. It runs without #84, so a sliced hand-size joker keeps the old (pre-fix) deal; about 4 in 3,000 game-copies in A2's record. The upgrade work and its comparability break are only deferred, to a later baseline.

**Option 2. Upgrade both routes to 1.3.0 before the No-AO baseline trains; keep the Python route for now.**
- Work: 2 one-line Rust fixes; in Python, 7 `_view` call sites and 1 Aura guard; a decision on `BALATRO_SCORE_ROUTE`; the pin, test-assertion and data-folder list in section 3; re-pinning `base_fixtures`, `O_fixtures` and the digest test; the digest change makes existing v3 models (A2 and any model trained before the upgrade) un-evaluable on the upgraded checkout, so they are scored on an older checkout or not at all; rebuilding the native wheel and installing the 1.3.0 wheel; running the 31 Python test files that import `balatro_native`, which nobody has run on 1.3.0.
- Risk: measured parity on fixtures and short probes is good. Unmeasured: the predicted v3 input change under Wheel, House, Mark and Fish; late antes and rare bosses; a refused Aura's end state if the guard is missed. The No-AO baseline compared with A2 crosses engine versions. v1-observation models (everything before shop09) see different inputs on 1.3.0.
- Inference: both routes on the same engine keep a fixed reference for the later game-for-game adapter check.

**Option 3. Upgrade and drop the Python route together.**
- Work: everything in Option 2 for the native route, plus the adapter (a `RunWrapper`-shaped face over the native env feeding `BlindRecorder`, `MechanicsWrapper`, `HandEventWrapper`, `CrashCaptureWrapper` and `play_seed`), a native evaluation identity to replace the wheel provenance, a new digest source list, and reworking or retiring the 13 lockstep test files, `golden_v123.py` and the provenance tests.
- Risk: the independent check is lost. Inference: if the native route moves to 1.3.0 while the only Python route left is 0.2.3, the game-for-game adapter check compares two engines. It would diverge on #84 slices, on Aura if unguarded, and (predicted) on Wheel, House, Mark and Fish rounds, so differences from the adapter itself would be harder to separate. Running the adapter check on 0.2.3 first, or on a 1.3.0 Python route, avoids that. The upgrade and the route drop are separable: a native recorder can use `view(section)` at 0.2.3. Inference: the jackdaw wheel stays installed in this option too, until native training stops calling `engine_provenance()` (`train_ppo_baseline.py:964-966`) and folder names stop coming from the wheel version (`balatro_wrappers.py:596`).
