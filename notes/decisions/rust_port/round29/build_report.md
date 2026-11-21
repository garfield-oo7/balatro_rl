# Round 29 build report (LHF and its run routes)

21 Nov 2026. Builder: Claude Opus 5.5 implementation sub-agent, branch `round29` (base 13d428923). Plan:
`round29_plan.md` (FROZEN, sha256 e7e6a836..., not edited). Built and tested only: no smoke, no Stage A or B, no
panel, no systemd unit.

## Review fix round 1 (fresh Sol review of 487a87596, `advisor/round29_code_review_sol.md`: FIX REQUIRED)

Builder: Claude Opus 5.5 implementation sub-agent, 21 Nov 2026. **Build head: 8646ea922** (8437cba42 is the last behaviour change; 8646ea922
changes only `round29_check.py`'s usage docstring; this report is committed after it and changes no code). There is one
commit per must-fix item, each with its regression test, after the review note (44782bf15):

| # | Commit | Fix (file:line at 8437cba42) | Regression test (`tests/test_round29.py`) |
|---|---|---|---|
| 1 | 034a3ea62 | `lhf_rule.py:263` `ROUND_TARGETS`, `:269` `public_round`, applied in `project` at `:304`; an open pack fails closed at `:308` | `test_h1_private_round_targets_never_reach_the_boards[hidden, plain]`, `test_held_idol_and_ancient_targets_stay_public_and_scored` |
| 2 | 97e1c885c | `lhf_rule.py:830` `h2_scorer_hook` and `:854` `h2_scorer_check` (every board the scorer imports, after any swap); the per-decision count and the fail-closed equality with the Scorer builds at `:780-781`; the board model is registered at `:493` (hidden) and `:682` (plain). `rust_shop_panel.py:1429` (the smoke requires `LHF_H2_CHECK=1`, every other route refuses it), `:1476` (the manifest's `h2_check`). `round29_check.py:475` `honesty_failures(..., h2)` per row, `:608` `arm_checks` (the mode per route), `:1096` `h2_failures` (per machine in `cmd_smoke`) | `test_live_h2_check_catches_a_bad_plain_swap_descendant`, `test_smoke_receipt_needs_live_h2_evidence_on_both_machines`, `test_live_h2_check_on_and_off_play_the_same[hidden, plain]`, CLI case `smoke_without_h2` |
| 3 | d649ee563 | `rust_shop_panel.py:1222` `round29_hand_step_failures` (integer, strictly increasing, inside one recorded blind of its ante and Boss flag); applied on resume at `:361`, by `round29_check.py:347` `prefix_failures` before any step cut (treatment, and a fresh control), and by `arm_checks` to every new game | `test_hand_event_steps_are_required_before_any_step_cut`, `test_resume_refuses_cached_hand_events_without_steps` |
| 4 | 2300b4d47 | `round29_check.py:255` `row_schema_failures`, `:285` `f_log_failures` (called by `:323` `f_row_failures` in the prefix gate and by `honesty_failures`); aside rows carry `net_type` (`lhf_rule.py:811`, passed at `rust_scripted_shop.py:1658`) | `test_f_rows_are_bound_to_the_executed_actions`; the whole-game test asserts `f_log_failures` and `hand_step_failures` on the real 963014 LHF game |
| 5 | 5a7e557a5 | the four lists committed under `round29/lists/` and pinned at `rust_shop_panel.py:1210` `ROUND29_LISTS`, checked at `:1380` (and Stage A needs the smoke receipt of the frozen initial list); `round29_check.py:1140` `cmd_smoke` (initial alone, or initial plus the whole extension only after the initial games lacked coverage; no pair repeated across files), `:1108` `finalized_failures`; `finalize_panel.py:64` (`--list` required for a Round 29 output), `:137` (the evidence kept under `list_file`) | `test_smoke_lists_are_the_initial_list_or_initial_plus_the_whole_needed_extension`, `test_round29_finalization_needs_the_raw_list_and_keeps_its_evidence`, CLI cases `smoke_wrong_list_own_hash`, `A_rerun_list_for_the_treatment`, `A_receipt_of_another_list`; `test_checker_reference_worlds_and_lists` checks the committed files against the archive rebuild and the pins |
| 6 | 3dc070b94 | `round29_check.py:1327` `receipt_failures`, `:1347` `check_chunk` (list bytes and parse, receipt bound to this control's results, both manifests' inputs), `:1276` `b_inputs`, `:1282` `chunk_control`, `:546` `admission_sha256` in `:561` `manifest_failures` (shared `rust_shop_panel.py:1243` `round29_admission_doc`), `:1413` `cmd_stage_b` (readout `chunks` and `inputs`, the helps receipt with every out); the treatment precheck binds schedule and approval (`rust_shop_panel.py:1420`) | `test_stage_b_chunk_provenance_binds_list_receipt_control_and_inputs`, the tampered digest on the real CLI manifest in `test_cli_manifest_admission_and_record_from_receipt`, CLI case `B_treatment_receipt_of_another_schedule`, readout bindings in `test_checker_stage_b_readout_opens_the_panel_route` |
| 7 | 8437cba42 | `round29_check.py:152` `STAGE_A_PLATFORM`, `:697` `ckpt_timings` (one positive finite line per expected game, equal to the checked game; no stray line in new outs), wired in `:1204` `cmd_stage_a` (Mac gate, timing file hashes sealed in the readout inputs, counts in `s5_inputs`) | `test_stage_a_prices_s5_from_complete_mac_checkpoints`; `test_checker_reference_worlds_and_lists` runs `ckpt_timings` on the 1,800 real reference games (no failure) |

**How each regression test was checked against 51096b9b1.** The pre-fix tree was exported (`git archive 51096b9b1`)
into a scratch folder with the committed `runs/` models linked in, the final test file copied over it, and the new
tests run there with `-k`. Each fails there. Items 1, 2, 3 (archive side and resume), 5 and 7 fail as false passes:
the old code accepts the bad input (the H1 pair gives different public JSON; a receipt is written without H2
evidence; the bad plain descendant raises nothing; the archival treatment's missing step drops out; the resumed cell
accepts the cached game; the unsolicited extension, the unfinalized out, the own-hash wrong list and the missing raw
list all pass; the Linux, duplicate, zero and NaN Stage A timings all write a sizing record). Item 4's new test fails
there on the fixture's new `h2_boards` key, so a separate scratch script ran its cases through the old checker: the
divergence past the blind's end, slot 99 and the dropped routed row gave no prefix or honesty failure. Item 6's test
needs the new `check_chunk` signature, so its evidence comes from the old code. A tampered admission digest passed the
old `manifest_failures` (scratch script), and the old `check_chunk` never read a receipt or the list bytes (its
source). The tampered-digest case on the real CLI manifest fails in the old tree.

### Tests and baseline at the fix head

Linux, nice 10, three processes, no xdist, BLAS threads 1 (`notes/minimum_tests.md` item 1 plus the section 11 list,
since `rust_scripted_shop.py`, `rust_shop_panel.py` and `finalize_panel.py` changed; `tests/test_disk_retention.py`
added because it imports `finalize_panel`):

```bash
PY=~/.cache/jdvenvs/py-rust023/bin/python
$PY -m pytest -q -rs tests/test_round29.py                                     # 65 passed at 8437cba42 (8 min 42 s)
$PY -m pytest -q -rs tests/test_round27.py tests/test_round28.py               # 140 passed, 2 skipped (12 min 18 s)
$PY -m pytest -q -rs tests/test_shop09_lh.py tests/test_shop20_arms.py tests/test_shop07_lh.py tests/test_shop11.py \
    tests/test_shop25.py "tests/test_shop26.py::test_code_files_cover_a_played_game" tests/test_disk_retention.py
                                                                               # 106 passed, 1 skipped (14 min 33 s)
```

**311 passed, 3 skipped, 0 failed at 8437cba42.** At the head 8646ea922 (docstring only) `tests/test_round29.py` was
rerun: **65 passed** (7 min 32 s). Skips as before: `test_round28.py:1410` x2 (B1, smoke 2 only), `test_shop07_lh.py:332` (no
shop04c_s1 model on Linux). Whole games only on the spent deals 963001 and 963014.

**A real game with the live H2 check on** (a scratch test outside the suite, 963014 played in-process by the LHF arm,
copy s1, `LHF_H2_CHECK=1`, 209 s): 10 F decisions (9 hidden, 1 plain), every row's `h2_boards` equal to its `seeds`
(8 to 6,065), and `honesty_failures(..., h2=True)`, `h2_failures`, `f_log_failures` and `hand_step_failures` all
empty. Only Scorer builds took seeds on these boards (`Board` also takes one, but no F path built one). 963014 has no
hand events, so the hand-step gate is fixture-tested only on real data so far. The live check serialises every card
of every board twice, so smoke seconds per decision include it; Scorer builds (`seeds`) are the clean repricing
measure.

Baseline integrity: `git diff 13d428923 -- scripts/lookahead_hand_rule.py scripts/rust_baselines.py` plus the 12
`V2_SOURCES` files and `native/` is empty (0 bytes) at the head; the digests stay pinned by
`test_arm_identity_block_and_baseline_digests` (passed); the hooks stay inert for the other arms (`test_hooks_are_inert_for_every_other_arm`,
`test_lhf_rule_is_never_imported_for_the_control`, passed). The `lhf` block's `module_sha256` is now
cd0667f7ec6be266... (`lhf_rule.py` changed in fixes 1, 2 and 4).

### Must-fix 1: the field audit

The non-playing state `project` copies into both paths' boards is every top-level snapshot section except `areas`
(then the non-playing areas), with `rng` and `run.seed` replaced (choice 4). It was audited on a real snapshot of
the installed wheel (`route_state` fixture, House at Ante 4), against the engine source of `jackdaw 0.2.3+scoreapi.597d581`
(`~/personal_projects/jackdaw-wt/score-api-023`, cb107f4; `snapshot.rs:919-934` is the `current_round` export the review
cites) and the vanilla Lua from the owner's `Balatro.exe` (sha256 0d75fe16...).

| Section / field | Derived from | Verdict |
|---|---|---|
| `current_round.idol_card`, `mail_card`, `castle_card` | `round.rs:228-272` `non_stone_pick`: a pick among the real playing cards in sort-id order (`round.rs:281-319`) | **private**: replaced by the engine's run-start value (`run.rs:146-149`: Ace of Spades, Ace, Spades) unless a held joker shows it. The Idol's tooltip shows its target (`card.lua:840`, loc_vars), and it is read when a hand scores (`joker/batch_c.rs:206-213`), so it is kept while `j_idol` is held. Mail-In Rebate (`card.lua:880`, `batch_d.rs:588-601`) and Castle (`card.lua:894`, `batch_d.rs:625-640`) read theirs only on a discard, which no board scores, so they are always constant |
| `current_round.ancient_card` | the RNG only (`round.rs` `reset_ancient_card`) | not card-derived; kept while `j_ancient` is held (tooltip `card.lua:891`, read when a hand scores at `batch_c.rs:324-328`), else constant (Spades) |
| `current_round` counters, `voucher`, `most_played_poker_hand` | public play history, the shop | kept |
| `pack` (`dealt`: hand sort ids) | an open pack | `null` while a hand is played; an F decision with an open pack now fails closed |
| `sim.pending_deck_bottom` | snapshot import only | must be empty (unchanged) |
| `sim` other (`next_sort_id`, `last_score`, `hand_last_poll_size`, shop and tag flags) | the allocation counter (plan 3.6), public results | kept |
| `blind`, `hands`, `round_resets`, `game`, `tags`, `sets`, `consumeable_usage`, `starting_params`, `modifiers` | public state or run rules; none reads a hidden card | kept |
| non-playing areas (`jokers`, `consumables`, shop areas, `pack_cards`) | held or shown items. No card ability field holds a playing card's id or identity (`card.rs:576-621` `Ability`: numeric counters, `extra`, the To Do hand, tallies, flags; the only joker writes keyed by name are `chips`, `h_size`, `dollars`). Counters that grow on face-down discards (Castle's chips, Hit the Road's xmult) are the values the joker's tooltip shows | kept |

Public source kept and tested: The Idol's and Ancient Joker's targets stay in the public inputs while that joker is
held (`test_held_idol_and_ancient_targets_stay_public_and_scored`; it asserts the public inputs, which every board
copies, not a scored total). The H1 pairs (`test_h1_private_round_targets_never_reach_the_boards`)
change only the four targets with none of those jokers held. On both paths they give byte-identical public JSON,
scorer boards, action, decision row and seed count.

### What changed in the earlier choices

- **Choice 4 (projection base)** now replaces the round targets and refuses an open pack (above). The review rejected it.
- **Choice 7 (smoke command)**: the receipt needs the live H2 evidence on both machines (manifest `h2_check` "1", every
  F row's `h2_boards` equal to its `seeds`, at least one), the exact initial list or the initial list plus the whole
  extension after the initial games lacked coverage, and finalized outs. It binds `list_sha256` and
  `extension_sha256`. Open question 2 of the first report is resolved: the manifest now records the mode.
- **Choice 8 (Stage B readout inputs)**: the chunks TSV columns are `chunk start machine control_out treatment_out
  list_file list_sha256 receipt receipt_sha256 status`. `lists-b` and `chunk` take `--schedule-sha256` and
  `--approval-sha256`, and `chunk` also takes `--list --receipt --receipt-sha256`. The chunk-control receipt binds the
  schedule and approval too.
- **Choice 9**: the checker now binds each F and aside row to the executed action through the recorder's own `blinds`
  and `hands` streams (item 4). The live exact-mask assertion is unchanged.
- **Log formats**: F rows gain `h2_boards`; aside rows gain `net_type`; `finalized.json` of a Round 29 list output
  gains `list_file` ({file_sha256, list_sha256, pairs}).
- **Should-fix taken** (small, in files already touched): the precheck and manifest read `LHF_H2_CHECK` through
  `rust_shop_panel.round29_h2` and no longer import `lhf_rule` for the control (identity still imports it for the
  LHF arm only).

### What the smoke operator must do differently

- Launch the smoke with `LHF_H2_CHECK=1` (the route refuses it off; every other route refuses it on).
- Smoke and Stage A play only the frozen files in `notes/decisions/rust_port/round29/lists/`. Each holds all three
  copies, so `--agents` names all three.
- Finalize every smoke out with `finalize_panel.py OUT --list <its list file>` before `round29_check.py smoke`.
- Stage B: the chunks TSV gains `list_file`, `receipt` and `receipt_sha256`; `lists-b` and `chunk` take
  `--schedule-sha256` (and `--approval-sha256` above N = 1,800); `chunk` takes `--list`, `--receipt` and
  `--receipt-sha256`.

### Should-fix deferred (not done in this round)

1. Smoke and decision measures for both machines and both paths, checkpoint-based per-game cost, builds and
   candidates; plain timing in Stage A's `lhf_measures`; Stage B's declared seconds, boss-list agreement and Obelisk
   measures (`round29_check.py` measures).
2. The cross-round flag check on the panel export; PASS on the HELPS readout at launch and export; the export receipt
   against the authorized artifact representation (`rust_shop_panel.py` record branch).
3. Model, thresholds and exact platform wheel checked before workers start; the notes/list commit recorded apart from
   the gameplay head.
4. Accounting diagnostics for inconsistent loss rows, blind end steps and indices; the missing archived treatment row
   indexed before the gate prints.
5. An existing output folder with checkpoints but no matching manifest; logged sizing and readout artifacts kept
   after they authorize a launch.

## Build head and files (first build)

First build head: **487a87596**. The tables below describe the first build; the fix round above supersedes them where it says so (line numbers are at 487a87596).

| File | Status | What |
|---|---|---|
| `scripts/lhf_rule.py` | new | the LHF player: projection, M and guard tracker, matching, sampler, stand-ins, boards, hidden and plain paths, logging, identity block |
| `scripts/rust_scripted_shop.py` | edited | ARMS entry `LHF2RR78AOa4`, `lhf_arm`, LHF player choice, the play-loop hooks (lhf arms only), the 3.7 live count checks, the section 10 permission table |
| `scripts/rust_shop_panel.py` | edited | the identity `lhf` block, hand-event steps under the admission, the Round 29 CLI route (precheck, receipts, sizing, schedule, approval, admission, strict manifest, `--record-from`) |
| `scripts/finalize_panel.py` | edited | list outputs: exact pairs with multiplicity, list hash, optional `--list` file check, compressed read-back |
| `scripts/boss_list.py` | new | the no-play boss list (engine and replica methods, must agree) |
| `scripts/round29_check.py` | new | pins, reference worlds and lists, smoke, Stage A, lists-b, chunk, Stage B, panel, receipts |
| `tests/test_round29.py` | new | 52 tests (section 11 list) |
| `notes/decisions/rust_port/round29/stageA/pairs.tsv` | new | the 697 Stage A pairs the plan names as committed (written by `round29_check.py lists`; the checker asserts equality). Outside the brief's edit list, named by plan section 7 |
| this report | new | |

Commits on `origin/round29`: 5614b0e30 (LHF core), 42a8c21a2 (tracker tests), 802700c16 (H1 / H2 / 3.4 / T1 tests),
fe87d9ee1 (arm, hooks, identity), 66911979d (permissions, routes, finalization, boss list, whole games), d669514a8
(checker, pairs.tsv, checker tests, whole-game test on 963014), 54ba976fd (report), 487a87596 (checker fixes from the
advisor's final review: skip check strips `lhf_*`, termination, reference-world gates, contract tests), then this
report update.

## Plan to code

| Plan | Code |
|---|---|
| 3.1 scope and routing (gate F, step-aside on gate J / `scores_allowed`) | `lhf_rule.py:710` `f_decision`, `:714` `choose`, `:720` `choose_f`; aside row `:779` `note_aside` |
| 3.2 public view, pool Π, M, disabled boss | `lhf_rule.py:257` `project`, `:306` `Tracker` (`:340` observe, `:370` before, `:386` live_m); stand-ins `:213-254` |
| 3.3 guarded Mark and order channels | `lhf_rule.py:323` / `:327` guard properties; places and matching `:108-212` (`feasible`, `build_places`, `sample_assignment`, `hand_and_m`) |
| 3.4 decision rule (candidates, shortcuts, root value, selection, terminal rule) | `lhf_rule.py:560` `decide_hidden`, `:608` `root_value`, `:487` `LHFLook` (`:518` value with the terminal rule) |
| 3.5 budget and streams | `lhf_rule.py:51-55` constants, `:531` `streams`, `:543` `worlds`; plain path `:660` `decide_plain` |
| 3.6 boards | `lhf_rule.py:416` `World` (`:452` board, H2 check `:797`); `:630` `canonical_snapshot` |
| 3.7 logging and identity | `lhf_rule.py:767` `note`, `:779` `note_aside`, `:786` `row_fields`, `:71` `config`; identity `rust_shop_panel.py:253`; live count checks `rust_scripted_shop.py:1524` `_lhf_live_check`, called at `:1662` |
| play-loop hooks (inert for other arms) | `rust_scripted_shop.py:931` (player), `:1604` (observe every state), `:1657` (aside row), `:1662` (live checks), `:1911` (executed action) |
| 4 honesty tests H1-H5 | `tests/test_round29.py` (tracker H3-H5, H1 on five fixtures and the plain path, H2 provenance and both paths, live H2 on / off) |
| 5 eligibility, divergence, prefix, Δ1 | `round29_check.py:157` `f_fights` / `eligible`, `:196` `s_star`, `:239` `f_row_failures`, `:253` `prefix_failures`, `:214` `normalized` (no-change strip list), `:704` `delta1` |
| 5 hand-event step | `rust_shop_panel.py:84-111` (`record_step`, `n_steps`), set at `:392` from the admission |
| 6 boss list (diagnostic) and progression gate | `boss_list.py`; `round29_check.py:318` `progression_failures`, `:1232` `cmd_boss_list` |
| 7 smoke checker parts | `round29_check.py:637` `smoke_world`, `:652` `smoke_lists`, `:937` `coverage`, `:945` `cmd_smoke` |
| 7 Stage A checker parts | `round29_check.py:608` `stage_a_world`, `:663` `stage_a_lists`, `:1000` `cmd_stage_a`, `:803` `stop_rules`, `:793` `sizing_n`, `:820` `sizing_record`, `:559` `ckpt_seconds` |
| 7 archive checks on the reference games (streams, accounting, progression, termination) | `round29_check.py:589` `reference_failures` (called by `stage_a_world` and `smoke_world`) |
| 7 adapted LH scope check, honesty counters | `round29_check.py:334` `lh_scope_failures`, `:378` `honesty_failures`, `:357` `game_failures` |
| 8 Stage B checker parts | `round29_check.py:678` `stage_b_list`, `:1075` `cmd_lists_b` (chunk-control receipt), `:1100` `check_chunk`, `:1125` `cmd_chunk`, `:1149` `cmd_stage_b` (verdict, helps receipt), `:1208` `cmd_panel` |
| 10 permissions | `rust_scripted_shop.py:402-466` (`ROUND29_*`, `round29_admits`, `check_round29_deal`, `check_deal`); CLI `rust_shop_panel.py:1192-1430` (`round29_precheck`, `round29_record_precheck`, `round29_manifest`, `round29_receipt`, `round29_n`, `round29_schedule`); main `:774-782`, worker check `:861` |
| 10 list finalization | `finalize_panel.py:40` `list_pairs`, `:115` `finalize` |
| 11 tests | `tests/test_round29.py`; the existing files named in section 11 (results below) |

## Baseline integrity

`git diff 13d428923 -- scripts/lookahead_hand_rule.py scripts/rust_baselines.py scripts/{public_view,hand_features,
honest_view,discard_menu,hand_combos,compat_env,rust_shop_view,obs_exposure,evaluate,balatro_wrappers,rust_score,
rust_view}.py native/` is empty (0 bytes) at the build head. `lhf_rule` is imported only for `lhf` arms
(`test_lhf_rule_not_imported_for_the_control`, a subprocess check). The digests are pinned by
`test_arm_identity_and_digests`: obs v2 7d6e2895..., RR c0a5989a..., RR78 8c0bc928... and the control's `lh` block
sha256 a23fe4a2... all equal the recorded ones. The treatment's identity is the control's plus one `lhf` block
(`module_sha256` 792a5e13bc1ccfe7... at this head).

## Tests

Run at d669514a8, Linux, nice 10, three processes, no xdist (`notes/minimum_tests.md` item 1 plus
the section 11 list):

```bash
PY=~/.cache/jdvenvs/py-rust023/bin/python
$PY -m pytest -q -rs tests/test_round29.py                                     # 51 passed (8 min 25 s)
$PY -m pytest -q -rs tests/test_round27.py tests/test_round28.py               # 140 passed, 2 skipped (12 min 24 s)
$PY -m pytest -q -rs tests/test_shop09_lh.py tests/test_shop20_arms.py tests/test_shop07_lh.py tests/test_shop11.py \
    tests/test_shop25.py "tests/test_shop26.py::test_code_files_cover_a_played_game"   # 90 passed, 1 skipped (14 min 47 s)
```

**281 passed, 3 skipped, 0 failed at d669514a8.** After the advisor's final review, 487a87596 changed only
`round29_check.py` and `tests/test_round29.py`; no other suite imports the checker (`rust_shop_panel.py` names only its
tool strings), so only `tests/test_round29.py` was rerun at the build head 487a87596: **52 passed** (7 min 2 s). The
whole set at the build head: 282 passed, 3 skipped. Skips: `test_round28.py:1410` x2 (plays B1, runs only in Round 28's smoke 2),
`test_shop07_lh.py:332` (no shop04c_s1 model on Linux). Whole games in tests use only the spent deals 963000-963059
(963001, 963014; the permission test names 963009 without playing it); no game on 964000-965249, 966000-966599,
980000-982499 or the panel. Models: the shop13c_s1-s3 `final.zip` copied (not linked) into the git-ignored
`runs/jackdaw_0.2.3+scoreapi.597d581/` from `~/balatro_backup/from_mac/jru/shop19_work/aov/runs/...` (the brief's
archive path is absent on Linux), sha256 prefixes 164f0d2c / e0a25f7e / 68de30e4 checked.

`round29_check.py` on the real archive (read only): `pin-archive` 29 files; `lists`: Stage A eligible 697 (310 played
references, 387 control fills) = `stageA/pairs.tsv` (sha256 01d38aae...), treatment list 727 pairs (697 + 30 skip
check), rerun 36 (12 per copy), smoke 24 pairs (7 / 7 / 6 + 4 skip pairs), extension 20 (7 / 7 / 6). Five scratch LHF
games (963003, 963006, 963009, 963011, 963014) pass the checker's prefix, honesty, accounting and pin gates against the
archived Round 28 smoke control (rechecked at 487a87596). The reference worlds' own gates pass on all 1,800 Stage A
and 1,178 smoke reference games.

## Measured cost of single F decisions (Linux, nice 10, one process; for repricing only)

Fixture route (`tests/shop09_support.PyRoute`, S9H deals 909450/909451, forced boss at Ante 4, full counters 4 hands /
4 discards, LH v2 config 8 draws, depth 2). Seconds are wall clock of one `LHFHand.choose`; builds are NOPEEK seeds
(one per Scorer build).

| Fixture | Path | Candidates | Scorer builds | Seconds |
|---|---|---|---|---|
| House, all 8 face down, target 10,000 (909450) | hidden | 22 | 4,268 | 9.08 |
| House, all 8 face down, target 400 (909451) | hidden | 22 | 3,550 | 7.44 |
| Mark, 2 face down, target 400 | hidden | 11 | 1,700 | 3.62 |
| Wheel, 2 face down, target 400 | hidden | 6 | 881 | 2.06 |
| Fish before its first play (no face down), target 400 | plain | 4 options | 4,080 | 9.25 |

Whole LHF games on spent test deals (copy s1, Linux, the `seconds` and `seeds` columns of the F rows):
963003 (Mark, 23 blinds, 493 s), 963009 (House, 16 blinds, 168 s), 963011 (Mark and Fish, 17 blinds, 238 s), 963014
(Mark and Fish, 17 blinds, 224 s).

| F decisions | n | seconds mean / median / max | Scorer builds mean / median / max | candidates mean |
|---|---|---|---|---|
| hidden, all | 21 | 2.10 / 1.26 / 9.06 | 781 / 496 / 3,452 | 12.1 |
| hidden, no shortcut | 14 | 3.10 / 2.57 / 9.06 | 1,167 / 962 / 3,452 | |
| plain (Fish, nothing face down) | 3 | 15.75 / 16.78 / 20.12 | 5,699 / 6,065 / 7,340 | |

About 2.7 ms per Scorer build on Linux (1.48 ms on the Mac for LH v2, code facts Q3). Shortcuts: 5 `clear`, 2
`no_discard` of 21 hidden decisions. The plain path is LH v2's own wrapped look (8 draws, depth 2) at a decision the
control steps aside on, so it costs what an LH v2 decision costs with a full search (see open question 1).

## Log formats (3.7)

- F decision row (`lh_log`, LHF arm only): LH v2's `DECISION_COLUMNS` + `best_value`, `best_score` (as every
  LH2RR78AOa4 row) + `lhf` 1, `path` (`hidden` / `plain`), `pool_size`, `m_size`, `n_cand`, `guard_mark`,
  `guard_order`, `mark` (The Mark constraint active), `v_gap` (best minus second-best mean value, -1 without a search),
  `shortcut` (`clear`, `no_discard` or empty). `n_face_down` and `seeds` are the existing columns. Non-F rows carry
  no `lhf` key. The checker rejects any other key on an F row (`honesty_failures`).
- Step-aside row (`lh_log`): `row` `lhf_aside`, `seed`, `step`, `k`, `ante`, `blind_key`, `reason` (`gate_j` /
  `suppressed`), `n_face_down`, `n_hand`.
- Per-game fields (LHF arm only): `lhf_decisions`, `lhf_hidden`, `lhf_plain`, `lhf_asides`, `lhf_live_checks`. LH v2's
  `lh_*` fields keep their keys; F decisions move counts from `lh_stepped_aside` to `lh_decisions` / `lh_replaced`
  (and `lh_face_down`), as section 5 expects.
- Hand events on Round 29 routes carry `step`, the pre-action engine step (the wrapper counts every `env.step`, which
  equals the play loop's `steps`; checked in the whole-game test).
- `lhf_aside` rows reach `lh_decisions.csv` only through `--record` (the panel export after HELPS); the CSV writer then
  writes their extra keys. The checker reads the raw checkpoint or merged JSON, never the CSVs.

## Choices and ambiguities (closest reading to the text; no rule changed)

1. **Stand-in factory.** A stand-in for public key K is an engine-built card dict for (front, enhancement, edition,
   seal) from `apply_setup {"op": "add"}` on a fresh scratch game (seed string `LHF29_TEMPLATE`, no deal played),
   scrubbed, then `debuff` and the chip bonus (`perma_bonus` = key bonus - template bonus) from K, face up, with the
   synthetic id and the slot's forced flag. A pure function of K (`lhf_rule.py` `stand_in`, `_template`).
2. **Identity block.** The treatment's identity is the control's plus one top-level `lhf` block (3.7's reading); the
   `lh` block equals the control's (section 11 says "`lh_config` branch adding the `lhf` block"; read as the identity
   gaining the block, so the recorded `lh` block stays byte-equal).
3. **Node counters.** Hidden-path boards keep the root snapshot's `current_round` counters (as LH v2's nodes do);
   only the areas follow the node (3.6 speaks of areas).
4. **Projection base.** The public inputs carry the decision snapshot's non-playing sections with `rng` replaced by a
   constant fresh RNG and `run.seed` by a constant (the Scorer replaces both per board anyway); `sim.pending_deck_bottom`
   must be empty (the engine never fills it outside snapshot import).
5. **Smoke coverage, "a scored hidden-path decision".** Read as a hidden-path F row with no shortcut (the root values
   were computed). The stricter reading may need the ranked extension more often.
6. **Smoke skip pairs.** "The 30 played Round 27 skip pairs" are the Round 27 Stage A treatment games with no agent
   shop exit at Ante 7-8 (Round 27-ineligible); exactly 30 (test). The first 4 LHF-ineligible ones by
   `r29smokeskip` across copies.
7. **Smoke command.** It takes one machine's outs (`--treatment`) and the other machine's (`--other`) and gates the
   Linux-Mac identity in the same run; the `smoke` receipt is written only when all gates pass with coverage. Stage A's
   precheck needs the receipt and binds nothing else (the route as built).
8. **Stage B readout inputs.** `stage-b` takes the approved 3-column schedule (`chunk start machine`, the file the
   route reads) by path and logged sha256, and a Round 27-style `--chunks` TSV naming each chunk's outs, list sha256
   and status; machines must agree.
9. **"Its target matches a masked-in action."** The logs carry no mask, so the checker checks that each F row's
   `changed` agrees with its network and chosen entries and that there is one F row per step. The masked-in property
   is enforced at play time (LHF chooses only among offered, masked-in entries, `lhf_rule.py:536` `offered`).
10. **Adapted LH scope check.** `lh_face_down` must equal the count of non-aside rows with face-down cards, all of them
    F rows; the control may have none.
11. **Fill references.** A Stage A reference that is a Round 27 control fill is pinned by its source arm's identity
    (shop25's LH2RRAOa4) and compared under Round 27's rules (row and streams; identity and arm label not compared).
12. **S5's inputs.** c = mean per-game checkpoint `seconds` over the 1,800 Stage A reference games (the played RR78
    game's checkpoint where played, the control's where filled; archive checkpoints hash-checked against
    `archive/round27/sha256.txt`); t and u = the Stage A treatment checkpoints' mean on eligible and skip pairs.
13. **No-change strip list.** Exactly the plan's list. `score_checks` and `score_matches` stay compared: they count
    plays of a combo the observation scored (`hand_features.py:272-290`) and depend only on the executed action, so a
    no-change game matches them.
14. **Official readouts.** Round 28's create-once official-readout machinery is not ported (the Round 29 plan does not
    ask for it); receipts are created once beside their report.
15. **Unsorted hand insertions.** The engine inserts into the hand without a sort only for consumables
    (`consumables/hand.rs:217,284`) and DNA's copy (`joker/batch_d.rs:342`); the order guard drops on both. Certificate
    sorts (`batch_d.rs:322`). No open question.
16. **Termination and the reference games.** Every game's accounting gate includes `round28_check.termination_failures`
    (blind counts, a win at 24, game_end, no truncation or dead end), and the reference worlds get the same streams,
    accounting, progression and termination checks (section 7's archive bullet, section 6 on the controls); a Round 27
    control fill is checked under Round 27's own RR scope (Antes 4-6).
17. **Skip check.** End-to-end comparisons drop the five `lhf_*` row fields: every LHF game row carries them, as zeros
    when the deal has no F boss.

## Open questions

1. **Plain-path cost.** A plain-path F decision (The Fish before its first play, nothing face down) costs about 16 s
   on Linux (5,700 builds), the cost of a full LH v2 search at a decision the control steps aside on. The plan's Δ
   (22 s at LH v2's cost per decision, up to 100-130 s) should hold; the smoke reprices it.
2. **Live H2 check in the smoke.** The route refuses `LHF_H2_CHECK=1` outside the smoke, but no manifest field records
   it, so the checker cannot see whether the smoke ran with it. The smoke operator should log the variable at launch.
3. **No real no-change F game yet.** The whole-game test plays 963001 (no F boss) and 963014 (deals 963000-963059
   only). Every scratch LHF game with an F boss (963003, 963006, 963009, 963011, 963014) has at least one changed F decision;
   963014's first F fight (The Mark) is unchanged and its divergence comes later at The Fish. The no-change gate is
   tested on fixtures only, so the smoke will be its first test on real games.
