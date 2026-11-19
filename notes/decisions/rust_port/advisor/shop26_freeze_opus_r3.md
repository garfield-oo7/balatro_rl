DISAGREE

Opus 5.5 seat, shop26 freeze council round 3 (the last round), 19 Nov 2026. This is a read-only review of the committed
state at 915f732a4 (HEAD 603a0da23 adds only a log row). `B:<line>` cites `shop26/stageB_prereg.md` r3 as
committed at 915f732a4; the file has changed on disk since. I read both
round-2 files and not Sol's round-3 file.

While I reviewed, the build thread made uncommitted edits to `rust_shop_panel.py`, `shop26_check.py`,
`joker_order_rule.py`, `rust_scripted_shop.py` and `shop26_stage_b.py`. They are out of scope. I saw only that they
change `pairs` and `arm_streams`, which is where my two must-fixes are. I did not review them.

Diagnostics, all on one core:
- the committed `shop26_check.py` and `rust_shop_panel.py`, copied to the scratchpad and run on in-memory fixtures;
- `shop26_readout` statistics;
- three fast unit tests: readout, runner gates and protected keys, all passing.

The Fable advisor tool was consulted twice. It asked me to confirm what AO's `fire` does on a face-down joker (it
raises, and `jor.in_scope` tests only the phase and Antes 3-8, so AO2 equals AO) and to confirm the committed content of the runner, which I did.

## Short answer

Every round-2 item of both seats is closed in the code except Sol M5's `pairs` check. Two new defects would make Stage B
unreadable. Neither would make a number wrong, because both fail closed:
- **N1.** `pairs` cannot pass on the production layout. The baseline holds more deals than the K arms play.
- **N2.** In the AO2-family arms, the runner leaves `ao_log` inside each row. `control` then fails on every control
  game.

The smoke may not catch N1: its K arms play the same union list as AO2. N2 would have blocked every contrast at step 3.
Both fixes are small. With them committed and tested as below, I have no open objection.

## Question 1: round-2 items

| Item | Status | What I checked in the code (915f732a4) |
|---|---|---|
| Opus M1 control final state (r2 S1 was promoted to M1) | CLOSED in the checker; N2 blocks it on real data | `Game26.end` writes `s26_final_hash`, `s26_chain_end`, the engine flags and `s26_inner_steps` after every agent step (`rust_scripted_shop.py` at the `env.step` site). `control` requires every listed control on both sides and the right arms. It compares stripped rows, every common stream, the final hash and the chain (`shop26_check.py:254-290`) |
| Opus S2 guard first | CLOSED | `decide_v2` checks `facing == "back"` before `board_ctx` (`joker_order_rule.py`), and so does `ao2_exit` (`shop26_stage_b.py:289-292`). AO's `fire` raises on a face-down joker in Antes 3-8 (`joker_order_rule.py:362-363`), so AO2 still equals AO there |
| Opus S3 executor checks | CLOSED | `play` asserts reward 0 and phase `shop` per K step. `PATH_REFUSALS` = (`IllegalActionError`, `PreflightFail`); any other pre-flight fault propagates |
| Opus S4 readout code | CLOSED, with defects S-a to S-c below | `shop26_readout.py` has `lists`, `extension`, `o2`, `k-lists`, `tranche` and `gate`. The synthetic test passes. CR1 and the t quantile are correct, and the MDE factor at df 29 is 2.899 |
| Opus S5 digest, deal ranges | CLOSED | `config_v2` hashes compact JSON. `check_stage_b_deal` refuses deals outside 922000-929999 and 972000-972029 |
| Opus S6 engine evidence | CLOSED | B:99-102 |
| Opus S7 wording | CLOSED | B:295 |
| Sol M1 identity, resume | CLOSED | `main` requires `--out`, `--expect` and `--deal-list` and refuses `--record` and `--record-from`. `pin_manifest` refuses a dirty tree, re-checks `--expect` on every start and pins the file's bytes. Identities carry the thresholds, the code sha256s and the dependency versions. `run_job` refuses a duplicate cached line, a stray deal, and an unreadable or mismatched side record. `shop26_expected_identity.py` checks the AO stack against the three shop19 records. The side file is written before its checkpoint line |
| Sol M2 guards, shadow | CLOSED; wording nit S-e | Guard first (above). The shadow runs at every held-copier exit and records the status (`excluded_*`, `hidden`, `margin_refused`, ...), `ao2_vs_ao` against `sids_base` (set in every branch), `ao2_vs_live`, the idle counts on excluded boards, and none on hidden boards. `o2` prints the hidden count and leaves those boards out of both idle sides |
| Sol M3 K boundary | CLOSED | As Opus S3, plus `HalfSwap` on any failure after a live sale (a refused row, an exception or a missing copier). `Tracker.before_step` and `after_step` record the first removal with its step, phase, `sold` and `final` |
| Sol M4 controls, sealed output | CLOSED in the code; N2 blocks control | The checker refuses a missing control or a wrong arm (`test_control_check_requires_every_control`). For s26 runs the runner prints only `sealed_summary` (counts and deal ranges). `tranche` never returns a mean |
| Sol M5 complete-set checks | **OPEN (N1)** | `validity` covers the cell and deal sets, one game-end row, the engine flags, the inner steps, the final hash, the blind rows, the recorder count, the side records and K's dollars. `rank-order` compares every ranked trade's order with `exit_order`, and both use the same `" ".join(sids)` format. `pairs` is wrong on the production layout (N1) |
| Sol M6 labels, rebuild | CLOSED; bank-hash code is S-c | `label_ok` checks the mask, the kind and the sort id against the saved board. `pair_valid` is all or none. `pre_full`, `exit_order` and `exit_target_*` are recorded. `Rebuilt` sets the RNG before enumeration and asserts it unchanged. `step(scripted=True)` raises the cap by 1. The 972018 sale-to-buy transition test exists. `coverage` counts a probe path only after its rebuilt sale passes |
| Sol S1 fixtures | CLOSED | Independent replay of the bank hash, chain and loop against engine scoring, zero scorer calls asserted, KkAO and KfAO on 972018 |
| Sol S2 logging, digest | CLOSED | Each failed ablation is logged as `missing` for that copier. Idle is described as structural (B:88). The B:20 heading is fixed |
| Sol S3 test record | CLOSED | B:376-388 has the exact command and the two-core deviation |
| Sol S4 runner diagnostics | CLOSED | The runner prints each lineage's deal count and range |

## MUST-FIX

**N1. `pairs` cannot pass on the production layout (Sol M5, B:226-234, B:365).**

The committed code requires all three cells to hold exactly the list's deals (`shop26_check.py:197`). In production
the cells differ:
- the baseline holds the scan (AO family, 5,000 deals per block) or the union plus the controls (AO2 family);
- the K arms play only the baseline's eligible games (`k-lists`), split into the tranche and the rest;
- the extension has its own baseline out.

On a committed-code fixture where the baseline holds deals {1, 2, 3}, deals 1 and 2 are eligible, and both K cells
hold {1, 2}, `pairs` FAILs with either list. The smoke runs K on the same union list as AO2, so it may pass and leave
the defect for the first production K check, after the outcomes exist.

Code fix:
- `pairs` takes one or more outs per side. It merges the cells of each (agent, arm) and fails on a deal seen twice.
- Each K cell holds exactly the K list.
- The baseline holds each listed deal exactly once and may hold more.
- `elig` is restricted to the listed deals: `[d for d in fe[0] if d in want]`.
- Every listed deal must be eligible in the baseline: `set(elig) == want`.
- A K first-eligible exit or K row outside the list still fails.

Replace "For the selected family, the baseline cell and both K cells must each hold the list's deals once." with:
> For the selected family, each K cell holds exactly its K list's deals once (a `k-lists` output). The baseline outs
> together hold every listed deal once and may hold more. Every listed deal must be eligible in the baseline.

In B:365, write `pairs FAMILY --base OUT... --kk OUT... --kf OUT... --deal-list K_LIST`.

Closing tests:
- a fixture where the baseline holds more deals than the K list passes;
- a missing K game, an extra K game, or a listed deal that is not eligible in the baseline fails;
- the smoke's K arms play a `k-lists` output, not the union.

**N2. The AO2-family arms keep `ao_log` inside each row, so `control` fails on every control game.**

At 915f732a4, `arm_streams` adds `AO_STREAMS` only for `ARMS[arm]["ao"]`. I ran the committed module: `AO2` and
`KkAO2` get no `ao_log`. But `play_seed` writes `ao_log` into the row for `ctrl.ao2`
(`rust_scripted_shop.py:1712-1714`, AO's firings on non-copier boards via `ao2_exit`). `run_job` then never pops it.
So:
- every AO2 row carries an `ao_log` list;
- the AO2 cell's `ao_log` stream is empty;
- the AO26 rows have no such key.

`control`'s row comparison therefore differs on every control game. Its stream comparison would also differ wherever
AO fired. The unit test hides this, because `_cell` splits `ao_log` for every arm and bypasses `run_job`.

Fix: add `AO_STREAMS` when `ARMS[arm].get("ao") or ARMS[arm].get("ao2")`.

Closing test: one control game per arm, AO26 and AO2, built through `run_job` and `merge_chunks` rather than `_cell`,
passes `control`. The smoke runs `control` on at least one real control deal.

## SHOULD-FIX (before the step named)

- **S-a `nct_power` at df 1 (before step 6).** With `G_full = 2` it returns 33.9 and the MDE is about 0. The trapezoid
  cannot handle the chi-square(1) pole at 0. Report "unavailable" when `G_full < 3`. This cannot happen at production
  sizes.
- **S-b `--ao2` optional for family AO2 (before step 6).** In `k-lists` and `gate`, `family_rows("AO2", scan, None)`
  silently falls back to AO26's eligibility. Make `--ao2` required when FAMILY is AO2.
- **S-c bank hash in frozen code (before Stage C).** Only the test-local `_bank` computes the fitting-bank sha256
  (B:249-250). Move it into `shop26_readout.py` (a `bank` command over valid fitting labels) so the hash Stage C reads
  comes from frozen code.
- **S-d gate report items (before step 8).** Plan 3.5 asks for:
  - coverage by copier, decision type, board type and target. The code gives `by_kind` only; add `exit_target_key`;
  - on a STOP, what K sold, resale under Kf and the unsupported breakdown;
  - the 0.11 ordinary-deal reference;
  - the Antes 1-2 limit when AO is kept.

  None of these changes the route. Print them, or state in B section 7 that the report adds them by hand from
  `k_log`.
- **S-e wording.**
  - The Stone guard (B:80-81) runs after the candidates are enumerated, though before any score. Write "before any
    candidate is scored".
  - In the AO2 arm, a hidden board in Antes 1-2 returns without an `ao2_log` row. The shadow logs it, the arm does
    not. Either log it, or write "logged `hidden` in the AO26 shadow".
- **S-f the extension's lists.** Say whether `lists` runs on the extension scan alone, and so whether the extension
  gets its own 100 controls per lineage. Say whether `control`, `validity` and `pairs` run per block.
- **S-g probe path.** Define it once: a full-board, sale-funded Blueprint trade on a probe deal whose rebuilt chosen
  sale reproduces the saved buy decision. That is what `coverage` counts. The alternate sales are Stage C's.

## What I did not verify

- The game-playing tests, the smoke and any game. The 176-passed run is the build thread's report. My three unit tests
  ran in a working tree whose uncommitted edits did not touch the readout or the stage-B gate code they test.
- The uncommitted working-tree edits, including whatever they do to N1 and N2.
- Whether `jackdaw._core.IllegalActionError` is the only illegal-step exception the engine raises on a clone.
- The `expected_identity.json` contents and the shop19 AO-stack match (reported as passing; not rerun).
- Runtime cost and side-file size at production scale.
