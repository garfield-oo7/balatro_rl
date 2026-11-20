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
