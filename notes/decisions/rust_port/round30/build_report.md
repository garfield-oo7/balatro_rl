# Round 30 build report: DC arm, Python reroll route, routes, checker and tests (built; ready for code review)

The build child (Opus 5.5, high, pstack poteto-mode) worked on branch `t3/round30-shop-build`, starting from `9d33d6b52`, on 23 Nov 2026.
It followed `build_brief.md` v2 against the frozen plan `round30_plan.md` v4 (sha256 `8484b832…`) as amended by A1
(`amendment_A1.md`, IN EFFECT, sha256 `33b514f4…`). Where A1 and the plan differ, A1 wins.

**Result.** Every plan section 11 item is built and tested. Baseline integrity holds. The deviations and the decisions
the plan's text left open are listed under "Deviations and open points" below. None was made silently. The build
played no game on 983000-985999 or 953000-955999. It trained nothing and played no panel or verdict game. Agent games ran only on spent deals 980000-980999 and probe deal 988006.

## First attempt (history)
The first build child stopped before any edit (23 Nov 2026, 09:05 SGT). Plan section 4 put the scripted RerollBoss in
`native/`, but Round 30's games never run on `native/`. The panel route is the Python stack: `make_env`, then
`CompatGymEnv` over the jackdaw wheel. Any `native/` edit would also change the obs v2 digest that section 11 pins.
Its prototype (`build_stop/proto_reroll.py`, probe deal 988006) showed that a one-call Python scripted step works
without touching either file. The council adopted that route as amendment A1.

**A1.7 disclosure: the facts stage made a premise error.** `round30/facts/trackD.md:152-156` (build item 6) and the
`round30_f2_probe.py` docstring both said that the production route was the native table ("the native table drops
action type 21"). F2 ran on a raw jackdaw `Game`, so it never met the panel's wrapper stack. The native table is the
training route. The panel's table that drops types 21 and 22 is `compat_env.py` `SKIPPED_TYPES`. A1 moves the route
into `scripts/dc_rule.py`, outside `native/` and `V2_SOURCES`.

## Where each plan item lives

| Item (brief / plan section 11) | Code |
|---|---|
| 1. Reroll route (A1.1, A1.4) | `scripts/dc_rule.py:216` `reroll_step`: temporary `FactoredAction(21)`, `_max_steps` + 1, `rw.scripted`, step at the top of the stack, `finally` cleanup, `len(table) < MAX_ACTIONS` asserted. `:255` `boss_precheck` (3.2 predicate first, then `type_mask[21]` read lazily; a false flag is a logged gate failure). `:270` `reroll`, which returns the stepped observation (A1.2) to the network. `:149` `d6_failures` (isolated enumeration, RNG state unchanged). `:188` `d7b_diff`. Play loop: `rust_scripted_shop.py:1724` (`steps += 1`, `dc_steps`, trace, DC exec label, `obs`/`table`/`snap`/`mask` replaced). |
| 2. Rule DC (3.1-3.4, 3.6, A1.3) | `dc_rule.py:78` `qualifies` (one predicate: slot legal, not owned, cash ≥ $25 + $10). `:92` `owns_dc`, `:98` `reroll_due` (Ante 8 Boss on deck, listed boss). `:289` `mask_retcon`. `:303` `hide` / `:312` `with_bit` (column `G_VOUCHERS + index` from the voucher order, `:50`). `:321` `PolicyView` (every `predict` sees the hidden bit; the diagnostic runs under the `isolation_state` assert). `:345` `Tracker` (events, gate failures, D4 live checks, per-game block `:497`). |
| 3. `rust_scripted_shop.py` | ARMS `:136` `LHF2RR78DCAOa4` = `LHF2RR78AOa4` + `dc=True` (`ao=True` kept). `ROUND30_ARMS` `:467`, `ROUND30_RESERVED` `:468`, `ROUND30_HELD` `:469`, `ROUND30_ROUTE_ARMS` `:472`, `round30_admits` `:497` (a held deal needs the amendment hash), `check_round30_deal` `:517`, `check_deal` `:531`. `VoucherSlot` `:551`, `round30_entry` `:572`. Controller `dc_tracker` `:1061` (imports `dc_rule` only for a DC arm). Hooks: reroll pre-check `:1724`, Retcon mask `:1752`, purchase `:1767`. 3.5 row invariant asserted in `round30_fields` `:2186`. Executed-action label `:2180`. |
| 4. `rust_shop_panel.py` routes | `exec_row` `:124`, `R30_STREAMS` `:171`, `--round30-*` flags `:816` (`ROUND30_FLAGS` `:1672`; mutually exclusive with every other round's flags `:838`, `:1832`). Frozen list hashes `ROUND30_LISTS` `:1686`. Sizing gate `round30_n_off` `:1719`. Schedule `:1737` / `:1759`. Reassignment `:1780`. Precheck `:1807`: smoke, A, B and panel; receipts; council confirmation; 7.6 (ii) amendment; the control holds all three copies; the treatment needs the chunk-control receipt; the panel needs the HELPS readout and receipt. Launch check `:1938` (Stage A on the Mac, the platform wheel, model pins, thresholds). `--record-from` precheck `:1965`. Manifest `:1994` (route tag, admission sha256, input hashes, `dc_rule` / recorder / v2 digests). Counts-and-timing-only end summary `:952`. |
| 5. `boss_list.py` | `agreement(..., substitutions)` `:181` (a verified DC substitution counts as `substituted`, not as a disagreement). `cached` `:152`: the committed, pinned list for 983000-985999 (`ROUND30_LIST_SHA256` `:138`, file `round30/boss_list_983000_985999.tsv`, sha256 `c2986f76…`; engine == replica on all 3,000 deals). |
| 6. `finalize_panel.py` | `:68`: a Round 30 list output needs its committed list (as Round 29). |
| 7. `round30_check.py` | Reference world `:109`, eligibility `:180`, lists `:203` / `:215` / `:246`. Per-game gates: accounting with the 3.5 invariant `:342`, dc and substitutions `:387`, 5.3 prefix (archive and live forms) `:491`, end to end `:533`, Mac vs Linux `:551`, manifest `:604`, `arm_checks` `:639`. Smoke `:727`. Stage A measures `:878`, regions on exact M `:966`, `c`/`c0` from the archive `:1002`, `stage-a` `:1028`, the 7.6 (ii) `sizing` step `:1112`. Schedule `:1196` / `:1237`, screen check `:910`, exact M `:948`, hours `:954`. Stage B context `:1256`, list check `:1303`, chunk control `:1327`, treatment list `:1355`, pair gates `:1369`, chunk `:1406`, `lists-b` `:1442`, `chunk` `:1473`. Sign flip `:1500`, measures `:1558`, verdict `:1595`, `stage-b` `:1609`. Panel `:1694`, boss list `:1717`. |
| 8. Tests | `tests/test_round30.py` (33 tests: D1-D7b, section 11's rule cases, permissions, the real-game gate test, the CLI manifest test). `tests/test_round30_check.py` (26 tests: checker fixtures, schedule, sizing, verdict, wiring, the 7.6 (ii) path). `tests/test_ao_rule.py` scans `ROUND30_ARMS`, `ROUND30_ROUTE_ARMS`, `round30_check` CTRL/TREAT/R29_CTRL and `ROUND30_A_LIST`. |
| 9. Committed inputs | `round30/stageA/pairs.tsv` (533 rows: 186 / 177 / 170; 386 offered deals; 51 F4 reroll-qualified, 13 / 13 / 25). `round30/lists/` smoke (24), smoke extension (6), Stage A treatment (533), skip (30), rerun (36), hashes pinned in `ROUND30_LISTS`. The control golden reference is `round30/build/control_golden_ref.json`. |

## Tests (Linux, at code head `cb66469d7`; the report commit adds no code)
See "Final test run" at the end for the counts.

What the tests show, beyond the unit cases:
- **The checker on real games.** `test_real_games_pass_every_unstubbed_checker_gate` plays copy 1 on spent deal 980066 in both arms. Nothing is stubbed.
  - The DC game buys at Ante 8 visit 21 and rerolls Amber Acorn to Crimson Heart.
  - Both games pass the stream, accounting, honesty, dc and pin gates. The pins match Round 29's recorded identity.
  - The treatment passes the 5.3 prefix comparison against the archived Round 29 world and against the live control.
  - The control equals the archive end to end and passes the 8.3 list check. The crash dir stays empty. D7b found no other differences.
  - This test found one real bug, fixed in `cb66469d7`: the Round 29 archive has no Round 30 streams, so every archive end-to-end comparison would have failed. That covers Stage A's control rerun and skip check, and the smoke's non-qualified pairs.
- **The CLI and the manifest.** A Round 30 smoke launch through `rust_shop_panel.main` writes the manifest that `round30_check.manifest_failures` and `admission_sha256` accept. The control arm and a wrong list are refused before any manifest.
- **The readout and the panel route.** `stage-b` writes a HELPS readout and a `helps` receipt that the panel precheck accepts. The precheck refuses another verdict, offset, arm, copy set, head or receipt.
- **The 7.6 (ii) path end to end.** The test runs, in order: the pending record, the dated amendment, `sizing`, the council region, the two-block schedule, `b_context`, and the Stage B precheck for a second-block control chunk.
- **The control golden states.** On the Round 30 route with logging on, the control states equal the frozen reference from `9d33d6b52` (`test_d1_control_golden_states_equal_the_frozen_reference`).

## Integrity checks (A1.5)
- `git diff f6b0baa46 HEAD` shows 0 lines for `native/`, `lookahead_hand_rule.py`, `lhf_rule.py`, `rust_baselines.py`, `obs_compat.py`, `blind_recorder.py`, `crash_capture.py` and every `V2_SOURCES` file. A test asserts this (D1).
- `public_view.digest()` = `7d6e2895…` (frozen).
- The RR78 digest (`8c0bc928…`) and the LHF module digest (`36fd7ed3…`) in the live identity equal Round 29's recorded ones. The D1 test and the real-game pin check both assert this.
- The control golden network states are unchanged (see the last item under "Tests").

## Deviations and open points (none silent)
1. **`tests/test_round29.py`.** Two assertions now expect the LHF arm set `(LHF2RR78AOa4, LHF2RR78DCAOa4)`. They are `test_identity_block…` and `test_hooks_are_inert_for_every_other_arm`. The DC arm is an LHF arm by construction (`LHF2RR78AOa4` + `dc`). The tests' intent ("only the LHF arms carry LHF") is unchanged.
2. **"Control code path byte-identical."** The control's decisions and states are identical, as the golden check shows. The control's source path gains logging, and only under a Round 30 admission:
   - the `dc_entries` and `dc_exec` streams;
   - the executed-action label.

   Without a Round 30 admission, nothing changes. `test_round29` passes. The `dc_rule` module is never imported for the control (a test checks this).
3. **The streams `arm_streams` declares for the control depend on the environment.** It declares the Round 30 streams for the control when the Round 30 admission is set, which is true inside workers only. The checker does not depend on this: it requires the Round 30 streams itself and fills the archive side for archive comparisons.
4. **The panel route** is chosen by `--round30-verdict` / `--round30-verdict-sha256`, as in Round 29. There is no `--round30-production panel` choice. The brief's "smoke|A|B|panel" is met as four routes.
5. **The 983000-985999 boss list.** It was generated with `boss_list.py`'s two methods:
   - the replica;
   - the engine, which runs `Game.new` and then `CashOut` from edited "boss defeated" snapshots.

   No hand was played and no agent was involved. Plan section 6 calls this a "no-play" list and requires it. It does touch the reserved block's seeds through the engine. Track D's unplayed scan looks for played outputs, so this leaves no trace.
6. **Schemas the plan names but does not spell out.** The checker defined each of these; the council may wish to confirm them:
   - **The 7.6 (ii) amendment.** Keys: `tool` "round30 amendment 7.6 (ii)", `N_off`, `sizing_sha256`, `logged` (date), `f1_list_sha256` (the second block's F1 list) and `checks_pass`.
     - The `sizing_sha256` key holds the **pending** sizing record's sha256.
     - To avoid a hash cycle, the amendment binds the pending record. The final record comes from the new `round30_check.py sizing` step and binds both the pending record and the amendment. `rust_shop_panel` checks the same chain.
     - Before this fix, the two files each needed the other's hash. The advisor caught this.
   - **The schedule TSV.** `# key value` lines, then `chunk/block/machine/offered/screen`.
   - **The chunks table.** `chunk, machine, control_out, treatment_out, list_file, list_sha256, receipt, receipt_sha256, status [, reassignment, reassignment_sha256]`.
   - **The council confirmation.** `{"round30_stageB_N_off": N, "sizing_sha256": …}`.
   - **The reassignment record.** As in Round 29.
   - **The all-deal scope.** The union of each block's range from its first to its last scheduled offered deal (the same range as the screen check).
7. **The sign-flip p-value** is two-sided with the +1 correction, and runs in batches of 10,000 (seed 20261130).
8. **When HARM and HURTS both hold,** `verdict` is HARM and `labels` lists both (8.6.4).
9. **Inputs the thread supplies to `stage-a`.**
   - `--wall-seconds`, the Stage A wall time, which feeds the wall factor.
   - `--active-hours`, which feeds S3.
   - `--crash-dir`, which is required on `smoke` (A1.6).
10. **The second block's boss list** (if 7.6 (ii) is used) is computed live by `cached` with both methods. The amendment commits that list, but the checker does not yet read it from there. The list is report-only, and substitutions are checked against the live list.
11. **Honesty 5** requires a reminder to the owner before the first Stage B game. This is left to the thread. The code does not gate on it.
12. **Minimum test item 1** says "on the Mac". The brief allows Linux only, so all tests ran on Linux. Minimum test item 2 (the real-job smoke) is the thread's 7.1 smoke.
13. **No subagents were started.** These are T3 child rules; poteto-mode's own rules did not require any for this build.
14. **`c` and `c0`** (7.6) come from the archived world's Mac checkpoint seconds: 1,158 offered and 1,842 non-offered games, means 103.0 s and 103.0 s. They are scaled by the Stage A control rerun's ratio when that ratio is above 1.

## What the thread does next
1. Fresh Sol code review of the build head (plan section 11).
2. Merge.
3. Run the 7.1 smoke on the Mac and Linux, each with its own `BALATRO_CRASH_DIR`.
4. Run `round30_check.py smoke`.
5. Stage A follows.

## Final test run (Linux, code head `cb66469d7`, serial pytest, `nice -n 10`)

| Suite | Result |
|---|---|
| `tests/test_round30.py` + `tests/test_round30_check.py` + `tests/test_ao_rule.py` | 70 passed (33 + 26 + 11), 0 failed, 6 min 39 s |
| `tests/test_round29.py` | 82 passed (all collected), 0 failed, 8 min 48 s |
| `tests/test_round27.py` + `tests/test_round28.py` + `tests/test_disk_retention.py` + `tests/test_rs_shop_panel.py` (other importers of the changed files and the `main()` CLIs) | 161 passed, 4 skipped, 0 failed, 12 min. The skips are conditional: an absent input. Two are `runs/shop02_s1/final.zip`, which is not in this checkout. Two are in the round 27/28 files, whose only skip conditions are an absent model or an absent archive. |

The control golden-state check (A1.5) is `test_d1_control_golden_states_equal_the_frozen_reference` in the first row:
it passes. Minimum tests touched: item 1 (unit tests of the changed files, on Linux; see deviation 12), item 3 (the model
pins: the launch check and the real-game pin test), item 5 (`test_ao_rule.py` passes; `finalize_panel.py` runs
`ao_check` unchanged).

## Fix round 1 (23 Nov 2026, after the fresh Sol code review r1)

The fix child (Opus 5.5, high, pstack poteto-mode) worked on `t3/round30-shop-build` from `f66ff3150`. It followed
`advisor/round30_code_review_sol_r1.md` (CODE: NEEDS FIXES) against the frozen plan v4 (`8484b832…`) as amended by A1
(`33b514f4…`). No fix needed a plan change. Each blocking defect has a regression test, committed failing before its fix
(the "failing test" commit, then the fix commit). The red output of each new test on the unfixed code is quoted in the
table. The fix child played no game on 983000-985999 or 953000-955999. It trained nothing, ran no Mac job and changed
no file under `native/` and no baseline or `V2_SOURCES` file. Its only real games were two runs of copy 1 on spent
deal 980066 (both arms), played to check the new gates on real rows.

### Blocking defects

| # | Fix (file:line) | Test (red before the fix) |
|---|---|---|
| 1 | `round30_check.py:155` `entry_failures`, every game of both arms (`arm_checks`, gate `dc`). The entry rows are the recorded visits: one per visit, in order, with ante and `dollars_in` equal to `row.visits`. Each entry sits at the first shop step after a cash-out in the executed stream, and those steps are exactly the stream's cash-out-to-shop transitions. No entry before ownership is an eligibility-gate failure (3.1). `:142` `purchase_live` refuses on a gate failure, and `pair_gates_b` records that as a `dc` failure. `:647`: the treatment's entry at S* must satisfy the predicate, in both the live and the archive form. | `test_entries_reconcile_with_the_visits_and_the_executed_stream` and `test_masked_dc_index_with_enough_cash_fails_the_control_gate`: AttributeError, no `entry_failures`. `test_archive_prefix_applies_the_predicate_to_the_treatment_entry`: the cleared redeem bit passed `prefix_failures`. |
| 2 | `round30_check.py:466`: every executed type 21, labelled or not, must be the one scripted DC reroll (rule DC, scripted, at blind select), after a valid purchase. The block, the event, the executed row and the Ante 8 Boss row must reconcile: reroll step, returned boss, cash, and a Boss entry step after the reroll. `:537` `normal_target` computes the Red Deck, White Stake target from the boss key (`rust_shop_state.blind_chips(key, 8)`) for each reroll. `:544` `target_failures` applies the same to every win in both arms (gate `accounting`). `:507` `precheck_failures`: a bought game that reaches the Ante 8 Boss needs its one pre-check record before that row, agreeing with the row's boss and cash. Its `due` flag is recomputed (listed boss, $10 or more), and a due reroll must have been made. Cash is compared only when nothing but SelectBlind (and the DC reroll) ran between the pre-check and the Boss entry (`:499` `quiet_select`). Selling a joker or a consumable and using a consumable are legal at blind select (`jackdaw-env mask.rs:157-169`) and change the cash. The boss list is still gated only for rerolled games, so an unlogged disagreement stays report-only (section 6). | `test_substitution_gates_reconcile_every_type21_step_and_compute_the_normal_target`: an unlabelled type 21 passed. `test_an_unrerolled_win_needs_the_normal_target`: AttributeError. `test_a_missing_required_reroll_fails_from_the_recorded_select_state`: a missing reroll passed. A second red commit added a joker sale at the select, which the first cash equality wrongly failed. The fixture targets are now literal (Leaf 100,000, Vessel 300,000). |
| 3 | `dc_rule.py:171` `reference_policy_mask`: the flat policy mask a fresh enumeration gives. It runs RunWrapper's own `action_masks` (idle types, forced card, Bell guard, swaps) over the fresh table's prefix. Every wrapper above RunWrapper passes the mask through. `:196` D6 compares the live flat mask in full against that reference. `:216` D7b: joker rows may change only in the value columns (mult, x_mult, chips, extra: 10-13, `observation.rs:955-961`). Any other joker column is an unattributed difference. The smoke fails on those (`d7b_other`). | `test_d6_compares_the_whole_policy_mask_with_a_fresh_reference`: an all-false policy mask gave no D6 failure. `test_d7b_reports_a_joker_identity_change_and_allows_only_value_columns`: `other` was `[]` for `joker[0][0]`. The real-engine D4-D7b fixtures pass (11 tests). |
| 4 | `round30_check.py:1194` `sample_timings`: each Stage A sample needs exactly one positive finite checkpoint line per expected game, equal to the checked game, and no line for any other game (`round29_check.ckpt_timings`). `:1202` `archive_c` applies the same rule to every world game in the pinned archive. Timing failures enter gate `complete` before the status is computed, so the sizing record is written only on valid timing. The rerun ratio needs every rerun timing and at least one archived Mac timing, and is never silently 1. `:1249` `stage_a_inputs`: the wall time must be finite and positive, the active hours finite and nonnegative. The out checkpoint files (sha256) and the archive file-list hash are bound into the readout and the sizing record (`inputs.timing_files`). On the real archive this gives 3,000 timings, no failures, and all 36 rerun games with Mac archive timings. | `test_stage_a_timing_gate_before_sizing`: "Stage A used ckpt_secs". The test covers a duplicate slow line, missing seconds, a missing rerun sample, and NaN, zero, negative and infinite inputs. |
| 5 | New `scripts/round30_schedule.py` (it imports no `dc_rule`) holds the F1 readers, the schedule, M and T, `:147` `body_sha256` and `:174` `two_block_failures`. `rust_shop_panel.py:1785` `round30_exact_schedule`, called at `:1934`, rebuilds the exact chunk schedule at the Stage B launch boundary. On a two-block schedule it also recomputes every check on the dated amendment's own evidence: the complete second F1 list (3,000 x 8, engine == replica), the 25% offer floor, at least N_off - 1,220 offered deals, the complete boss list, a two-machine PASS block check, the schedule body hash, and the exact M and T (at most 30 h). `:1919` and `round30_check.py:1478`: the council confirmation binds the exact schedule file (`schedule_sha256`). `round30_check.py:1378` `cmd_sizing` records S3 and the stop region on a failed check (`two_block_failures` in the record) instead of raising. `:1159` `classify` runs the two-block check before exact M. `:1414` `amendment_list` refuses unless every check passes. | `test_stage_b_precheck_rebuilds_the_exact_schedule`: DID NOT RAISE, a substituted deal outside the first 400 was admitted. `test_failed_second_block_checks_record_s3`: 231 offers of 3,000 at N_off 1,250, and too few offers. `test_two_block_path_…`: the bound-evidence amendment and the schedule-bound approval. |
| 5, ruling 10 | `round30_check.py:359` `boss_list_of`: the held block has no default list, and a 953000-955999 deal is refused. `:1492` `b_context` exposes `boss_of`, which reads the amendment's committed boss list for that block. `check_chunk` passes it to the substitution gate, and `measures_b` passes it to the report's agreement. `:1959` the plain `boss-list` command refuses the held block. | `test_two_block_path_…`: `boss_list.boss_list` is patched to raise, `ctx["boss_of"](953001)` reads the file, and `boss_list_of(953001)` is refused. `test_plain_boss_list_command_refuses_the_held_block`. |
| 6 | `rust_shop_panel.py:1977`: a smoke launch requires `BALATRO_CRASH_DIR`. `:2024` `round30_crash_marker` writes a marker into the empty dir (or finds this out's marker on a resume, and refuses another run's dir). `:2067` puts its sha256 into the manifest. `round30_check.py:854` `crash_failures`: each out names a distinct marker, and each given dir holds exactly one launched out's marker and nothing else. Transferred Mac dirs match by content, not by path. `:888` `extension_failures`, Round 29's rule: the PASS smoke-extension receipt binds the frozen lists and exactly the initial outs, and every extension out's manifest names it. The initial list needs both its Mac and its Linux outs, and `initial_results` is now sorted. `:1238` `smoke_receipt_sha256`: Stage A takes `--smoke-receipt`, verifies the PASS smoke receipt at the head, requires it in every Stage A manifest, and binds it in the readout. | `test_crash_dirs_are_one_per_run_and_bound_to_its_launch`: AttributeError. `test_smoke_extension_needs_its_receipt_bound_to_the_initial_outs`: no extension check. `test_cli_smoke_launch_…`: a smoke launched without `BALATRO_CRASH_DIR`. Also `test_stage_a_timing_gate_before_sizing` (a smoke-extension receipt and a wrong-head receipt are refused) and `test_smoke_wiring_…` (one dir for two runs, a capture file). |
| 7 | `round30_check.py:1064` `gains_losses`: paired win gains and losses per copy, split into `rerolled` and `kept`. `:1077` `mechanism`: the boss table and that split over every offered pair, the zero-filled ones as kept, used by Stage A and Stage B. `:1758` `boss_agreement` is counted per copy and summed. `:1090` `purchase_cost`: interest lost against the control over the visits after the buy visit (each arm's per-visit `interest`), and RR's evaluations, rerolls and executed swaps (`rr_track` rows) after the purchase, counted separately. | `test_mechanism_readout_…`: AttributeError. `test_purchase_cost_…`: KeyError `interest_lost`. |
| 8 | `rust_scripted_shop.py:1667` `admit_deal` (every reserved-block refusal, used by `ShopController.admit` and `start`). `:1726` calls it before `env.reset`. `rust_shop_panel.py:371` calls it for every deal of a worker job, after the frozen-config checks and before any cached row is accepted or the model loads. | `test_worker_checks_admission_before_reset_and_before_cached_rows`: "reset reached". The test uses the DC arm on spent deal 980010 without an admission, so no reserved deal is touched. The fix commit widened its expected exception from `Round30ReservedDeal` to `SystemExit`, because Round 29's refusal fires first for that deal. The first placement, before the frozen-config checks, broke two older refusal-order tests (`test_round28.py::test_run_job_refuses_a_changed_b1`, `test_rs_shop_panel.py::test_a_cache_from_another_model_engine_or_flags_is_refused_before_any_game`). Moving the call after those checks fixed both. |

### Should-fix items
- **Live comparisons.** `round30_check.py:690` `live_lhf_fields`: two live games (Mac vs Linux, skip and screen checks) also compare the LHF summary fields. Archive fills keep Round 29's normalization (`test_live_pairs_compare_the_lhf_fields_…`).
- **Recorder field.** `:773`: the manifest's `code.recorder` must be the recorder digest (`test_cli_smoke_launch_…`).
- **Executed-stream labels.** `rust_shop_panel.py:127`: a SkipBlind row carries the skipped blind's tag. `rust_scripted_shop.py:1675` / `:1939` / `:2019`: RR's steps carry `RR` or R's `RAO`, and AO's swaps carry `AO`. This is logging only, on Round 30 routes, and no rule module changed. On the real 980066 game the labels are `AO`, `RAO`, `DC` and `LH`.
- **Interim consoles.** `round30_check.py:315` `gate_lines(redact=True)`: `lists-b` and `chunk` print game keys only. The details stay in the JSON readouts for the invalid-evidence review.
- **Diagnostic record.** `dc_rule.py:522` records each diagnostic call's step (`diag_steps` in the `dc` block). `round30_check.py:559` `diag_reconciliation` compares them with the post-purchase network decisions; exit-rule steps between a decision and its NextRound are counted back. It is report only (smoke, Stage A and Stage B readouts). On the real game it reconciles (14 of 14). Gating on it is not done, because the frozen rule makes no claim beyond the decisions visited (3.4).
- **Stage B console.** `round30_check.py:1920`: the console prints the signed-copy distribution and the approximation label (fewer than 100 non-zero deals). It also prints the target effect at the scheduled offer share (`all_deal.target` = δ x share) and names the hidden voucher bit (also `hidden_bit` in the readout).
- **Plain boss-list commands.** `:1959`: the stand-alone command labels its output "plain (no verified substitutions)" and refuses the held block.
- **Operational steps for the thread's launch records, not code.** These are the 4-active-hour Stage A stop, the 7-day Stage B pause or extension, the owner reminder before the first Stage B game (honesty 5) and the Mac power checks (section 9).

### Changes to the build's deviation list
- **Item 6, schemas.** The 7.6 (ii) amendment drops `checks_pass`. It now binds the second block's evidence by path (relative to the amendment file) and sha256 (`f1_list`, `boss_list`, `block_check`), `schedule_sha256` (the schedule's body hash: chunks, blocks, offered and screen deals, without machines or binding lines, so there is no hash cycle) and the exact `M` and `T`. The checker and the launcher recompute every one of these (`round30_schedule.py` module docstring). The council confirmation adds `schedule_sha256`, the sha256 of the exact schedule file.
- **Item 10, the second block's boss list.** Changed as ruled: the gate and the report read the amendment's committed list, and nothing computes one live for that block.

### Command changes for the thread
- **Smoke launch.** Each smoke run sets its own empty `BALATRO_CRASH_DIR` before `rust_shop_panel.py --round30-production smoke`; the launch refuses without it. On any Round 30 route that sets the variable, the marker binds the dir to one out, so each out needs its own dir. Three Stage A outs sharing one dir would refuse the second launch.
- **`round30_check.py smoke`.** It takes one `--crash-dir` per out: the transferred Mac dir and the Linux dir. If the ranked extension was played, it also takes `--extension-admission <smoke-extension receipt>`, with the initial Mac and Linux outs given alongside the extension outs.
- **`round30_check.py stage-a`.** It needs `--smoke-receipt <the PASS smoke receipt>`, the receipt the Stage A launches used.
- **Council region.** The council's confirmation JSON carries `schedule_sha256`, the sha256 of the exact `chunks.tsv` it confirms.
- **Two-block schedule.** The dated amendment JSON follows the `round30_schedule.py` docstring. Its evidence files (second F1 list, boss list, block check) are named by paths relative to the amendment file's folder, because they postdate the pinned build head. The amendment travels with them to each machine, and the launcher and checker resolve them there. The thread can compute `schedule_sha256`, `M` and `T` with `round30_schedule.chunk_rows`, `body_sha256` and `hours` from the pending record's inputs.

### Checks on real data
- **Real games.** Copy 1 on spent deal 980066, both arms, was played twice at the fix code. The new gates pass on both games: entries, accounting with the computed targets, `dc` with type-21 reconciliation and the pre-check, the live prefix, live end-to-end, Mac-style self-equality, D7b with no other differences, and `ckpt_timings` on the real checkpoint lines.
- **Archive.** The new archive timing path on the real Round 29 archive gives 3,000 timings and no failures.
- **Frozen lists.** Rebuilt into scratch, the five list hashes equal `ROUND30_LISTS` and `pairs.tsv` is unchanged (`3352267a…`).

- **More real games.** At the final code, copy 1 was played in both arms on three more spent deals: 980003 (bought at Ante 5, kept its boss, lost), 980067 (bought at Ante 4, kept its boss, won) and 980075 (offered, not purchase-qualified). Every per-game gate passes on all six games, including the pre-check record of a kept boss, the win's normal target, both prefix forms, the live and archive end-to-end comparisons, the list check and the diagnostic reconciliation. The crash dir stayed empty. These late games took 219-318 s each on one Linux core.

### Integrity (A1.5)
`git diff f6b0baa46 HEAD` shows 0 lines for `native/`, `lookahead_hand_rule.py`, `lhf_rule.py`, `rust_baselines.py`,
`obs_compat.py`, `blind_recorder.py`, `crash_capture.py` and every `V2_SOURCES` file. `public_view.digest()` is
`7d6e2895…`. `git diff --check f66ff3150 HEAD` is clean. The control golden-state test and the RR78 and LHF digest
checks are in the test run below.

### Test run (Linux, the fix head, serial pytest, `nice -n 10`, 6 cores)

| Suite | Result |
|---|---|
| `tests/test_round30.py` + `tests/test_round30_check.py` + `tests/test_ao_rule.py` | 89 passed (36 + 42 + 11), 0 failed, 6 min 50 s |
| `tests/test_round29.py` | 82 passed, 0 failed, 7 min 31 s |
| `tests/test_round27.py` + `tests/test_round28.py` + `tests/test_disk_retention.py` + `tests/test_rs_shop_panel.py` (other importers of `run_job` and `_play_seed`, changed by fix 8) | 161 passed, 4 skipped (absent inputs, as before), 0 failed, 10 min 39 s |

The first row was rerun at the final code (after the cash guard and the evidence-path change): 89 passed, 0 failed, 6 min 52 s. The Round 29 and older rows ran at `0ca06cc34`. The later commits change only `round30_check.py`, `round30_schedule.py` and `rust_shop_panel.round30_exact_schedule`, which no test in those rows reaches. The first full run of the last row had 2 failures, both refusal-order tests broken by fix 8's first placement (see the fix 8 row). Both pass at the fix head. The control golden-state test (A1.5) and the RR78 and LHF digest checks are in the first row.

### Principles applied
- **Fix Root Causes.** Each gate now checks the recorded evidence independently: entries against visits, targets from the boss key, the schedule rebuilt at launch. It no longer checks a field against another field of the same event.
- **Test Behavior, Not Implementation.** The new tests drive the public gates with concrete counterexamples, most of them the reviewer's, and literal expected values.
- **Prove It Works.** Every tightened gate was run on real games, the real archive and the rebuilt lists before it was relied on.
- **Sequence Verifiable Units.** Each defect landed as a failing test commit followed by its fix commit.
- **Laziness Protocol.** Existing rules were reused: Round 29's `ckpt_timings` and extension rule, and RunWrapper's own `action_masks`.

The fix child started no subagents. The bug-fix playbook would delegate the fixes, but all eight touch the same few files,
so parallel workers would collide; this follows T3's child rule. The advisor tool (Fable) reviewed the plan before the
first edit.

## Fix round 2 (23 Nov 2026, after the fresh Sol code review r2)

Review: `round30-notes` `notes/decisions/rust_port/advisor/round30_code_review_sol_r2.md` (CODE: NEEDS FIXES, four
blockers and one should-fix). Commits on `t3/round30-shop-build`: `e613531ab` (failing tests), `16b9fa687` (the four
fixes), `0d328c9f7` (the environment leak). The fixes stay inside v4 as amended by A1. No plan change was needed. No
file in A1.5's no-diff list changed.

### Blocking defects

| # | Defect | Fix | Test (failed before, passes after) |
|---|---|---|---|
| 1 | The DC gate accepted a RerollBoss in the control, a treatment reroll with a false engine flag, a reroll outside the Ante 8 Boss select, and a D4 record whose live boss differed from the Boss row's | `scripts/round30_check.py:435` fails any executed type 21 in the control, labelled or not. `:475` requires `engine_flag == 1` on the reconciled reroll (A1.1). `:480` requires the rows from the reroll to the Boss entry to be exactly the steps in between, all at blind select and ending in SelectBlind (`boss_select_rows`, `:510`, shared with `quiet_select`). `:500` requires the D4 event's `boss_selected_live` to equal the Boss row's key | `tests/test_round30_check.py::test_dc_gate_rejects_a_control_reroll_a_false_engine_flag_and_a_reroll_off_the_boss_select` (`:280`). The reroll fixture (`:222`) now has the recorded shape of the live game on deal 980066, copy 1: RerollBoss at 130, SelectBlind at 131, Boss entry at 132, `engine_flag` 1 and `boss_selected_live` |
| 2 | D7b exempted four joker value columns in every row, empty rows included, and the three cash columns at any value | `scripts/dc_rule.py:217` `debit_fields` gives the encoder's `global[12]`, `[229]` and `[233]` for a cash amount (observation.rs:450, 568-572, 607-609). `:228` `d7b_diff` takes the cash before and after from the game state and the interest cap read before the step (`:315`, `:323`). A cash field counts as a debit change only when each observation holds the encoder's value for its own cash. Every joker change is unattributed. Bull and Bootstraps read cash at scoring time (jackdaw-core `joker/batch_b.rs:165-205`), and the joker rows encode ability fields (`observation.rs:717-723`), so no joker column follows cash. That source is the jackdaw 0.2.3 checkout in `~/.cache/jdrust/src` (commit `a9604a6b`). It is not tied by hash to the installed wheel (`engine_provenance()`: 0.2.3, official, `07d093d1…`), so the claim is inferred. It fails closed: a joker change is reported, never exempted. Unattributed differences still go to A1.2's report channel, which the smoke gate rejects (`round30_check.py` `d7b_other`). No new Stage A or B gate was added | `tests/test_round30.py::test_d7b_attributes_each_change_to_the_debit_and_reports_every_other` (`:383`) replaces the r1 test that asserted the exemption. The live reroll on deal 980066 still gives `([], [])` under exact float32 comparison (`test_d7b_compat_state_…`, `test_reroll_live_checks_…`) |
| 3 | The two-block gate accepted a Track D report with empty scans | `scripts/round30_schedule.py:181` `block_check_failures` validates the report that `round30_block_check.py` writes. It must be a PASS of the block over at least one committed ref. Both machines must show every required root (`TRACKD_ROOTS`, `:177`) present and read: Linux the home, `~/balatro_backup`, systemd user units and the worktree files-from list; the Mac the home, `~/balatro_backup` and `~/jru`. No hit may be unexplained, the class counts must add up, every scan error must be resolved, `unreadable` must be empty, and each machine's hit count must match its listed hits. `two_block_failures` calls it (`:237`), so sizing (S3), `b_context` and the launch precheck share it. No real 953000-955999 report exists yet. The tests use the committed 983000-985999 report, relabelled, as the passing shape | `tests/test_round30_check.py::test_two_block_gate_rejects_missing_or_contradictory_trackd_evidence` (`:1005`, 11 cases, 10 of them red before), `::test_failed_second_block_checks_record_s3` (`:963`, an empty-scan report records S3), `::test_two_block_path_…` (`:1128`, `b_context` and `round30_precheck` refuse with "block check") |
| 4 | The purchase-cost readout dropped a control RR firing that starts at S* | `scripts/round30_check.py:1130`: the control counts RR evaluations, rerolls and swaps from S*, the treatment after S*. Both the 7.4 (`measures_a`) and 8.7 (Stage B readout) measures call `purchase_cost` (`:1108`) | `tests/test_round30_check.py::test_purchase_cost_counts_a_control_rr_firing_at_the_purchase_step` (`:418`). On real data, Sol's case was replayed at the fix code: copy 2, spent deal 980059, both arms. S* = 152; the control's RR rows at 152 are 2 evaluations, 1 reroll and 1 swap, and the treatment has none there. The readout gives the control 5 evaluations, 3 rerolls and 1 swap, where `> S*` would give 3, 2 and 0 |

### Should-fix items
- **Environment leak (fixed).** `rust_shop_panel.round30_precheck` sets `ROUND30_ADMISSION` in `os.environ` for its workers. `monkeypatch.delenv` on an absent variable records nothing, so the admission leaked into later tests. An autouse fixture in `tests/test_round30.py:38` and `tests/test_round30_check.py:33` restores the whole environment after each test. Proof: the combined run of the four files at the old head `ad9c2734a` gave **163 passed, 8 failed**, the 8 in `test_round29.py` (Sol's count). At `0d328c9f7` it gives **184 passed, 0 failed**. That includes `test_whole_lhf_games_against_the_recorded_control`, the whole-game failure Sol did not rerun in isolation. It was the leak, not a separate defect.
- The review's other follow-up bullets confirm earlier fixes or name launch procedures; they need no code.

### Command changes for the thread (Track D evidence for 953000-955999)
- Run `round30_block_scan.py` on each machine with the roots `TRACKD_ROOTS` names (`round30_schedule.py:177`). Linux: the home checkout, `~/balatro_backup`, `~/.config/systemd/user` and one `files-from:` list of the T3 worktrees' untracked, ignored and modified files. Mac: the home, `~/balatro_backup` and `~/jru`. Then run `scripts/round30_block_rescan.py`, not the bare `round30_block_check.py` (Fix round 3 below has the exact command).
- Before dating the amendment, run `round30_schedule.block_check_failures(json.load(open(report)), "953000-955999")` on the report and require `[]`. A rejection at `sizing` writes S3 into the write-once sizing record.
- **Open point (not decided here).** The validator needs exactly one root per required suffix, each present with files counted. Two `files-from:` lists would be rejected. So would a Mac with `~/jru` removed: AGENTS.md retires it, but it still exists and the 983000 scan read it. If `~/jru` is gone at scan time, the council decides whether an absent retired root counts as covered before the scan is run. The code does not decide it.

### Integrity (A1.5)
`git diff f6b0baa46 HEAD` shows 0 lines for `native/`, `lookahead_hand_rule.py`, `lhf_rule.py`, `rust_baselines.py`,
`obs_compat.py`, `blind_recorder.py`, `crash_capture.py` and the 12 `V2_SOURCES` files. `public_view.digest()` is
`7d6e2895…`. `git diff --check ad9c2734a HEAD` is clean. No game was played on 983000-985999 or 953000-955999: the
real games are copy 1 on spent deal 980066 and copy 2 on spent deal 980059.

### Test run (Linux, code head `0d328c9f7`, serial pytest, `nice -n 10`)

| Suite | Result |
|---|---|
| `tests/test_round30.py` + `tests/test_round30_check.py` + `tests/test_ao_rule.py` + `tests/test_round29.py`, one combined run | 184 passed, 0 failed, 15 min 49 s |
| `tests/test_round27.py` + `tests/test_round28.py` + `tests/test_disk_retention.py` + `tests/test_rs_shop_panel.py` | 161 passed, 4 skipped (absent inputs, as before), 0 failed, 12 min 37 s |

The red baseline of the combined run (163 passed, 8 failed) ran at `ad9c2734a`'s code while the tests were being edited. pytest had collected the files at start, and the count equals Sol's. Red evidence: at `e613531ab` (tests only), the targeted run had 15 failures: the DC gate, the purchase cost, S3 sizing,
10 Track D cases, the two-block surfaces, and D7b. The "no Mac" case already failed under the old check.

### Principles applied
- **Fix Root Causes.** Each gate now checks the evidence it relies on: the executed stream for type 21 in both arms, the encoder's formula for each cash field, and the report's own coverage rather than its label. The leak is fixed where the state escaped: the test environment is restored, and the production write stays.
- **Test Behavior, Not Implementation.** The tests drive `dc_failures`, `d7b_diff`, `two_block_failures`, `purchase_cost`, sizing, `b_context` and the precheck with Sol's counterexamples. The expected values come from the encoder's formulas and the recorded live shape.
- **Prove It Works.** The fixture shape came from a live replay of deal 980066. The D7b formula holds exactly on that live reroll. The Track D validator accepts the committed real report.
- **Sequence Verifiable Units.** The failing tests landed before the fixes.

The fix child started no subagents. All four blockers touch the same three files, so it followed T3's child rule. The
advisor tool (Fable) reviewed the approach before the first edit.

## Fix round 3 (23 Nov 2026, after the fresh Sol code review r3)

Review: `round30-notes` `notes/decisions/rust_port/advisor/round30_code_review_sol_r3.md` (CODE: NEEDS FIXES, one
blocking defect on the two-block path). Commits on `t3/round30-shop-build`: `a2733edc3` (failing test), `5f992b287`
(the fix), `01162b5c1` (the `--hand` file). The fix adds one script and one test. `round30_block_check.py`, `round30_block_scan.py` and
`round30_schedule.py` are unchanged, so the shared validator stays fail-closed.

### Blocking defect

The documented Track D command ran the pre-freeze classifier on 953000-955999. Round 30's own held-block references
(`ROUND30_HELD`, the handoff reservation, the freeze row) came back unexplained, so the report failed and sizing at
N_sized 1,250 recorded S3. The bare command also wrote over the first block's `facts/block_check.json`.

New `scripts/round30_block_rescan.py` runs `round30_block_check.py` unchanged for a block given by `--lo` and `--hi`.
It appends named classes after Track D's `CLASSES`:
- The freeze-time rescan's reviewed classes (`round30/block_rescan_freeze.py` on round30), with the block as a
  parameter. Two of them judge a line loosely: `round30_shared_note` accepts a nearby "Round 30", and
  `round30_build_guard` accepts any guard-script line on a round30 ref. Those two and the first block's hand list apply
  to 983000-985999 only.
- A hand list for 953000-955999 (`HAND`). Each entry is a path suffix, a substring next to the number, and a reason.
  `round30_held_guard` covers the six guard lines in `rust_scripted_shop.py` and `rust_shop_panel.py`.
  `round30_held_note` covers the handoff reservation, shop26's hold note in `stageC_prereg.md`, and eight
  campaign-log rows: the freeze, the build delegation, plan councils r1-r3, the shop26 deal notice, the A1 notice, and
  this review. The plan matches by path (`round30_plan`), and A1 matches through Track D's `round30_candidate`.
- **Beyond the brief's wording.** The committed text of every ref also names the block in notes that are neither
  Round 30's nor a game nor a reservation. These are three older handoff "Unseen" lists (shop19, shop21, shop22), the
  Round 28 and Round 29 data facts, shop26's F6e and Stage C process facts, all naming it free or unseen
  (`older_free_note`), and `tests/test_shop21.py:134` (`older_guard_test`), which asserts that shop21's guard accepts
  953000. That test calls a check and plays no game. Without these entries, the real run would also fail on committed
  text. Each entry was read by hand.

A line-level pass then classifies every match, not one context per (path, kind, value). It reads every matching line
on every local and remote-tracking ref, and every matching line of each scanned shared note and guard script on both
machines. A foreign reservation or a game that shares a scanner key with Round 30's own line still fails. Unexplained
lines go into the report's `unexplained`, and the verdict is FAIL.

Unreadable scan files resolve only through a resolution file tagged with the block (`--resolved`, `"block":
"953000-955999"`). `facts/block_check_resolved.json` resolves the two truncated Mac gzips for `98[345]xxx` only, so the
script refuses it for any other block. The report goes to `facts/block_check_953000_955999.json` by default. The script
refuses Track D's `facts/block_check.{json,out}`.

The hand list matches today's text, so a Round 30 line written after this review would fail the run. Row 1081, the
review's own row, already needed an entry. Those lines go in a hand file (`--hand`) instead of a code edit. The file is
tagged with the block, each row uses one of the block's hand classes and has a reason and a substring of at least 20
characters, and the report lists each row with its source.

Test: `tests/test_round30_check.py::test_held_block_rescan_of_the_freeze_references_passes_sizing_and_the_b_precheck`.
It reads the freeze references at the pinned commit `323705a41` (both guard scripts, the handoff, the campaign log, the
plan, A1, `stageC_prereg.md`). It builds both machines' scan outputs from the whole files and one committed ref from
their lines. The produced report passes `block_check_failures`. Sizing at N_sized 1,250 reaches the council region
with S3 clear, the schedule builds, and `round30_precheck` admits a second-block control chunk. Every scanner window of
those files is named, in both shapes. Four appended lines each fail on their own, from the committed pass and from
both disk passes: a Round 31 reservation in the handoff, a Round 31 freeze row, a smoke row on 953000 and 955999, and a
`PLAYED` list in the guard script. A failed report sizes to S3. An unresolved unreadable Mac file fails, a block-tagged
resolution clears it, and the first block's resolution file is refused. A late Round 30 campaign row fails until a
block-tagged `--hand` file names it, and a hand file for another block is refused. Track D's report hash is unchanged. At
`a2733edc3` (Track D's classifier only) the test failed: 140 windows of Round 30's own references were unexplained,
starting with `scripts/rust_scripted_shop.py` 953000.

Real committed text: the line pass over all 70 refs (7,286 matching lines) found 0 unexplained windows. The disk
shape of the same files at `323705a41`, `origin/main` and `origin/round30` is also fully named. The real producer, with
nothing replaced, ran once on Linux. Its inputs were a `round30_block_scan.py` scan of four worktree files (the
handoff, the campaign log and both guard scripts; 10 hits), a Mac input with no hits, and the live refs scan and line
pass. The verdict was PASS, with 7,369 committed lines on 70 refs, 314 disk lines and 0 unexplained, in 5 min 7 s. The
Mac read over ssh has not run. No disk scan was run, so disk-only copies (older handoff versions in backups or
`~/jru`) can still stop the real run. That is the fail-closed behaviour the gate needs.

### Command for the thread (Track D evidence for 953000-955999)
1. Run `round30_block_scan.py --lo 953000 --hi 955999` on each machine with the roots `TRACKD_ROOTS` names, as
   before. Put the raw outputs in a `jobs/round30_rescan*/` folder. The class `rescan_own_output` covers that path.
2. Resolve each unreadable scan file by hand for this block: decompress the readable prefix, count lines that match
   `95[345][0-9]{3}`, and record the result in `facts/block_check_resolved_953000_955999.json` with
   `"block": "953000-955999"`. The two Mac gzips that the 983000 scan resolved are expected again.
3. Read by hand each Round 30 line that names the block and was written after `5f992b287`. Check the campaign log and the
   handoff first. Put each line in `facts/block_hand_953000_955999.json` (`"block": "953000-955999"`, `rows` of
   `class`, `path`, `substring`, `why`). Give no file if there are none.
4. Run:

       python scripts/round30_block_rescan.py --lo 953000 --hi 955999 --linux linux.json --mac mac.json \
           --resolved notes/decisions/rust_port/round30/facts/block_check_resolved_953000_955999.json \
           --hand notes/decisions/rust_port/round30/facts/block_hand_953000_955999.json \
           --out notes/decisions/rust_port/round30/facts/block_check_953000_955999.json

   It reads the Mac's shared notes and guard scripts over `ssh mac`. Exit 0 means PASS. The `.out` file lists each
   unexplained line.
5. Require `round30_schedule.block_check_failures(json.load(open(report)), "953000-955999") == []` before dating the
   amendment, as before. An unexplained hit stays a stop. Add a hand row only after reading the line, and never for a
   game or another round's reservation.

The open point about `~/jru` above still stands.

### Integrity (A1.5)
`git diff 323705a41 HEAD` touches only `scripts/round30_block_rescan.py`, `tests/test_round30_check.py` and this
report. There are no changes to `native/`, the frozen baseline files or `V2_SOURCES`, so the obs v2 digest is unchanged
(`7d6e2895…`). No game ran.

### Test run (Linux, serial pytest, `nice -n 10`, 6 cores)
At the code head `01162b5c1`, one combined run of `tests/test_round30.py`, `tests/test_round30_check.py`,
`tests/test_ao_rule.py` and `tests/test_round29.py` gave **185 passed, 0 failed** in 14 min 34 s. That is round 2's 184
plus the new test. The same run at `5f992b287`, before the `--hand` file, also gave 185 passed.

### Principles applied
- **Fix Root Causes.** The fault was the classifier, not the validator. The fix names each held-block line where it
  sits and leaves the gate as it was. The 983000 resolution file was the same kind of fault on a smaller scale, so the
  script now needs a resolution file for the block.
- **Prove It Works.** The test uses real lines from the pinned commit. The line pass over all 70 refs found 0
  unexplained windows.
- **Test Behavior, Not Implementation.** The test checks what the thread sees: the report, the gate, sizing and the
  precheck. The negatives use the colliding shape that the key-level scan misses.
- **Sequence Verifiable Units.** The failing test landed before the fix.

The fix child started no subagents. The advisor tool (Fable) reviewed the approach before the first edit. It raised
the key collision, the older notes, the 983000 resolution file and window shapes, and the fix covers all four.
