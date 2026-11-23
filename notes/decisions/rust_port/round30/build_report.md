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
