AGREE

Fable 5.2 seat, shop26 freeze council of 19 Nov 2026, round 3 (the last). Read-only review of commit `d2bcf2e26`: the
changes since `671b73574` in `scripts/`, `tests/` and `shop26/stageB_prereg.md` (B below). I found no must-fix at
`d2bcf2e26`. One defect is real but cannot be reached with the pinned agents (should-fix 1), and the branch already
fixes it.

**The head moved during the review.** At 20:28 SGT the branch went to `be7150db3` ("Sol r6 fix"), which changes
`shop26_readout.py` (`trade_labels`, the STOP caveat), `shop26_check.py` (`rank_order`), one test and B. The verdict
above is for `d2bcf2e26`, as asked. I also read the code diff `d2bcf2e26..be7150db3` and ran my checks on it: I found no
must-fix there either. I did not read Sol's round-3 file. B's log row in that diff names Sol's must-fix (the invalid
label capture). I had found that case by reading and written its reproduction before I saw the row; the reproduction
ran after.

**Method.** Every in-memory check ran on the committed files of `d2bcf2e26`, exported with `git archive` to the scratch
folder, and again on `be7150db3`, with the same results except the one case of should-fix 1. Synthetic cells only, one
core, no game, nothing written to the repository. The selected
pytest run (`-k "readout or runner_stage or decision_records or label_group or k_lists_one"`) started about 20:29 SGT,
after the head moved, so it tested `be7150db3`: 7 passed, 40 deselected, 119 s on two cores. I ran no pytest on
`d2bcf2e26`; its test results are the build thread's (47 passed at `b536c25d4`).

## 1. My round-2 items against d2bcf2e26

| Item | Status | Evidence |
|---|---|---|
| Must-fix 1, the smoke's decision records | CLOSED, by another route than my `follows()` | `main` sets `extend: false` under `--smoke` (`shop26_readout.py:816-817`). `o2 --smoke` then passes `check_record` and writes its own record with the production thresholds. `smoke` is still compared, so a smoke record never satisfies a production command. `test_decision_records_bind_their_inputs` drives `main()` through `extension`, `o2` and `k-lists AO` with `--smoke`; it passed. B section 10 now puts `extension` and `o2` first and says the AO2-family K arms are not in the smoke. This meets the need: the smoke can run every readout. Its cost is should-fix 3 |
| Must-fix 2, one arm per out | CLOSED | `rust_shop_panel.py:701-702` refuses a Stage B start with more than one arm. B section 8 and the readout's usage text say so. `shop26_expected_identity.py` writes one identity per lineage and arm, and `--expect` checks only the arms launched (`rust_shop_panel.py:824-833`), so a one-arm launch passes. Called in process with `--arms KkAO KfAO`, the runner stopped with "one arm per --out" before any game or file. No test covers this refusal |
| Should-fix 1, probe rebuild | PARTLY | Done: a rebuild that raises is listed with its error (`shop26_readout.py:610-616`); B section 10 no longer claims a rebuild in the smoke. Open: no test passes labels through JSON or a side file. See should-fix 4 |
| Should-fix 2, `reconcile_cell` | CLOSED | In memory at `d2bcf2e26`, each of these was refused: a wrong nonblank stratum, a held flag of 0 with a held row, a held flag of 1 without one, an eligible exit earlier than the first row, a first row at another step, a missing summary field, a missing recorder field, a stray row in an empty cell, a missing recorder stream. A good cell and a `both` cell passed. The recorder cannot trip the new checks on a good game: the held flag has one writer, before the early return (`shop26_stage_b.py:184`), and every held exit gets a row; the first row is the first eligible exit by construction (line 192); `eligible_keys` is a space-joined string (line 206); the end fields are set after every step (`rust_scripted_shop.py:1660`) |
| Should-fix 3, STOP causes | CLOSED | `unsupported` is in `copier_trade_rule.LOG_COLUMNS`; `fire` and `Tracker.add` both copy through that list |
| Should-fix 4, records | CLOSED in code | Digests are of the parsed payload, by role and block, and compared by `lists --extension`, `o2`, `k-lists`, `tranche`, `gate` and `bank`. The record path is checked before the readout runs (line 791). Open: B does not say to commit each record with its sha256 in the campaign log |
| Should-fix 5, left from round 1 | PARTLY | Done: scorer overrides refused at a Stage B start (in process, with `BALATRO_SCORE_GUARD=0` set, the runner stopped and named the variable; no project launch recipe, unit file or conftest sets one; no test covers it); `exit_order` None refused; a cut checkpoint line stops with the recovery instruction. `run_job` runs in a `ProcessPoolExecutor`, whose worker catches `BaseException` (this interpreter's `concurrent/futures/process.py`), so the `SystemExit` reaches the parent with its message. Open: the bank test still hashes through the test's own `_bank` |
| Should-fix 6, text | CLOSED | Usage text has the record arguments; `_load`'s docstring is true; `results_sha` is gone |
| Should-fix 7, freeze the reviewed head | OPEN again | The head moved to `be7150db3` during this round. See should-fix 2 |

## 2. Sol's round-2 items against d2bcf2e26

| Item | Status | Evidence |
|---|---|---|
| M1, smoke records | CLOSED | As my must-fix 1 |
| M2, recorded inputs verified | CLOSED | In memory I drove `main()` through the production chain on two blocks, both families: 32 commands, each ended as expected, and each stop gave the expected reason. Refused by the digest check ("results differ from the ones this decision read"): `lists --extension` and `o2` with another initial scan; `o2` and `tranche AO2` with an AO2 out that has the same games and controls and one union game's blinds changed (Sol's scenario); `k-lists` with one AO2 out missing or none. Refused by the decision check: `o2` without `--extension` after a decision to extend; `k-lists` for the other family or the other block choice. Also refused: a second write of a record, a Kk out given as Kf, a `gate` with one partition missing. Ran: `lists --extension` with the scans in either order, `k-lists`, `tranche`, `gate` and `bank` for AO2 and for AO. `k_cells` repeats the prefix, fired-once and same-trade checks inside `tranche`, `gate` and `bank`; the test refuses a Kf out with one firing removed |
| M3, recorder values and evidence shape | CLOSED | As my should-fix 2. In memory: `offers` as a list against null gives "on one side only"; a required stream that is null gives "absent"; an empty action chain on both sides gives a difference |
| M4, label group tied to the K trade | CLOSED, with one defect | `trade_labels` checks the side record, the step, the kinds in `k_step` order, the flags, the trade's sort ids and `label_ok`; coverage and the bank both use it. No test sends a trade through `coverage`, `cmd_gate` or `bank`, so I did in memory: four synthetic Blueprint trades for one lineage (a direct and a sale-funded full-board trade on fitting deals, a direct one flagged invalid, a sale-funded full-board one on a probe deal). `gate` counted purchases 2, pairs 1, probe paths tried 1 and passed 0, listed the probe deal with its error, and put the invalid trade under `invalid`; `bank` hashed 3 labels. All as expected, in both families. Defect at `d2bcf2e26`: a partial or empty capture flagged invalid stops instead of counting zero. See should-fix 1 |
| M5, two-arm output | CLOSED | As my must-fix 2 |
| `unsupported` kept; stable cause categories; teaching caveat | PARTLY | Kept. The text is free-form (an exception name and 80 characters), not a category. The caveat is missing at `d2bcf2e26`; `be7150db3` adds it |
| Production bank test; `coverage` on a gzip side file | OPEN | `test_label_bank_replays_independently` is unchanged. No test reads a written side file |
| `exit_order`, malformed JSONL, worker threads, scorer settings | PARTLY | Null and `""` refused (`be7150db3` adds whitespace). The cut line is diagnosed. Scorer overrides are refused. `--worker-threads` is still in no identity or manifest (only `rust_shop_panel.py:656` and `:764`) |
| Checker lines off stdout; streams indexed by deal; scorer fixture named | PARTLY | `Report(quiet=True)` keeps PASS lines off the readout's stdout. `stream_of` still scans a whole stream per control and stream. B section 10 still leaves the scorer fixture unnamed |

## MUST-FIX

None at `d2bcf2e26`. None in the diff to `be7150db3`.

## SHOULD-FIX

1. **A capture flagged invalid stops `gate` and `bank` at `d2bcf2e26`** (`shop26_readout.py:561-565`). The kind test
   runs before the `flags == {0}` return. The recorder skips a K step whose row is not in the agent's mask and flags
   the rest 0 (`shop26_stage_b.py:225-227`, `241-244`); B section 6 says such labels "never enter fitting or
   coverage". In memory, a sale-funded trade with only its buy label (flag 0), and one with no label, both stopped.
   Why this is not a must-fix: the case cannot happen with the pinned agents. K acts on the base mask
   (`copier_trade_rule.live_facts`); the label reads `env.action_masks()` of the game's own env. On that path the
   `action_masks` of `blind_recorder`, `crash_capture`, `hand_features`, `obs_exposure`, `rust_shop_view`, `shop_view`
   and the panel's event wrapper return the inner mask unchanged, and `RunWrapper.action_masks` removes only action
   types 15-20 and card selections under a forced card (the `shop_swaps` rule also touches only types 15-20, and the
   pinned agents' flags do not set it). Buy is type 8 and SellJoker type 9. Two other masks are off this path:
   `shop_search_rule.SearchLayer` wraps a training VecEnv, and `ShopController.restrict` (arm AM, which no s26 arm
   sets) masks NextRound in the mask the agent picks from, not in `env.action_masks()`. `be7150db3` fixes it
   (empty or all-zero returns `[]`; mixed flags still stop); on that commit the same cases returned `[]` and the
   32-command walk gave the same results. After the fix an empty capture passes without a trace, so print the sum of
   `k_labels_illegal` in `validity` or in the gate's coverage (expected 0).
2. **Freeze the last head, not this one.** `d2bcf2e26` is no longer the head. Generate `expected_identity.json`, run the
   pinned test command and the smoke at the final commit. I read the three code hunks of `be7150db3` and found nothing
   to fix; any later code change needs a seat's look first.
3. **K arms have never been read from disk.** The tests play K games in process (`_play`); no test runs the runner
   with a K arm, writes side files and reads them back. The smoke has 30 games, and an eligible exit is rare, so its
   K steps may all report "not exercised". The AO2-family K path is not in the smoke by design; my walk above ran
   it through `main()` on synthetic cells only. If the smoke plays no K game, run one before step 6: `AO26`, `KkAO`
   and `KfAO` on deal 972018 for `shop13c_s1+ov2`, each in its own out, through the runner (the deal is in
   `STAGE_B_DEALS`, and that lineage trades there in family AO per `test_ao_family_k_arms_on_972018`), then `validity`
   on each, `pairs AO --partition 972018-972018` and `rank-order`. A failure in production would stop the tranche
   (step 6), which prints no mean; it would cost time, not a wrong number.
4. **The rebuild test does not read saved labels.** `test_rebuilt_sale_steps_to_the_saved_buy_boundary` passes the
   in-memory labels, so B section 10's "the rebuild from saved labels is covered by the tests on 972018" says more
   than the test does. Pass the two labels through `json.loads(json.dumps(...))` in that test (one line), or correct
   the sentence. By reading (round 2) the JSON round trip is safe. The first rebuild from disk is at step 8; a failure
   is listed by deal with its error and can only lower `probe_paths` (towards HOLD).
5. **Bank and coverage tests.** Hash through `shop26_readout.bank`, not the test's `_bank` (open since Sol's round
   1), and send one traded game through `coverage`. Today only my synthetic check above does.
6. **Cost at production size, estimated and not measured.** `game_diff` calls `stream_of` for each control and
   stream, and each call scans the whole stream; every AO2-family readout and `extension` and `o2` pay it. `_load`
   now builds the canonical JSON string of each out and its bytes, about twice the file's size on top of the parsed
   data, for a moment. Put both in the smoke's time and peak-memory projection before step 1.
7. **Small.** Refuse `--worker-threads` other than 1 for a Stage B run, or put it in the manifest. Name the scorer
   fixture in B section 10. Say in B to commit each decision record with its sha256 in the campaign log. The usage
   lines of `k-lists`, `tranche`, `gate` and `bank` do not show `--o2-record` (the `o2` paragraph mentions it). Group
   the STOP report's causes by exception type, since `unsupported` is free text.

## What I did not verify

- Any game, the smoke, a build, a live resume, or the full pinned test command. Seven selected tests passed at
  `be7150db3`; none was run by me at `d2bcf2e26`.
- Whether the smoke's 30 games hold an eligible exit, so whether the smoke exercises K at all.
- `coverage`, `bank` and `sale_reaches_buy` on real side files; `reconcile_cell` on a real multi-game cell beyond the
  two fixture deals the tests use; memory and run time at production size.
- That a joker's sort id is never 0. `trade_labels` reads `sold_sid` with `or -1`, so a valid group whose sold joker
  had sort id 0 would stop.
- The environment of the systemd units installed on the machines. My search for the scorer override variables covered
  the repository's scripts, notes, tests and unit files only.
- Sol's round-3 file. Not read.
- Advisor: the built-in Claude Code advisor tool (set to Fable, per `AGENTS.md`). Called before the checks: it
  asked for the label-group reproduction and the mask-layer walk, the production chain through `main()`, the
  recorder writers against `reconcile_cell`, the runner's refusals against the launch recipes, and B's leftovers.
  Called again on the finished file: it asked for trades through `coverage` and `bank`, the full stop reasons, the
  AO2 substitution case, the two masks outside the label's path, and three corrected citations. I ran or checked
  each on the commit; the results are above. It is not independent of my reasoning.
