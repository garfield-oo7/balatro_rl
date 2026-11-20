# Round 28 build report (B1 and its run routes)

21 Nov 2026. Builder: Claude Opus 5.5 implementation sub-agent, worktree branch `round28` (base 45016aa5c). Plan:
`round28_plan.md` (FROZEN, sha256 03109dea99c1..., not edited), with the 21 Nov clarification row of
`jackdaw_rust_upgrade_campaign.tsv`. Nothing was trained and no B1 game was played: **the B1 hook has never run in
a real `run_job` game.** Smoke 2 is its first execution (963000 copy 1 is a known trigger, Route checks item 2). The
only games played were the
existing Round 27 / shop25 test games on 963000 and 963020-963022 (RR, RR78; no B1), and one real-route check of the
control arm LH2RR78AOa4 s1 on 963000-963001 (section "Route checks" below).

## Commits

In order on `round28` (base 45016aa5c), each pushed to `origin round28`:
1. `38656309d` replacement_rule: B1 (`B1Config`, `B1_GATES`, `fire_b1`, `B1Checks`, `B1Tracker`, `b1_config`), `reroll(..., floor=None)`.
2. `2ffc3d1b0` rust_scripted_shop: arm `LH2RR78B1AOa4`, the hook, retention, `b1_*` fields, the permission table.
3. `99dec76ff` rust_shop_panel: the Round 28 route, admission, identity block, streams, `run_job` guard.
4. `c93c26672` round28_check (new, not on the play path).
5. `7cc246b67` tests/test_round28.py.
6. `ff95d458b` this report, first version.
7. `17939d4c1` round28_check: the Mac record's pin gate (thresholds, wheel) in smoke1 and stage1; the Stage 2 smoke
   exempt from smoke 2's trade-coverage rule; stage1 / stage2 print redacted gate lines on failure; the test helper
   `_play` takes `run_job`'s stream list.
8. `afa79a43c` this report, route checks.
9. This report, final (notes only; no gameplay file changes). **The build head is the commit that adds this
   version of the report** (`git rev-parse origin/round28` after the push); `--round28-head` must name it.

## Frozen section -> code

| Plan | Where |
|---|---|
| 3 Trigger | `replacement_rule.py:b1_trigger`; hook `rust_scripted_shop.py:_play_seed` (`if ctrl.b1 and rao.b1_trigger(q_fired)`, right after RR's NextRound re-resolution) |
| 3 Loop steps 1-6 | `replacement_rule.py:fire_b1` (R's `evaluate` at `b1_r_config()` = `Config(reserve=0)`, R's seeds, isolation asserted; one `b1_log` eval row per look; `execute` for a swap; `reroll(..., floor=0)`) |
| 3 Stop order (fail closed first, swap, outcome, guard, cash_joker, cap5, floor0, illegal) | `replacement_rule.py:B1_GATES` (an ordered table) + `b1_stop`, input record `B1Look` |
| 3 Live checks | `replacement_rule.py:B1Checks` (wraps the hook's on_step; called by `execute` and `reroll` just before each step; `after()` after each step); `reroll` asserts debit = price, `execute` asserts final dollars = a; failures raise `B1CheckFail` / `HalfSwap` / `RerollFail` |
| 3 k continues from RR78, scripted cap 5 | `fire_b1` (`k = len(prior.rerolls)`), gate `cap5` (`B1Config.max_scripted`) |
| 3 Step cap | `reroll` and `execute` raise `_max_steps` per step (unchanged code) |
| 3 NextRound re-resolution | hook: after any B1 step (`b_fired.steps`) |
| 3 Retention | `replacement_rule.py:B1Tracker.swapped_b1` (RR row closed `removed_by="B1"`, `b1_track` row with k); watch / finish in `_play_seed` |
| 3 Labels, counters, stream | `B1_LABEL`/`B1R_LABEL`, `B1Tracker` (`b1_*` row fields, B1 arm only), `B1_LOG_COLUMNS`, `B1_TRACK_COLUMNS` |
| 3 Consequence 4 (identity) | `replacement_rule.py:b1_config` (digest 34690350...); `rust_shop_panel.py:identity` adds `b1` for the B1 arm |
| 2 Arms | `rust_scripted_shop.py:ARMS["LH2RR78B1AOa4"]` = LH2RR78AOa4 + `b1=True`; `b1_arm` |
| 9 Deal permissions | `rust_scripted_shop.py`: `ROUND28_ROUTES`, `round28_admits`, `check_round28_deal`, `check_deal` (one function for worker entry and the panel precheck); `ShopController.start` (arm, copy via the new `agent` kwarg, deal); `rust_shop_panel.py:round28_precheck` (route, hashes, admission in `ROUND28_ADMISSION_ENV`) |
| 9 Strict head manifest | `rust_shop_panel.py:round28_manifest` (Round 27's builder with a `round28` key, the admission hash and the input hashes; Round 27's manifest unchanged) |
| 9 run_job guard | `rust_shop_panel.py:run_job` (`B1_ACTIVE == B1_CONFIG`) |
| 9 Streams, merge, end summary | `B1_STREAMS`, `arm_streams`, `merge_chunks` exclusion tuple, counts-and-timing summary for `r27 or r28` |
| 4 Pool, skips, pins | `round28_check.py:lists-1` (`pool_and_skips`, `stage1_lists`, `archive_pins.sha256`, `stage1_list.txt`) |
| 4 Smoke 1 | `round28_check.py:smoke1` |
| 4 Smoke 2 (and the Stage 2 smoke) | `round28_check.py:smoke2` (`--route smoke` / `--route stage2`) |
| 4 Stage 1a identity gate | `round28_check.py:identity-1a` |
| 4 Comparison rule | `shop25_check.TIMING_KEYS` via `strip_timing` / `compare_games`; `round27_check.gameplay`; `b1_free` drops only the B1 additions; `track_prefix` |
| 4 Gates 1-7 | `arm_checks`, `stream_failures`, `pin_failures`, `manifest_failures`, `game_gates` (RR78's checks on `rr_view` + `b1_failures` + `termination_failures`), `pair_failures` (gates 4-6) |
| 4 No interim looks | `chunk` (redacted failures), `lists-2`, `identity-1a` print gates / counts / hashes only; `stage1` / `stage2` print gates only on failure and refuse an existing --out |
| 5 Measures | `round28_check.py:win_measures`, `mechanism`, `sign_flip` |
| 7 Go rule, sizing record | `go_rule`, `sizing`, `cmd_stage1` (writes `--sizing-out`, tool `round28_check sizing`) |
| 7 Stage 2 lists, gates, routes | `lists-2` (`stage2_list`), `stage2` (`check_chunk`, `route_of`) |

## Choices and ambiguities (closest reading to the text; no rule changed)

1. **A failed live check raises** (`B1CheckFail`, or R's `HalfSwap` / `RerollFail` / `AssertionError`), as RR does.
   The worker job stops, so the game has no record and gate 1 (completeness) fails: INVALID EVIDENCE, diagnosis to the
   council. A resumed job hits the same game again. (`scripts/replacement_rule.py:1724` `B1Checks`, `:1777` `fire_b1`.)
2. **Sign-flip draws.** The plan fixes `default_rng(28)` and 1,000,000 patterns but not the draw call. Chosen:
   `rng.random((draws, m)) < 0.5` -> +1, read row by row in batches of 50,000 (the result does not depend on the batch
   size; tested). Exact enumeration for m <= 20. (`scripts/round28_check.py:824` `sign_flip`.)
3. **No list hash in play-path code.** The panel takes `--list-sha256` (and `--sizing-sha256`, `--verdict-sha256`) as
   the logged values and checks the file bytes; `round28_check` gate 1 requires every out's manifest `file_sha256` to
   equal the list file and the file's text to equal the rebuilt list. On the Round 28 route `--list-sha256` is required
   whenever `--lh-deal-list` is given (also on smoke deals; stricter than Round 27). (`scripts/rust_shop_panel.py:1006`.)
4. **Admission transport.** The precheck writes the verified admission (route + `{arm: {agent: [deals]}}`) to the
   environment variable `ROUND28_ADMISSION`, which workers inherit (fork on Linux, spawn on the Mac). The panel
   refuses to start when that variable is already set. Worker entry checks arm, copy and deal: `ShopController` gained
   an `agent` keyword (passed by `run_job`, kept across the re-init in `start`). A controller built without `agent`
   (tests) is checked for "any copy". (`scripts/rust_scripted_shop.py:335` the variable, `:367` `check_round28_deal`,
   `:893` `ShopController.start`; `scripts/rust_shop_panel.py:736` the refusal, `:377` `agent=agent` in `run_job`.)
5. **Reserved range.** All of 976200-979999 is refused for every arm without a Stage 2 admission (the handoff
   registers the whole range), so 976220-976999 is unplayable. Stage 2 admits 976200-976219 (`shop13c_s1+ov2` only;
   B1 only with the full 20-deal list) or deals inside 977000 .. 977000 + N_run - 1 (B1 only with a list). One
   invocation plays smoke deals or experiment deals, not both. (`scripts/rust_scripted_shop.py:331`
   `ROUND28_RESERVED`, `:333` `ROUND28_ROUTES`; `scripts/rust_shop_panel.py:1029` the Stage 2 branch.)
6. **Routes without a production flag:** `smoke` when every deal is in 963000-963059 (any copy; this admits the smoke-2
   supplement on 963020-963059 copies s2-s3); `panel` with a hashed Stage 2 readout whose `route` is `HELPS`. The Round
   28 route plays only LH2RR78AOa4 and LH2RR78B1AOa4. (`scripts/rust_shop_panel.py:985` `round28_precheck`.)
7. **Visit stats.** B1 trade steps are recorded in the visit stats (as R's and RR's swaps); B1 rerolls are not (as
   RR's). (`scripts/rust_scripted_shop.py:1675` `b1_step`.)
8. **No `b1_seconds` row field.** A timing field outside `shop25_check.TIMING_KEYS` would break a same-arm replay
   compare; B1's timing is the `seconds` of its `b1_log` rows (a timing key). (`scripts/replacement_rule.py:1886`
   `B1Tracker.row_fields`.)
9. **Prefix gate scope.** Besides the plan's event list, blind rows 1-23 and the rr_track prefix, the cut also compares
   hand rows 1-23 and the hand-phase events before the Ante 8 Boss (both lie before the cut; stricter, never looser).
   The rr_track prefix keeps acquisitions before the cut step and blanks removal / buy-back / pick-back updates at or
   after it, and `end_blinds_done` (`scripts/round28_check.py:603` `track_prefix`, `:625` `pair_failures`).
10. **Identity gate 1a** compares results games (row and every declared stream), not the checkpoint lines.
    (`scripts/round28_check.py:679` `identity_failures`.)
11. **Provisional Mac hours** in the sizing record: N_run / 100 x [0.83, 1.07] (the plan's Round 27 rate, sections 7
    and 10). The smoke-repriced estimate is the thread's separate log row. (`scripts/round28_check.py:1008`.)
12. **k on `b1_log` rows:** an eval row's k is the scripted reroll count (RR + B1) at that look; a reroll row's k is
    the count after it (RR's convention). `trades by look`: `first_look` = a trade with no B1 reroll before it.
    (`scripts/replacement_rule.py:1777` `fire_b1`; `scripts/round28_check.py:904` `mechanism`.)
13. **Exit-23 firing** = the `rr_log` firing with blinds_done 23 and ante 8; a game with two such firings refuses.
    (`scripts/round28_check.py:154` `exit23`; `scripts/replacement_rule.py:1715` `b1_trigger`.)
14. **Fixture tests of `fire_b1`.** Before smoke 1 no B1 game is played. `fire_b1` runs in tests on engine shop states
    built from seeds 963040-963044 (`test_shop25.shop_state`: debug jokers, no agent, no episode) behind a fake wrapper,
    with `Estimator.scores` stubbed. They exercise the real executor, `reroll` at floor 0, the live checks, fail-closed
    and the Credit Card case. The thread should confirm this reading of clarification (1) (fixtures, not B1 games).
    (`tests/test_round28.py:267`-`:331`.)
15. **Run once.** `stage1` and `stage2` refuse an existing `--out` (and `--sizing-out`). (`scripts/round28_check.py:967`,
    `:1126`.)
16. **Shop26.** The three play-path files changed, so `shop26_stage_b.code_pins()` changed (plan section 9 says so).
    `test_shop26.py::test_code_files_cover_a_played_game` fails here as at base (it needs the model manifest and plays
    972018, outside what this build may play); B1 adds no play-path module.
17. **Readouts print their measures.** "No outcome prints on any Round 28 route" is read as the panel runs and the
    per-chunk / list / identity checks: `rust_shop_panel.py` prints counts and timing only on a Round 28 route
    (`scripts/rust_shop_panel.py:837`), and `chunk`, `lists-1`, `lists-2`, `identity-1a`, `smoke1` print gates, counts
    and hashes. The one-time `stage1` and `stage2` readouts print P, flips and trades after all gates pass, because
    they are the plan's looks (sections 5 and 7). On a gate failure they print redacted gate lines only.
18. **Stage 2 smoke and trade coverage.** Smoke 2 needs at least one executed B1 trade (else the supplement). The
    Stage 2 smoke (`smoke2 --route stage2`, 976200-976219) is a gates-only check, so it passes without a trade
    (`scripts/round28_check.py:745`). The thread should confirm this reading of section 7.
## Tests

Linux, `~/.cache/jdvenvs/py-rust023/bin/python`, nice 19, one process.

- Base 45016aa5c, no models in the worktree: `pytest tests/test_round27.py tests/test_shop25.py tests/test_shop26.py`
  -> 61 passed, 46 skipped, 3 failed (all three need the shop13c model manifest).
- Build, models linked read-only from `jobs/round27/run/runs` (games only on 963000 and 963020-963022, no B1):
  `pytest tests/test_round28.py tests/test_round27.py tests/test_shop25.py` -> **118 passed, 2 skipped** (the two
  smoke-2 B1 games), 12 min.
- Build, `pytest tests/test_round28.py` at commit 7 (models linked) -> **57 passed, 2 skipped**, 5 s.
- Build, no models: `pytest tests/test_shop26.py` -> 12 passed, 35 skipped, 1 failed (the base failure above).
- `round28_check.py lists-1 --out <scratch>`: pool 353 (Stage A 240, Stage B 113) on 254 deals = the two TSVs; skip 35
  (illegal 5, hash 30); 388 pairs (copy 1 130, copy 2 116, copy 3 142). `archive_pins.sha256` (15 files, each equal to
  `archive/round27/sha256.txt`) sha256 `1280e8232e06f0ab911b22072a6029d84c22391234c850bcff52db4cdfc9bbf8`;
  `stage1_list.txt` sha256 `4e0ab668f2e1e38d89b31c8795493306b2b7f95ba1296763f1a57699dbc37184`.
- Smoke-1 compare logic on the archive (ad hoc): the Mac smoke treatment equals itself; 963011 and 963013 pass the
  cross-arm compare with the Mac LH2RRAOa4 control; the 9 pairs with Ante 7-8 RR rows fail it; one changed rr_log
  field fails.

## Route checks (21 Nov, Linux, after the first report)

Run because the advisor's final review asked for the real route and every checker subcommand to be driven end to
end before the thread runs smoke 1. Scratch only; nothing here is a Round 28 result.

1. **Real control route.** `rust_shop_panel.py --agents shop13c_s1+ov2 --arms LH2RR78AOa4 --seed-offset 963000 --seeds
   2 --workers 2 --chunks 2 --round28-head ff95d458b...` at commit 6 (models linked read-only from `jobs/round27/run/runs`; link
   removed afterwards). 2 games, 197 s per game. `round28_check chunk --arm control --deals 963000 2 --copies 1 --route
   smoke`: all nine gates PASS. `smoke1` restricted to these two deals: gate `identity` PASS, 963000 against the Mac
   RR78 smoke record and 963001 against the Mac LH2RRAOa4 smoke control, every gameplay stream (the `complete` gate
   fails only for the 18 Mac deals not rerun). This stands in for the blast-radius proof that the RR / RR78 play path
   is unchanged: commit 6 plays RR78 identical to the Mac record, timing keys aside. The three play-path files
   (`replacement_rule.py`, `rust_scripted_shop.py`, `rust_shop_panel.py`) have an empty diff from commit 6 to the
   build head, so the result holds for the build head.
2. **963000 is a B1 trigger game for copy 1** (RR78's exit-23 firing stops on `floor`). A synthetic B1 out made from
   the control (arm renamed, `b1` identity block, zero `b1_*` fields, empty B1 streams) fails gate `exits` on 963000
   ("a trigger game without a b1_log eval row"), as it should. The synthetic checks below use 963001 (no trigger).
3. **smoke2** on the synthetic pair 963001: all gates PASS; exit 1 with "no B1 trade: supplement" (the coverage rule).
4. **stage1** (inputs stubbed to the one-pair list 963001 and its Mac record): all gates PASS, measures, go False
   (conditions 2 and 3: no flips, no trades), sizing record written (N 600, N_run 600). A second run refuses.
5. **Panel precheck with that record**, the pool stubbed so no game starts: the go-False record refuses; the same
   record set to go True admits `--round28-production 2` on 977000+600 (route stage2) and refuses 977000+601; with
   uncommitted play-path changes it refuses ("uncommitted changes to tracked gameplay files").
6. **lists-2 and stage2** (deals patched to 963001, copies to copy 1): the real `stage2_list` gives an empty list
   (sha256 of the empty file), schedule row with B1 out `-`, stage2 all gates PASS, route NOT SHOWN (inconclusive);
   with `stage2_list` stubbed to 963001 and a synthetic B1 out on the committed list, the same. Each stage2 readout
   refuses a second run.
7. **Real Stage 1 inputs** (`stage1_inputs`, not stubbed, on the real archive with `archive_pins.sha256` and
   `stage1_list.txt`): 1,803 Mac record games, 388 pairs, list sha256 `4e0ab668...`, every gate empty (the Mac
   record's new pin gate included, copies 1-3).
8. **INVALID branches.** `stage1` and `stage2` with a wrong `--build-head`: exit 1, only redacted `FAIL [pins]`
   lines (the out path, or `chunk 1`) and the gate summary, no P / flip / trade line, no sizing file; the stage2
   readout records route INVALID EVIDENCE.
9. **`chunk --list --route stage1`** with `--arm control` and `--arm b1` on the synthetic one-pair outs: all gates
   PASS. **`identity-1a`** on the synthetic control (inputs stubbed to the one-pair list): PASS.

**Review substitutes.** No separate blast-radius or review-diff sub-agent run was made. The blast radius was checked
by the R / RR / RR78 digest tests (1751dbea at reserve 0, 1a1ade4a, c0a5989a, 8c0bc928), the Round 27 and shop25
test suites with models (games on 963000, 963020-963022), and check 1 above. The diff was reviewed by the advisor tool
(Fable) twice; its findings 3-6 are commit 7.

## Commands for smoke 1 (Linux, the thread)

`H` = the pushed build head. Paths are examples; `lists-1` and the checker resolve relative paths against the repo
root, so give absolute paths.

```bash
H=$(git -C ~/personal_projects/balatro_rl rev-parse origin/round28)
cd ~/personal_projects/balatro_rl && git fetch origin && git worktree add --detach jobs/round28/run $H
# models: shop13c_s{1,2,3}/final.zip + manifest.json into jobs/round28/run/runs/jackdaw_0.2.3+scoreapi.597d581/,
# sha256 164f0d2c / e0a25f7e / 68de30e4 checked on arrival
cd jobs/round28/run && PY=~/.cache/jdvenvs/py-rust023/bin/python && O=~/personal_projects/balatro_rl/jobs/round28/out
$PY scripts/machine.py
$PY scripts/round28_check.py lists-1 --out $O/stage1          # commit archive_pins.sha256 + stage1_list.txt, log sha256s
nice -n 19 $PY -m pytest -q tests/test_round28.py tests/test_round27.py tests/test_shop25.py   # no B1 game
$PY scripts/rust_shop_panel.py --agents shop13c_s1+ov2 --arms LH2RR78AOa4 --seed-offset 963000 --seeds 20 \
    --workers 8 --chunks 8 --out $O/smoke1 --round28-head $H
$PY scripts/round28_check.py smoke1 --pins $O/stage1/archive_pins.sha256 --run $O/smoke1 --build-head $H \
    --out $O/smoke1.json
```

After smoke 1 passes (smoke 2, then Stage 1a):

```bash
$PY scripts/rust_shop_panel.py --agents shop13c_s1+ov2 --arms LH2RR78B1AOa4 --seed-offset 963000 --seeds 20 \
    --workers 8 --chunks 8 --out $O/smoke2 --round28-head $H
$PY scripts/round28_check.py smoke2 --control $O/smoke1 --treatment $O/smoke2 --deals 963000 20 --copies 1 \
    --build-head $H --out $O/smoke2.json
ROUND28_SMOKE2=1 nice -n 19 $PY -m pytest -q tests/test_round28.py -k smoke2
# supplement only if smoke2 has no B1 trade: both arms on --agents shop13c_s2+ov2 shop13c_s3+ov2 --seed-offset 963020
# --seeds 40, then smoke2 --deals 963020 40 --copies 2 3
L=$O/stage1/stage1_list.txt; LS=$(sha256sum $L | cut -d' ' -f1)
$PY scripts/rust_shop_panel.py --agents shop13c_s1+ov2 shop13c_s2+ov2 shop13c_s3+ov2 --arms LH2RR78AOa4 \
    --round28-production 1 --lh-deal-list $L --list-sha256 $LS --workers 8 --chunks 8 --out $O/stage1a --round28-head $H
$PY scripts/round28_check.py chunk --arm control --outs $O/stage1a --list $L --route stage1 --build-head $H
$PY scripts/round28_check.py identity-1a --pins $O/stage1/archive_pins.sha256 --list $L --rerun $O/stage1a \
    --build-head $H --out $O/identity_1a.json
# Stage 1b: the same panel line with --arms LH2RR78B1AOa4 --out $O/stage1b; chunk --arm b1; then once:
# round28_check.py stage1 --pins ... --list $L --rerun $O/stage1a --b1 $O/stage1b --build-head $H \
#     --out $O/stage1_readout.json --sizing-out $O/sizing.json
```

## Fix round 1 (21 Nov 2026): Sol's code review

Builder: Claude Opus 5.5 implementation sub-agent. Review: `advisor/round28_code_review_sol.md` (FIX REQUIRED at
`ec03b79dc`: 7 MUST-FIX, 4 SHOULD-FIX). Plan and clarification rows unchanged. No game was played on a pool, smoke-2,
Stage 2 or panel deal, and no B1 game anywhere: B1 ran only on the engine-shop-state fixtures, as before. **Smoke 1 must
be rerun at the new build head** (the play-path files changed; see "What changed on the play path").

### Finding -> commit -> regression test

Each test fails at `ec03b79dc` (run against a copy of the base scripts with the new test file) and passes at the new head.

| Finding | Commit | Test (`tests/test_round28.py`) |
|---|---|---|
| MUST-FIX 1: gate receipts; exact smoke sets | `bf3745c6c` | `test_precheck_gate_order_and_stage2_shape`, `test_receipt_written_by_the_checker_admits_the_route`, `test_stage2_chunk_partition_and_smoke_sets`, `test_smoke1_receipt_guard`; `test_cli_permission_table` (model) now refuses B1 smoke without a receipt |
| MUST-FIX 2: sizing hash, N / N_run, aligned 50-deal chunks, copies, the Mac | `bf3745c6c` | `test_sizing_record_shape` (`N_run=1` refused), `test_precheck_gate_order_and_stage2_shape` (one-copy and misaligned controls, two-chunk B1 list, Linux without an amendment refused), `test_stage2_chunk_partition_and_smoke_sets` |
| MUST-FIX 3: a named copy at worker entry; list bytes read once | `35608367c` | `test_worker_permission_table` (4 new rows with no copy), `test_precheck_parses_the_bytes_it_hashed` |
| MUST-FIX 4: `offers`; streams before content; both Mac references; 11/9 split | `88ada1069`, `982ea6282` | `test_offers_is_a_declared_stream`, `test_smoke1_references_pinned_and_split` (real archive; a changed RR-control model pin and a missing stream fail) |
| MUST-FIX 5: blinds_done vs blind rows; game end; Ante 8 Boss at 24 | `88ada1069` | `test_termination_and_boundary_from_the_records` (Sol's 23 -> 22 relabel and `dead_end` game end) |
| MUST-FIX 6: B1 validity from the evidence | `88ada1069`, `0261d0319` | `test_b1_validity_from_the_evidence`, 9 cases, each red at base (Sol's `scorer_fail` with `failed=0` and matching counters, inconsistent counts, step -1, event price, event ante, raw cash before the sale, open RR close, mislabelled RR close, b1_track ids), `test_b1_checks_pass_on_the_fixture_path` (the real `fire_b1` path: reroll then trade); count checks on the `fire_b1` fixture rows |
| MUST-FIX 7: per-copy sign-flip p | `88ada1069`, `0261d0319` | `test_per_copy_sign_flip`, `test_stage1_pass_path_writes_both_once` (printed and stored in the readout) |
| SHOULD-FIX 1: fixed, exclusive readout destinations | `e60a0cc75`, `0261d0319` | `test_stage1_official_destinations`, `test_stage1_pass_path_writes_both_once`, `test_stage2_readout_once_and_scorer_ceiling` |
| SHOULD-FIX 2: Stage 2 scorer ceiling INVALID, exit 1 | `e60a0cc75` | `test_stage2_readout_once_and_scorer_ceiling` |
| SHOULD-FIX 3: export of the descriptive panel after HELPS | `0fb51158a` | `test_panel_export_after_helps`, `test_panel_check_refuses_without_helps_or_games` |
| SHOULD-FIX 4: the B1 sale's own step | `64d8711d1` | `test_b1_close_of_an_rr_buy_and_b1_track` |

### What each fix does

1. **Receipts (MUST-FIX 1).** `round28_check` writes `X.receipt.json` beside the report `X.json`, once (`open(..., "x")`),
   only on PASS: `smoke1`, `smoke2` (PASS and at least one trade), `identity-1a` (binds the list sha256), the Stage 2
   smoke (`smoke2 --route stage2`, gate `stage2-smoke`, binds the sizing sha256) and `panel` (binds the verdict and the
   results sha256). Each holds gate, PASS, build head, binds, outs, their sha256 and the report's sha256.
   `rust_shop_panel.round28_receipt` validates one by path and logged sha256 (`--round28-receipt`, `--receipt-sha256`);
   the precheck requires: smoke1 before B1 on smoke deals (smoke 2 and its supplement), smoke2 before Stage 1a,
   identity-1a on the same list before Stage 1b, stage2-smoke on the same sizing record before a measured chunk. The
   B1-playing tests (`ROUND28_SMOKE2=1`) call the same validator against `git rev-parse HEAD` and fail without
   `ROUND28_SMOKE1_RECEIPT` / `ROUND28_SMOKE1_RECEIPT_SHA256`. `smoke2` has no `--deals` / `--copies` any more: smoke 2
   is exactly s1 x 963000-963019, with `--supplement` also s2, s3 x 963020-963059; the Stage 2 smoke exactly s1 x
   976200-976219. Smoke 1 already required exactly s1 x 963000-963019.
2. **Stage 2 binding (MUST-FIX 2).** One check, `rust_shop_panel.round28_n_run` (integer N, a multiple of 50, >= 600,
   N_run = min(N, 2000)), used by the panel and by `round28_check.stage2_deals`. `lists-2`, the Stage 2 smoke check and
   `stage2` read the sizing record once, require its sha256 to equal `--sizing-sha256`, and require every contributing
   manifest's `inputs.sizing_sha256` to equal it. `stage2` requires the counted chunks to be exactly the aligned 50-deal
   partition; `lists-2` takes the smoke or one aligned chunk. The panel admits a measured control only as one whole
   aligned chunk (`--seed-offset 977000 + 50 i --seeds 50`) on all three copies, a B1 launch only on a committed list
   inside one aligned chunk, one arm per launch. Empty-list chunks are unchanged. Stage 2 routes need the Mac; Linux
   needs a logged amendment (reading: a JSON file with `"round28_stage2_linux": true`, given by path and sha256 to the
   panel as `--round28-amendment` / `--amendment-sha256` and to the checker as `--amendment` / `--amendment-sha256`).
3. **Worker entry (MUST-FIX 3).** `round28_admits` admits nothing without a named copy; only the panel's preliminary
   range scan passes `any_copy=True`, and the per-job check names each copy as before. The precheck reads the list
   file once, hashes those bytes, parses the same bytes (`read_deal_list(..., text=)`), and the manifest records that
   hash (`round27_manifest(..., file_sha256=)`; Round 27's call is unchanged).
4. **Streams and Mac references (MUST-FIX 4).** `declared_streams` adds `offers` (Round 28's own list;
   `shop25_check.expected_streams` unchanged). Stream presence is checked on the Mac records too, and every identity and
   pair compare runs only when gate `streams` is empty. `smoke1_reference` pins both archived smoke jobs (RR78 record
   against RR78's recorded identity, RR control against RR's via `round27_check.pin_failures`; model, thresholds, Mac
   wheel) and requires the 11 / 9 split.
5. **Boundaries (MUST-FIX 5).** `boundary_failures` (gate `exits`, both arms): every RR firing's and B1's `blinds_done`
   equals the beaten blind rows whose `end_step` <= the firing's step. `termination_failures`: blind rows end only
   `beaten` / `lost`, the last blind row matches the win, `game_end` must be `won` / `lost` and agree with the run row
   (dead ends and truncations from any source are named), and an exit-23 game needs one Ante 8 Boss row at blind 24,
   index 24. Lists are derived only after these pass (`lists-2`, `stage1`).
6. **B1 from the evidence (MUST-FIX 6).** The fail-closed bit comes from `current_fail + preflight_fail + scorer_fail`
   (`failed_of`), the counts are checked against their attempts and the logged `failed` (`count_failures`); the cut is
   RR78's exit-23 firing entry + its rerolls (`cut_of`), required equal to B1's step and events_before, and used in
   `pair_failures` (never read from `b1_log`). `b1_event_failures`: each B1R event in the shop at Ante 8 at the row's
   price and dollars before; the sale event of the evaluated joker at the look's dollars, the buy event of the evaluated
   offer at its cost after the sale credit. Swap cash: raw dollars >= 0 before the sale, after the sale and at the end.
   `retention_failures`: the b1_track row names the evaluated sold / bought sids and keys at B1's entry step; an RR
   acquisition of the sold joker still open at the sale must close `removed_by=B1` at the sale's step; no other row
   may be closed by B1.
7. **Per-copy sign-flip (MUST-FIX 7).** Each copy's record carries `sign_flip` on its zero-filled integer differences
   by deal (exact for m <= 20, else the frozen Monte Carlo); the readout prints it per copy and per block.
8. **Fixed destinations (SHOULD-FIX 1).** `stage1` writes `stage1_readout.json` and `sizing.json`, `stage2` writes
   `stage2_readout.json`, all in `OFFICIAL_DIR` = `~/personal_projects/balatro_rl/jobs/round28/out`, created exclusively
   and only on PASS; `--out` / `--sizing-out` are gone; an existing official file refuses the run. A failure writes
   `OFFICIAL_DIR/diagnosis/<tool>_<UTC stamp>_<n>.json` (gates only), so a failed run never takes the official name and
   nothing has to be deleted. The sizing record stays fixed across Stage 2 launches through the stage2-smoke receipt.
9. **Scorer ceiling (SHOULD-FIX 2).** After all gates pass, `stage2` computes only the scorer failure rate first; above
   1% it writes a diagnosis with `status` and `route` INVALID EVIDENCE and the numerator / denominator, prints those two
   numbers, computes no measure and exits 1.
10. **Panel export (SHOULD-FIX 3).** `round28_check panel --panel OUT --verdict FILE --verdict-sha256 SHA --build-head H
    --out PANEL.json` validates the complete B1 panel (3 copies x 100000-100299, route `panel`, launched under that
    verdict, every game gate) and writes the `panel` receipt. `rust_shop_panel.py --agents <3 copies> --arms
    LH2RR78B1AOa4 --seed-offset 100000 --seeds 300 --record --record-from OUT/results.json --round28-head H
    --round28-verdict FILE --verdict-sha256 SHA --round28-receipt PANEL.receipt.json --receipt-sha256 SHA [--entry ...]`
    reads the results bytes once, checks them against the receipt and records through the existing exporter. Record
    from the same file the checker read (finalize the panel after recording).
11. **Sale step (SHOULD-FIX 4).** `B1Tracker.swapped_b1` closes the RR row at `step + len(rerolls)` (the sale). A
    b1_track row's `step` stays B1's firing entry, as an rr_track row's `step` is its firing's entry (docstring). RR's
    own retention is unchanged.

### What changed on the play path

AST comparison with `ec03b79dc`: `replacement_rule.py` only `B1Tracker.swapped_b1`; `rust_scripted_shop.py` only
`round28_admits`, `check_round28_deal`, `check_deal` (a new `any_copy` argument, default off); `rust_shop_panel.py`
`main` (the preliminary scan passes `any_copy=True`, the Round 28 flags, `--record-from` reuses the precheck's parsed
results), `read_deal_list` and `round27_manifest` (optional arguments, old paths unchanged), and the Round 28 precheck,
manifest and new Round 28 helpers. R `1a1ade4a`, RR `c0a5989a`, RR78 `8c0bc928` and B1 `34690350` digests unchanged
(`test_digests_unchanged_and_b1_block`).

**Supersedes.** This round replaces choice 15 (an existing `--out` refused) with fixed official destinations, and the
command forms in "Route checks" and "Commands for smoke 1" above (`smoke2 --deals / --copies`, `stage1 --out /
--sizing-out`, `stage2 --out`, `lists-2` without `--sizing-sha256`, Stage 1a / 1b and B1 smoke launches without a
receipt).

**Probe (no code change).** On the archived Round 27 record (1,803 games, 22,905 RR firings) every firing has
`ante == blinds_done // 3 + 1`. Relabelling the exit-23 firing of copy 1 deal 964019 (a trigger) to ante 7 fails gate
`exits`; relabelling its `firing_stop` to `cap5`, `cash_joker` or `illegal` fails gate `accounting` (RR78's existing
checks). With `blinds_done` now reconciled against the blind rows, none of the three trigger fields can be changed
without a gate failure, so no ante rule was added. The new termination, boundary, stream and Mac-reference checks were
run on all 1,834 archived games (13 raw outs, both smoke references): zero failures.

**Not yet run for real.** No changed `round28_check` subcommand has run on a real out at this head, and the B1 hook has
still never run in a game. Smoke 1 and smoke 2 at the new head are their first real execution. Any later head needs
smoke 1 and smoke 2 again (their receipts bind the head).

### Choices made here (closest reading; no rule changed)

19. Receipts sit beside their reports and are named from them (`smoke1.json` -> `smoke1.receipt.json`); give each run
    a new `--out` name (a second receipt for the same report refuses).
20. The Linux amendment's form (above) is this build's reading of "a logged amendment".
21. The precheck also limits every Round 28 route to the three frozen copies, and a measured Stage 2 launch to one arm.
22. Findings 4-7 landed in one checker commit (`88ada1069`), with a test each.
23. The precheck does not enforce smoke 2's pair set (the checker does, exactly); a B1 smoke launch needs the smoke1
    receipt.
24. `OFFICIAL_DIR` = `~/personal_projects/balatro_rl/jobs/round28/out` (the same home path on both machines) is this
    build's reading of "a fixed output destination per official readout".

### Tests (fix round 1)

Linux, `~/.cache/jdvenvs/py-rust023/bin/python`, nice 19, `taskset` 4 cores, one process.
- No models, final head: `pytest tests/test_round28.py` -> 83 passed, 5 skipped.
- Base `ec03b79dc` scripts with the final test file: 31 failed, 52 passed, 5 skipped. The 31 are the tests named in the
  table above (the 4 new `test_worker_permission_table` rows and the 9 finding-6 cases each red on their own) plus the
  three `fire_b1` fixture tests, which now also call the new `count_failures`.
- Models linked read-only from `jobs/round28/run/runs` (link removed afterwards; games only on 963000 and
  963020-963022, control arms, no B1), at `0fb51158a`: `pytest tests/test_round28.py tests/test_round27.py
  tests/test_shop25.py` -> **139 passed, 2 skipped** (the two smoke-2 B1 games), 12 min 11 s. The commits after
  `0fb51158a` change only `scripts/round28_check.py`, `tests/test_round28.py` and this report (no play-path file), so
  that run stands; `tests/test_round28.py` was rerun at the final head (above).

### Commands from smoke 1 (Linux, the thread), replacing the earlier block

`H` = the pushed build head (the commit adding this section). Use new out names: the smoke-1 unit at `ec03b79dc` used
`$O/smoke1`.

```bash
H=$(git -C ~/personal_projects/balatro_rl rev-parse origin/round28)
# job copy at $H as before (jobs/round28/run; models copied with sha256)
cd ~/personal_projects/balatro_rl/jobs/round28/run && PY=~/.cache/jdvenvs/py-rust023/bin/python
O=~/personal_projects/balatro_rl/jobs/round28/out; P=$O/stage1/archive_pins.sha256
nice -n 19 $PY -m pytest -q tests/test_round28.py tests/test_round27.py tests/test_shop25.py   # no B1 game
# smoke 1
$PY scripts/rust_shop_panel.py --agents shop13c_s1+ov2 --arms LH2RR78AOa4 --seed-offset 963000 --seeds 20 \
    --workers 8 --chunks 8 --out $O/smoke1b --round28-head $H
$PY scripts/round28_check.py smoke1 --pins $P --run $O/smoke1b --build-head $H --out $O/smoke1b.json
R1=$O/smoke1b.receipt.json; R1S=$(sha256sum $R1 | cut -d' ' -f1)          # log both
# smoke 2 (needs the smoke1 receipt)
$PY scripts/rust_shop_panel.py --agents shop13c_s1+ov2 --arms LH2RR78B1AOa4 --seed-offset 963000 --seeds 20 \
    --workers 8 --chunks 8 --out $O/smoke2b --round28-head $H --round28-receipt $R1 --receipt-sha256 $R1S
$PY scripts/round28_check.py smoke2 --control $O/smoke1b --treatment $O/smoke2b --build-head $H --out $O/smoke2b.json
ROUND28_SMOKE2=1 ROUND28_SMOKE1_RECEIPT=$R1 ROUND28_SMOKE1_RECEIPT_SHA256=$R1S nice -n 19 $PY -m pytest -q \
    tests/test_round28.py -k smoke2
# only if smoke2 printed "no B1 trade: supplement" (no receipt written): both arms on s2, s3 x 963020-963059
$PY scripts/rust_shop_panel.py --agents shop13c_s2+ov2 shop13c_s3+ov2 --arms LH2RR78AOa4 --seed-offset 963020 \
    --seeds 40 --workers 8 --chunks 8 --out $O/supp_ctrl --round28-head $H
$PY scripts/rust_shop_panel.py --agents shop13c_s2+ov2 shop13c_s3+ov2 --arms LH2RR78B1AOa4 --seed-offset 963020 \
    --seeds 40 --workers 8 --chunks 8 --out $O/supp_b1 --round28-head $H --round28-receipt $R1 --receipt-sha256 $R1S
$PY scripts/round28_check.py smoke2 --control $O/smoke1b $O/supp_ctrl --treatment $O/smoke2b $O/supp_b1 --supplement \
    --build-head $H --out $O/smoke2s.json
R2=$O/smoke2b.receipt.json   # or $O/smoke2s.receipt.json after a supplement
R2S=$(sha256sum $R2 | cut -d' ' -f1)
# Stage 1a (needs the smoke2 receipt)
L=$O/stage1/stage1_list.txt; LS=$(sha256sum $L | cut -d' ' -f1)
$PY scripts/rust_shop_panel.py --agents shop13c_s1+ov2 shop13c_s2+ov2 shop13c_s3+ov2 --arms LH2RR78AOa4 \
    --round28-production 1 --lh-deal-list $L --list-sha256 $LS --workers 8 --chunks 8 --out $O/stage1a \
    --round28-head $H --round28-receipt $R2 --receipt-sha256 $R2S
$PY scripts/round28_check.py chunk --arm control --outs $O/stage1a --list $L --route stage1 --build-head $H
$PY scripts/round28_check.py identity-1a --pins $P --list $L --rerun $O/stage1a --build-head $H --out $O/identity_1a.json
RI=$O/identity_1a.receipt.json; RIS=$(sha256sum $RI | cut -d' ' -f1)
# Stage 1b (needs the identity-1a receipt on the same list)
$PY scripts/rust_shop_panel.py --agents shop13c_s1+ov2 shop13c_s2+ov2 shop13c_s3+ov2 --arms LH2RR78B1AOa4 \
    --round28-production 1 --lh-deal-list $L --list-sha256 $LS --workers 8 --chunks 8 --out $O/stage1b \
    --round28-head $H --round28-receipt $RI --receipt-sha256 $RIS
$PY scripts/round28_check.py chunk --arm b1 --outs $O/stage1b --list $L --route stage1 --build-head $H
# once: writes $O/stage1_readout.json and $O/sizing.json (fixed), or a diagnosis under $O/diagnosis/
$PY scripts/round28_check.py stage1 --pins $P --list $L --rerun $O/stage1a --b1 $O/stage1b --build-head $H
```

Stage 2 (Mac), for reference: `S=<committed sizing.json>`, `SS` its logged sha256. The Stage 2 smoke runs `--round28-
production 2 --round28-sizing $S --sizing-sha256 $SS` on 976200 + 20 (control) and on the full smoke list (B1), then
`smoke2 --route stage2 --sizing $S --sizing-sha256 $SS --platform mac` writes the `stage2-smoke` receipt. Each measured
chunk: the control on all three copies with `--seed-offset 977000+50i --seeds 50` and that receipt; `lists-2 --control
OUT --deals START 50 --sizing $S --sizing-sha256 $SS`; B1 on the committed list with the same receipt; once at the end
`stage2 --schedule chunks.tsv --sizing $S --sizing-sha256 $SS --build-head $H` (fixed `stage2_readout.json`).

## Fix round 2 (21 Nov 2026): Sol's code review, round 2

Builder: Claude Opus 5.5 implementation sub-agent. Review: `advisor/round28_code_review_sol_r2.md` (FIX REQUIRED at
`4d8abaa66`: 4 new must-fix findings, 1 should-fix). Plan and clarification rows unchanged. No game was played on a pool,
Stage 2 or panel deal, and no B1 game anywhere. **Smoke 1 must be rerun at the new build head**: the smoke1 receipt now
binds the platform and the smoke 1 out, and smoke 2 needs that receipt.

### Finding -> commit -> regression test

Each test was red at `4d8abaa66` with the new test file and passes at the new head.

| Finding | Commit | Test (`tests/test_round28.py`) and Sol's probe |
|---|---|---|
| 1: smoke 1 and smoke 2 are the Linux cross-machine smoke | `c2f08d5b9` | `test_smoke1_is_the_linux_smoke`: the 20 smoke games assembled from the archived Mac references under a Mac manifest pass every gate. At base `smoke1 --platform mac` exits 0 with a receipt; now it is refused (exit 2), and the same out fails pins under Linux. `test_smoke2_control_is_smoke1s_linux_out`: no smoke1 receipt, a Mac receipt, `--platform mac` and a control out other than the bound one each fail. The precheck and CLI tables and the B1-test guard now need a Linux receipt |
| 2: a measured chunk's B1 needs lists-2's receipt | `dd33bef76` | `test_lists2_measured_chunk_receipt`: lists-2 without the Stage 2 smoke receipt (exit 0 at base) is refused; a control launched under another receipt fails; the stage2-chunk receipt's binds; the precheck refuses a measured B1 launch on the Stage 2 smoke receipt alone, which the old precheck and CLI tables listed as OK, and refuses a wrong machine, sizing, chunk start or list |
| 3: RR firings anchored to AO; cash_joker needs Bull or Bootstraps | `87c30bc22` | `test_rr_firings_anchor_to_ao_and_cash_joker_holds` on archived s1 966020 (B01): the firing moved from step 173 to 165 with 22 blinds passes at base, as does the floor stop relabelled `cash_joker` with its counters; both now fail exits, as does a dropped `ao_log` |
| 4: preflights need a scored current board | `906c8bcb1` | `test_b1_preflights_need_a_scored_current_board`: Sol's `current_fail` look with 100 preflights and matching counters (scorer rate 1/101) passes at base and now fails exits; the eligible-pair reconciliation |
| Should-fix: official paths refused as caller outputs | `9feb9ee5f` | `test_official_paths_refused_as_caller_outputs`: `lists-2 --out` on each official name wrote the file at base; now refused before any work; `no_receipt_yet` and `write_doc` refuse them |

### What each fix does

1. `smoke1` and `smoke2 --route smoke` refuse `--platform mac` (Linux is the default). The smoke1 receipt binds
   `{"platform": "linux", "control_sha256": <smoke 1 out's results sha256>}`. `smoke2 --route smoke` needs
   `--smoke1-receipt` and `--smoke1-receipt-sha256`, validated by `rust_shop_panel.round28_receipt` for gate smoke1 at
   the build head bound to Linux. Its 20 original control games (s1 963000-963019) must come from the out whose sha256
   the receipt binds (pins gate). The smoke2 receipt records the smoke1 receipt's sha256. In `rust_shop_panel`, the smoke
   deals 963000-963059 run on Linux only, and B1 there needs `receipt("smoke1", platform="linux")`. The Stage 2 smoke
   (`smoke2 --route stage2`) keeps the Mac, or Linux with the logged amendment.
2. On a measured chunk, `lists-2` needs `--stage2-smoke-receipt` and `--stage2-smoke-receipt-sha256` (gate
   stage2-smoke, build head, this sizing record), and its control's manifest must name that receipt
   (`inputs.receipt_sha256`). After the control passes, it writes the list and then `<list>.receipt.json`, gate
   `stage2-chunk`, binding `machine`, `sizing_sha256`, `chunk_start`, `control_sha256` and `list_sha256`. The panel's
   measured B1 precheck needs that receipt for its own machine, sizing record, chunk and list hash. A measured control
   still needs the stage2-smoke receipt. An empty list is still a completed control-only chunk. Its receipt is written
   but no B1 launch uses it.
3. `anchor_failures` runs in the exits gate for both arms, through `game_gates`. That covers lists-2's control
   validation before any list is derived, and every readout. For each RR firing there must be exactly one `ao_log` row
   at the same visit and ante. Its step must equal the RR entry step plus the executed steps: one per reroll, 2 for a
   swap, plus the row's `b1_steps` at B1's exit (the B1 log's visit and ante). A `cash_joker` stop needs `held_bull` +
   `held_bootstraps` > 0 on the firing's last eval row. A missing `ao_log` or field is a failure, not a crash.
4. `preflight_failures`, called by `count_failures` on every B1 eval row: when `current_attempt` is 0 or `current_fail`
   is 1, there are no preflights. Otherwise `preflight_attempts` equals `pairs_legal` minus the `inel_*` counts. These
   are the eligible pairs `replacement_rule.evaluate` pre-flights once each.
5. `caller_output` refuses the three resolved official paths (`OFFICIAL_DIR` read at call time). It runs in
   `no_receipt_yet` (smoke1, smoke2, identity-1a, panel, measured lists-2), at the start of lists-2, and in `write_doc`.
   `stage1` and `stage2` keep exclusive creation.

### Archive checks (zero failures)

`round28_check`'s own functions, run on every archived Round 27 out (`archive/round27/from_mac/*/results.json*`; 2,714
RR78 games, 2,768 RR games):
- `anchor_failures`: 30,331 RR78 firings (17,642 with rerolls, 3,357 with a swap, 6,691 cash_joker stops) and 18,996 RR
  firings (11,445 with rerolls, 2,276 with a swap, 2,755 cash_joker stops). 0 failures.
- `preflight_failures` on all 101,039 RR / RR78 eval rows (43,153 with current_attempt 0, 57,886 scored). 0 failures.
- `game_gates` as the control arm on all 2,714 RR78 games. 0 failures in every gate, so lists-2 will not refuse a valid
  control.
- Sol's two mutations on s1 964033 (stageA_treatment; exit-23 floor stop at step 176, 23 blinds, no reroll): unchanged,
  no gate fails. With step 172 and 22 blinds, exits fails because AO's entry is 176. With the stop relabelled
  `cash_joker`, exits fails because no Bull or Bootstraps is recorded.

### Limits (not exactly as asked, or resting on the code)

- The archive has no `current_fail` eval row. The finding 4 rule for that branch rests on reading
  `replacement_rule.evaluate`, which returns at a current-board failure before any pre-flight.
- No archived game has a B1 step. The B1 term of the AO anchor (AO's entry = RR entry + RR steps + B1 steps) comes from
  the live order in `rust_scripted_shop` (RR, then B1, then AO at the same exit). Smoke 2 is the first real exercise of
  it.
- Finding 4's reconciliation can still be met by inflating `pairs_legal` together with the preflights. A bound such as
  `pairs_legal <= n_jokers x n_offers` was not added. The review did not ask for it, and the B1 fixtures do not record
  those fields.
- Finding 1's "Stage 1 smoke routes" is read as the smoke deals 963000-963059 (smoke 1, smoke 2, the supplement).
  Stage 1a / 1b launches are unchanged.
- The smoke1 receipt binds the results bytes of the smoke 1 out. `scripts/finalize_panel.py` on that out before smoke
  2's check changes the hash and fails smoke 2's pins.

### What changed on the play path

Nothing. `replacement_rule.py` and `rust_scripted_shop.py` are unchanged since `4d8abaa66`. In `rust_shop_panel.py`,
only `round28_precheck` changed (admission, before any worker). R `1a1ade4a`, RR `c0a5989a`, RR78 `8c0bc928` and B1
`34690350` are unchanged (`test_digests_unchanged_and_b1_block`).

### Tests (fix round 2)

Linux, `~/.cache/jdvenvs/py-rust023/bin/python`, nice 19, `taskset` 4 cores, one process, the smoke-2 variables unset.
- Red at base: the six new tests, run in this worktree with the `4d8abaa66` scripts and the new test file, gave 6
  failed. Each failure is Sol's probe passing (smoke1 `--platform mac` exit 0; smoke2 without the smoke1 receipt
  exit 0; measured lists-2 without the Stage 2 smoke receipt exit 0; the archived 165 / 22 relabel with no exits
  failure; the `current_fail` look with 100 preflights with no failure; lists-2 writing `stage1_readout.json`).
- Models linked read-only from `jobs/round28/run/runs` (link removed afterwards). The only games were the existing
  control-arm tests in `test_round27` and `test_shop25`: R / RR / RR78 on 963000 and 963020-963022, no B1. At
  `9feb9ee5f`, `pytest tests/test_round28.py tests/test_round27.py tests/test_shop25.py` gave **154 passed, 2 skipped**
  (the two smoke-2 B1 games) in 13 min 4 s.
- The final commit wraps long lines in `round28_check.py`, a docstring in `rust_shop_panel.py` and three test lines.
  At the final head, `pytest tests/test_round28.py` gave **92 passed, 2 skipped**.

### Commands from smoke 1 (Linux, the thread), replacing the Fix round 1 block

`H` = the pushed build head (the commit adding this section). Use new out names (`smoke1c`, `smoke2c`), because earlier
units used `smoke1` and `smoke1b`. Do not finalize `$O/smoke1c` before smoke 2's check.

```bash
H=$(git -C ~/personal_projects/balatro_rl rev-parse origin/round28)
# job copy at $H as before (jobs/round28/run; models copied with sha256)
cd ~/personal_projects/balatro_rl/jobs/round28/run && PY=~/.cache/jdvenvs/py-rust023/bin/python
O=~/personal_projects/balatro_rl/jobs/round28/out; P=$O/stage1/archive_pins.sha256
nice -n 19 $PY -m pytest -q tests/test_round28.py tests/test_round27.py tests/test_shop25.py   # no B1 game
# smoke 1 (Linux only)
$PY scripts/rust_shop_panel.py --agents shop13c_s1+ov2 --arms LH2RR78AOa4 --seed-offset 963000 --seeds 20 \
    --workers 8 --chunks 8 --out $O/smoke1c --round28-head $H
$PY scripts/round28_check.py smoke1 --pins $P --run $O/smoke1c --build-head $H --out $O/smoke1c.json
R1=$O/smoke1c.receipt.json; R1S=$(sha256sum $R1 | cut -d' ' -f1)          # log both
# smoke 2 (Linux; needs the smoke1 receipt at launch and at the check)
$PY scripts/rust_shop_panel.py --agents shop13c_s1+ov2 --arms LH2RR78B1AOa4 --seed-offset 963000 --seeds 20 \
    --workers 8 --chunks 8 --out $O/smoke2c --round28-head $H --round28-receipt $R1 --receipt-sha256 $R1S
$PY scripts/round28_check.py smoke2 --control $O/smoke1c --treatment $O/smoke2c --build-head $H --out $O/smoke2c.json \
    --smoke1-receipt $R1 --smoke1-receipt-sha256 $R1S
ROUND28_SMOKE2=1 ROUND28_SMOKE1_RECEIPT=$R1 ROUND28_SMOKE1_RECEIPT_SHA256=$R1S nice -n 19 $PY -m pytest -q \
    tests/test_round28.py -k smoke2
# only if smoke2 printed "no B1 trade: supplement" (no receipt written): both arms on s2, s3 x 963020-963059
$PY scripts/rust_shop_panel.py --agents shop13c_s2+ov2 shop13c_s3+ov2 --arms LH2RR78AOa4 --seed-offset 963020 \
    --seeds 40 --workers 8 --chunks 8 --out $O/supp_ctrl --round28-head $H
$PY scripts/rust_shop_panel.py --agents shop13c_s2+ov2 shop13c_s3+ov2 --arms LH2RR78B1AOa4 --seed-offset 963020 \
    --seeds 40 --workers 8 --chunks 8 --out $O/supp_b1 --round28-head $H --round28-receipt $R1 --receipt-sha256 $R1S
$PY scripts/round28_check.py smoke2 --control $O/smoke1c $O/supp_ctrl --treatment $O/smoke2c $O/supp_b1 --supplement \
    --build-head $H --out $O/smoke2s.json --smoke1-receipt $R1 --smoke1-receipt-sha256 $R1S
R2=$O/smoke2c.receipt.json   # or $O/smoke2s.receipt.json after a supplement
R2S=$(sha256sum $R2 | cut -d' ' -f1)
# Stage 1a (needs the smoke2 receipt)
L=$O/stage1/stage1_list.txt; LS=$(sha256sum $L | cut -d' ' -f1)
$PY scripts/rust_shop_panel.py --agents shop13c_s1+ov2 shop13c_s2+ov2 shop13c_s3+ov2 --arms LH2RR78AOa4 \
    --round28-production 1 --lh-deal-list $L --list-sha256 $LS --workers 8 --chunks 8 --out $O/stage1a \
    --round28-head $H --round28-receipt $R2 --receipt-sha256 $R2S
$PY scripts/round28_check.py chunk --arm control --outs $O/stage1a --list $L --route stage1 --build-head $H
$PY scripts/round28_check.py identity-1a --pins $P --list $L --rerun $O/stage1a --build-head $H --out $O/identity_1a.json
RI=$O/identity_1a.receipt.json; RIS=$(sha256sum $RI | cut -d' ' -f1)
# Stage 1b (needs the identity-1a receipt on the same list)
$PY scripts/rust_shop_panel.py --agents shop13c_s1+ov2 shop13c_s2+ov2 shop13c_s3+ov2 --arms LH2RR78B1AOa4 \
    --round28-production 1 --lh-deal-list $L --list-sha256 $LS --workers 8 --chunks 8 --out $O/stage1b \
    --round28-head $H --round28-receipt $RI --receipt-sha256 $RIS
$PY scripts/round28_check.py chunk --arm b1 --outs $O/stage1b --list $L --route stage1 --build-head $H
# once: writes $O/stage1_readout.json and $O/sizing.json (fixed), or a diagnosis under $O/diagnosis/
$PY scripts/round28_check.py stage1 --pins $P --list $L --rerun $O/stage1a --b1 $O/stage1b --build-head $H
```

Stage 2 (Mac), for reference. `S` is the committed sizing.json and `SS` its logged sha256.
1. The Stage 2 smoke runs as before. `smoke2 --route stage2 --sizing $S --sizing-sha256 $SS --platform mac` writes the
   `stage2-smoke` receipt `RS`, with logged sha256 `RSS`.
2. Each measured chunk starts with its control on all three copies (`--seed-offset 977000+50i --seeds 50`) with
   `--round28-receipt $RS --receipt-sha256 $RSS`.
3. Then `lists-2 --control OUT --deals START 50 --sizing $S --sizing-sha256 $SS --build-head $H --out LIST
   --stage2-smoke-receipt $RS --stage2-smoke-receipt-sha256 $RSS` writes `LIST` and `LIST`'s stage2-chunk receipt
   (`<list stem>.receipt.json`).
4. B1 runs on `LIST` with `--round28-receipt <that receipt> --receipt-sha256 <its sha256>`.
5. Once at the end, `stage2 --schedule chunks.tsv --sizing $S --sizing-sha256 $SS --build-head $H` writes the fixed
   `stage2_readout.json`.
