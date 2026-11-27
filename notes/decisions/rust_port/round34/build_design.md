# Round 34 build units 2-4: design note for the reviewers (27 Nov 2026)

Spec: `round34/prereg.md` v4 (frozen). Brief: `round34/build_brief_units2-4.md`. Unit 1: commits 41b74ccd8,
87fd4b845. This note says where each prereg rule lives, what is imported from Round 33, and where the code departs
from the prereg text.

## Data shape

- **One stage table**, `round34_run.STAGES` (`Stage(lists, hosts, chunk_games, time_cap, disk_cap)`). A test checks
  its lists against the worker's `rust_scripted_shop.ROUND34_STAGES`. The launch and receipt key is
  `key_of(stage, host)`: `smoke_mac`, `smoke_linux`, `pilot`, `fresh`, `panel`.
- **One receipt per certified output**, `notes/decisions/rust_port/round34/receipts/<key>.json`, schema
  `round34-receipt-v1` (`round34_run.RECEIPT_TYPES`, `check_receipt`). `round34_check.write_receipt` writes it once
  (`publish_once`, fix round 1 F8). Receipts live under `notes/`, so committing one moves no bound git tree.
- **The receipts folder is the registry of certified stages.** `derive` reads every receipt present. A smoke, pilot or
  fresh launch binds every shared receipt present (smoke on either host, pilot). Panel binds the fresh and pilot
  receipts. The manifest stores `{key: sha256}`, and admission re-derives everything from the committed files at
  `manifest`, at `run` and at every resume.

## Where each rule lives

| Prereg rule | Code |
|---|---|
| 3: six `final.zip` and `manifest.json` pins verified before workers; missing manifest blocks | `round34_run.check_manifest` (all six, every stage) via `round34_check.model_failures` |
| 3: the host's wheel in `PLATFORM_ENGINES` | `check_manifest`: manifest `engine` = the pin = `round33_run.runtime_env()` |
| 4, 13.1: listed games only; panel only with the logged fresh HELPS receipt | `rust_scripted_shop.round34_admits`, `round34_fresh_helps` (re-read and hashed per call; fails closed) |
| 5: live identity, digest rule, fill handling | `round34_check.identity_failures` (any copy, launch host's wheel), `live_identity_failures` (fills) |
| 5: parent replays vs archive; first differing stream, key, step | `round34_check.smoke_report`, `compare_one`, `first_difference` (unit 1; now reads any chunk naming) |
| 5: candidate validity; coverage over 24 games; cross-host agreement | `round34_check.smoke_outcome`, `scan_output`, `cross_host` |
| 5, 13.3: measurements; peak worker RSS m and coverage | `round34_run.RssSampler`, `peak_bytes`, `rss_over_segments`, `memory_reading`; `smoke_outcome` records them |
| 6: S, N, spreads, K-O, spread stop 3.46 | `round34_check.pilot_gate` (integer sums; spread compared as exact variances) |
| 6.3.2, 7: a missing or invalid game makes the stage unresolved | `round34_check.scan_output`; `pilot_outcome` and `fresh_outcome` refuse to read out |
| 7: V-B | `round34_check.fresh_verdict` (`round28_check.interval`; win guard on the integer win sum) |
| 8, 13.4: certified panel exporter | `round34_check.export_panel` (`stage_evidence`, `panel_keys_failures`, then `rust_shop_panel.record_results`) |
| 9: secondary readouts | `round34_check.secondary` |
| 10: shared 14,400 s; Mac face value; Linux by its pinned factor; 900 s reserve; floors | `round34_run.time_balance`, `shared_time_cap`, `shared_balance` |
| 10: Linux factors | `linux_smoke_factor`, `linux_pilot_factor` |
| 10: shared disk and projections | `disk_available`, `shared_balance`, `derive` (fresh, panel) |
| 10: Mac worker rule | `mac_workers`, `workers_rule` (m = 0.37 for the smoke; the Mac smoke's m only with full coverage) |
| 10: fresh price, 27 h margin, close at W = 15 | `fresh_price_h`, `parent_rate`, `transferred_c`, `price_route`, `fresh_price`; `derive` refuses unless `launch` |
| 10: later Mac smoke: min(900, balance), W >= 8 | `shared_time_cap(later_mac_smoke=True)`, `derive` |
| 10: reconcile audited exits with the factors and the shared cap | `round34_check.write_receipt` (refuses an overdrawn allocation) |
| 13.3: one approved OUT and manifest per stage (per host for smokes) | `round34_run.reserve`, `write_manifest`, `admit`, `certify` (the committed ledger `round34/round34_launches.tsv`; fix round 1 F1) |
| 13.3: chunking pinned; >= W chunks; one game per smoke chunk | `STAGES` chunk sizes; `check_manifest` |
| 13.3: resume refusals (torn, duplicate, extra, mismatched) | `round34_run.resume_failures`, run before any game |
| 13.3: certification by the producing segment, both caps, line count | `round34_run.certify` with `round33_run.certified_ledger` |
| 13.4: pairs export to `data/round34_p_lhf/` | `round34_check.export_pairs` (`pilot_pairs.csv`, `fresh_pairs.csv`, written once) |
| 13.4: the same evidence checks before every export | `round34_check.stage_evidence` |

## Imported from Round 33

**Unchanged:** `host_id`, `host`, `HOST_PINS`, `git_head`, `git_trees`, `tree_clean`, `refuse_optimized`,
`runtime_env`, `code_pins`, `list_sha`, `manifest_sha`, `check_types`, `read_list_file`, `chunks`, `play_chunk`,
`pool_init`, `stop_pool`, `check_merged`, `write_atomic`, `check_watchdog`, `require_watchdog_parent`,
`watchdog_segment`, `worker_time`, `ckpt_sha256`, `ckpt_set_sha256`. `round33_watchdog.py` is unchanged.
`chunks` uses `rss.THRESHOLDS`, which equals `ARM_THRESHOLDS` for LHF2RR78AOa4 (checked).

**Parametrized** in `round33_run.py`. Each change is the smallest that lets Round 34 reuse the helper, and Round 33's
behaviour is unchanged (`test_round33_run`, `test_round33_step1`: 307 passed):

1. `launches(out, registry=REGISTRY)` and `register(..., registry=REGISTRY)`: kept parametrized, but since fix round
   1 Round 34 no longer calls them; its launch identity is the committed ledger (F1).
2. `play(out, doc, timings=None, started=None, poll=None, context=None)`: each chunk's end-to-end worker-seconds as the
   chunk finishes, a hook once the pool's workers exist, a per-look check that stops the pool, and the start method
   (fix round 1 F5, F7, F9, F10). Round 33 passes none of them.
3. `certified_ledger(out, seg, caps, games)`: the ledger half of `_certify`, moved unchanged into a function.
   `_certify` rejects any manifest whose `kind` is not a Round 33 kind, so Round 34 could not call it.

**Rewritten for Round 34 (Round 33-specific):** the manifest schema and `check_manifest` (stages, receipts, balance and
price in place of kinds and the I0 binding), `run` (same order as Round 33's: re-verify an interrupted `done.json`,
admit, register the launch, play, verify, `results.json`, `done.json` under the live watchdog), `certify` (Round 34
manifest and registry, then `certified_ledger`) and `verify` (Round 34 validity).

## Departures and readings of the prereg text

1. **Seconds basis of p and c.** The live side uses end-to-end worker-seconds per game (`done.json` timings, which
   include one model load per chunk). The archive side uses the checkpoint lines' `seconds`. This is the mix the
   prereg keeps (Opus R3-N1 not applied: it only overstates the price). The receipt also records each game's
   checkpoint `seconds`.
2. **A resumed stage's timings.** Only the producing segment's chunks have end-to-end timings, because a killed
   segment returns none. The price uses the games timed. For p, the parent ratio covers the timed games on both sides.
   For c, the mean covers the timed games.
3. **Smoke disk projection.** Both smokes use the archive figure of 330,000 bytes per game (facts 6.3, the upper
   end), so 24 games project to 7,920,000 bytes. The pilot uses the same-host smoke's measured bytes per game. Fresh
   uses the pilot's bytes plus the Mac smoke's parent bytes. Panel uses the pilot's.
4. **Per-arm bytes per game.** The output's total bytes are shared out by each arm's checkpoint line bytes.
5. **RSS coverage.** A segment is covered when the sampler took at least two samples, no gap (counted from the
   sampler's start) exceeded 20 s, no reading failed, at least one sample saw a pool worker, and the pool joined. Linux reads `/proc/<pid>/status`, and macOS
   runs `ps` into a temporary file. A subprocess started from the sampler thread while the pool forks its workers
   stalls until they exit, because a worker forked in that window inherits the subprocess's pipes. The build check
   found this: 2 samples in 753 s, wrongly marked covered. The fixed code has not run on a real pool. The Mac smoke is
   its first real run, and an uncovered reading only falls back to `machine.py`'s count. A segment that spawned and left no reading (killed, or refused before its
   pool) makes coverage incomplete. `RUSAGE_CHILDREN` also counts the driver's short `git` and `ps` children, which
   can only raise m (the conservative side).
6. **Panel binds the pilot receipt too.** Section 10 prices the panel's disk from the pilot's bytes.
7. **Cross-host requirement.** Once both smoke receipts exist, the pilot and fresh need a passing `cross_host` block
   in one of them (section 5: "if both hosts smoke"). The second smoke's receipt computes it from the other host's OUT
   (`--other-smoke`), bound by that receipt's checkpoint set. Pull the first receipt before writing the second.
   Receipts are written once, and a second receipt written without the first records no comparison, which blocks the
   pilot and fresh.
8. **Failed outcomes still get a receipt.** A failed smoke, a KILL or SPREAD_STOP pilot, and an UNRESOLVED or HURTS
   fresh are written with `pass` false, and every later launch refuses. An output with a missing or invalid game gets
   no receipt: the driver writes `invalid.json` and certification refuses.
9. **Finalize with the committed list files.** Superseded in fix round 2 (Sol r2 finding 3): `finalize_panel.list_pairs`
   takes one or several committed list files and checks them against the manifest's `deals.files` (every file once,
   their combined roster equal to the pinned lists); a manifest that pins `files` needs them, and the driver's
   `verify` passes the stage's committed lists.

## Tests

`tests/test_round34_run.py` (prereg 10 worked examples, derive and receipts, manifest admission, resume refusals, a
watched stage under the real watchdog with the games faked, certification, RSS), `tests/test_round34_check.py`
(validity on unit 1's replays, the gate and the verdict by hand, readouts, a smoke receipt from a certified OUT built
from unit 1's replays, cross-host, the exporter's key check), `tests/test_round34.py` (admission, including the panel
receipt check).

## Build check (Linux, 27 Nov 2026)

The 12 `smoke_parent` games ran once on Linux under the real watchdog at commit 147ae470f, W=8, into a scratch
folder. The smoke stage was narrowed to that list by a scratch harness. Results are in
`results/build_units2-4_e2e_linux/`. Exit 0; certified by segment 1 (755.254 s active, cap 50,620 s). All 12 parent
replays pass the archive comparator (identity and play). Coverage: 23 LHF decisions, 10 RR78 swaps, 11 AO changing
firings. End-to-end worker-s: 4,057.4 against 4,048.7 checkpoint `seconds` (model loads about 0.7 s per game) and
1,565.4 archived Mac `seconds`. Bytes per game: 302,498. Peak worker RSS from `ru_maxrss`: 0.315 GB. That run's
`covered: true` came from the stalled sampler, fixed afterwards (departure 5).

## Fix round 1 (27 Nov 2026)

Brief: `round34/fix_brief_r1.md` (findings F1-F14 from Sol r1 and the Gemini review of 5d2341a37). Each fix has a
test that failed before it (`tests/test_round34_fix1.py`, run against the pre-fix commit). Sol's four probes
(`advisor/round34_r1_tests/test_review.py`) pass unchanged and are mirrored in that file.

| # | Fix (file: function) | Tests (`test_round34_fix1.py` unless named) |
|---|---|---|
| F1 | `round34_run`: `LEDGER` (`round34/round34_launches.tsv`, committed), `ledger_rows`, `launch_identity`, `reserve` (at `manifest`), `admit` (at `run`: the last row for the key is this host, resolved OUT and manifest, and committed), `certify` (host, OUT basename, manifest); `write_manifest` replaces a pin on the same OUT only while `never_played`. The registry beside OUT is gone. | `test_f1_probe_*`, `test_f1_one_launch_identity_per_stage_across_outs_and_hosts`, `test_f1_run_admits_only_the_committed_row_*`, `test_f1_a_manifest_is_replaced_on_its_out_only_before_any_game`; `test_round34_run.test_a_changed_finished_stage_does_not_certify[launch ledger]` |
| F2 | `round34_run.check_bindings` (each bound receipt present at its launch sha256, then `derive` from exactly those); called by `round34_check.write_receipt` before any outcome and by `stage_evidence` (bound receipts checked first) | `test_f2_probe_*`, `test_f2_a_receipt_refuses_before_any_output_*`, `test_f2_later_receipts_outside_the_bindings_stay_compatible` |
| F3 | `round34_run.check_static` (shape, stage hosts, host id and wheel pins, arm, committed lists, model pins, chunking and W, admission, fresh binding, fixed or balance caps), shared by `check_manifest` and `certify`; `certify` also requires the watchdog ledger's rule to equal the manifest host; `check_bindings` re-derives balance, factor, caps and price; `write_receipt` reconciles time (exact `active / factor` of every committed shared receipt plus this output) and disk (their peak bytes, 500,000,000 B) | `test_f3_certification_refuses_a_manifest_off_the_frozen_stage_pins` (11 cases), `test_f3_the_narrowed_12_game_smoke_does_not_certify_*`, `test_f3_certify_checks_the_frozen_pins_*`, `test_f3_certify_refuses_a_watchdog_ledger_kept_under_another_host_rule`, `test_f3_shared_time_*`, `test_f3_reconciliation_reads_active_and_factor_*`, `test_f3_shared_disk_*` |
| F4 | `round34_run.launch_inputs` (machine.py's count recomputed from the one available-memory reading); `window_check`, called by `run` before the pool: on the Mac a first launch (no checkpoint line yet) needs the rule's W now to equal the manifest's, so the price and caps at that W hold; a resume keeps W and defers below it. Linux keeps the pinned count. | `test_f4_launch_inputs_take_one_memory_reading`, `test_f4_a_first_mac_launch_defers_*`, `test_f4_a_resume_keeps_w_and_defers_below_it`, `test_f4_linux_keeps_machine_py_s_pinned_count` |
| F5 | `round33_run.play` collects each chunk's timing as it finishes; `round34_run.TimingLog` appends them to `OUT/timings/<segment>.jsonl` at every look (synced); `all_timings` gathers every segment for done.json; `round34_check.mean_worker_s` is None unless every game is timed (pilot receipt: `mean_candidate_worker_s` None, `timing`); `round34_run.complete_timed` refuses p, the Linux factors and the transfer unless all 12 games are timed; `fresh_price` refuses a pilot without a mean | `test_f5_probe_*`, `test_f5_timings_of_every_segment_are_kept_*`, `test_f5_a_partial_pilot_gets_a_receipt_but_never_prices`, `test_f5_linux_conversion_and_transfer_need_the_complete_samples`, `test_f5_a_stopped_and_resumed_stage_keeps_every_segment_s_timings` (real watchdog, two segments) |
| F6 | `round34_run.resume_failures` with `cached_line_failures`: per cached line the exact thresholds and identity `run_job` resumes on this host (`rust_shop_panel.identity`), its stream shape and hand-event steps, and `round34_check.game_failures` on the manifest host; exception-safe | `test_f6_probe_*`, `test_f6_resume_refuses_a_mismatched_or_invalid_cached_line_before_any_worker` (12 cases on a real unit 1 line), `test_f6_a_non_object_line_is_a_refusal_not_a_crash`; `test_round34_run.test_a_clean_partial_output_resumes` (real lines) |
| F7 | `round33_run.play(poll=...)` stops the pool, writes invalid.json and exits on any failure `poll` returns; `round34_run.LineWatch` checks every checkpoint line completed since the last look with `game_failures`. `verify` still scans the whole output at the end. | `test_f7_a_recorded_invalid_game_stops_the_pool_when_it_ends` (real spawn pool, one worker: no later chunk records a game) |
| F8 | `round34_check.publish_once` (synced temporary file, hard link to the final name, a retry keeps equal bytes and refuses others, the temporary file of an interrupted attempt stays); `write_receipt` and `export_pairs` | `test_f8_publication_is_all_or_nothing_*`; `test_round34_check.test_a_smoke_receipt_binds_*` (a retry returns the same receipt) |
| F9 | `round34_run.pool_rss_kb` (only the pool's live worker PIDs, from the same `ps -A -o pid=,ppid=,rss=` text or /proc); `RssSampler.start(pids)` from `play(started=...)`; covered also needs no worker alive at the post-join sample; `run` writes `OUT/rss/<segment>.json` as a start marker before the pool, and `rss_over_segments` counts only marked segments (a deferred or refused segment started no pool; a killed pool segment keeps its marker, uncovered) | `test_f10_the_spawn_pool_*` (pool_pids = W, covered); `test_round34_run`: `test_pool_rss_reads_the_pool_workers_only`, `test_a_sampler_covers_a_joined_pool_with_workers_seen_only`, `test_m_over_segments_*` |
| F10 | `round33_run.play(context=...)`; `round34_run.run` passes `"spawn"`, the Mac's start method, on both hosts. Moving the sampler alone could not meet the property: importing `round34_check` leaves the driver with 16 OS threads (a native thread pool), and CPython's fork check counts OS threads. | `test_f10_the_spawn_pool_never_forks_while_the_sampler_runs`, `test_f10_control_a_fork_pool_with_a_live_thread_is_caught` |
| F11 | `rust_scripted_shop.round34_admission` returns an admission of nothing for any value that is not a JSON object; `round34_run.check_manifest` refuses every `BALATRO_SCORE_*` variable. Round 33's driver refuses none; the reference is `rust_shop_panel.SCORER_OVERRIDES` (shop26 Stage B). | `test_f11_a_malformed_admission_admits_nothing` (5 cases), `test_f11_the_driver_refuses_scorer_overrides` (3) |
| F12 | `round34_run.derive`: the panel refuses without the pilot receipt and binds `smoke_mac` | `test_f12_panel_without_the_pilot_receipt_refuses`, `test_f12_panel_binds_the_mac_smoke_whose_rss_sets_w` |
| F13 | `round34_run.ROUND34_FILES` (every script the stage imports beyond round33_run's pins, including `lhf_rule`, `ao_check`, `finalize_panel`, `raw_files`); `round34_check.panel_outcome` refuses (no receipt) on a missing or invalid game; `ckpt_lines` refuses `.jsonl` and `.jsonl.gz` twins | `test_f13_code_pins_cover_every_script_a_stage_runs` (loaded-module check), `test_f13_panel_outcome_refuses_*`, `test_f13_ckpt_lines_refuses_jsonl_and_gz_twins` |
| F14 | `round34_check.first_difference`: a stream missing on one side is named; with play failures but no stream or row difference, the first failure is named | `test_f14_a_stream_missing_on_one_side_is_named`, `test_f14_a_failure_with_no_stream_difference_still_names_one` |

**Readings and departures in this round.**

1. **Launch identity (F1).** `manifest` appends (key, host, resolved OUT, manifest sha256, UTC) to the committed
   ledger; `run` refuses until that row is committed. A host sees the other host's row only after a pull, so the
   order is fixed: pull before `manifest`, commit and push the row before `run`. A row's manifest can be replaced on
   the same host and OUT until OUT records its first game (a deferred first launch, F4); the ledger then holds both
   rows, and the last one is the launch identity.
2. **Re-check at the first launch (F4).** Equality, not "at least": the price and the caps were computed at the
   manifest's W, so a window that gives a larger W also waits for a new manifest on the same OUT.
3. **Incomplete timings (F5).** A watchdog stop inside a 25-game pilot chunk leaves that chunk's finished games without
   an end-to-end time. The pilot still gets its receipt (gate and readouts), but its `mean_candidate_worker_s` is None
   and the fresh price refuses: the round cannot reach fresh. Stopping the pilot mid-run therefore ends the round as
   unresolved at the price step. The smoke has one game per chunk, so only a stop between a game's line and its
   chunk's return (under a second) leaves a game untimed.
4. **Spawn on Linux (F10).** Worker start-up now imports the worker modules in each process (seconds, once per
   worker). The end-to-end seconds per chunk are measured inside the worker as before.
5. **Departure 2 and 5 above** are superseded by F5 and F9; departure 8's panel case is superseded by F13.

**End-to-end rerun (Linux, build check, not evidence).** The 12 `smoke_parent` games ran once on Linux under the
real watchdog at commit b93df1f15, W=8, into a scratch folder, with the smoke narrowed to that list, the receipts and the
launch ledger in scratch (`results/build_fix1_e2e_linux/`, `harness.py`). Exit 0; certified by segment 1 (771.680 s
active, cap 50,620 s); the scratch receipt passes: all 12 parent replays pass the archive comparator, coverage 23 LHF
decisions, 10 RR78 swaps, 11 AO changing firings. All 12 games carry an end-to-end time (sum 4,068.8 worker-s against
4,057.8 checkpoint `seconds` and 1,565.4 archived Mac `seconds`), kept in `timings/1.jsonl`. Bytes per game: 302,700.
RSS on the spawn pool: 78 samples, 77 with a pool worker, 8 pool PIDs, none alive at the stop, largest gap 10.06 s,
covered; m = 0.350 GB (`ps` 366,912 KB, `ru_maxrss` 366,536 KB). The first attempt played no game: the scratch harness
called the driver without a `__main__` guard, so each spawned worker ran it again on import and exited, and the
driver marked that scratch OUT invalid (`first_attempt_harness_unguarded.log`). `scripts/round34_run.py` has the guard;
any other launcher of a spawn pool needs one.

## Coordinator change after fix round 1 (27 Nov 2026)

The pilot's chunking is now 1 game per chunk (was 25), as the smoke's. Reason: F5 leaves the fresh price unresolved
when any pilot game is untimed, and with 25-game chunks a watchdog stop or reboot inside a chunk left up to W x 24
recorded games untimed, which would close the round at fresh for a mundane stop. With one game per chunk every
recorded game is timed; a stop loses only unrecorded games, which the resume replays and times. Cost: one model load
per pilot game (about 1-3% of a game), which raises c and so only makes the price stricter. Test:
`test_pricing_stages_time_every_game_so_a_stop_cannot_strand_the_price`.

## Fix round 2 (27 Nov 2026)

Brief: `round34/fix_brief_r2.md` (Sol r2 findings 1-11, `advisor/round34_build_review_sol_r2.md`). Each fix has a test
that failed before it, in `tests/test_round34_fix2.py`; Sol's twelve r2 probes are mirrored there and pass unchanged in
`advisor/round34_r2_tests/test_review.py`, and the four r1 probes still pass.

| # | Fix (file: function) | Tests (`test_round34_fix2.py`) |
|---|---|---|
| rule 3 | `round34_run.STAGES`: fresh and panel play one game per chunk, as the smoke and pilot do (`CHUNK_GAMES` gone) | `test_every_stage_plays_one_game_per_chunk` |
| 1 | `round34_run.AUTH_REF` (`origin/round34-run`), `committed`, `fetch`, `ledger_rows(ref)`, `launch_identity(key, ref)`, `own_row`; `reserve` fetches and refuses unless this checkout's committed ledger is AUTH_REF's, then writes the row all or nothing; `admit`: a first launch (OUT recorded no game) needs the key's whole identity to be its row in HEAD and, fetched, at AUTH_REF; a resume needs only its own row at the local AUTH_REF (no network); `published_row` (certification: the last row of its own OUT path among rows with its basename) | `test_r2_probe_local_commits_*`, `test_a_losing_reservation_pushed_anyway_never_launches_and_the_winner_keeps_its_pin`, `test_a_first_launch_needs_the_network_and_a_resume_does_not`, `test_a_stale_checkout_cannot_reserve_over_the_published_ledger`, `test_a_rejected_reservation_never_resumes_even_with_a_line_under_its_out`, `test_certification_matches_its_own_out_path_when_two_outs_share_a_basename` |
| 2 | `round34_run.check_committed` (each named receipt committed as the working-tree bytes `present_receipts` read), called by `check_bindings` (so by certification, receipts and exports), `check_manifest`, `stage_evidence` (the stage's own receipt) and `write_receipt`'s shared reconciliation; `certify` reads its row at AUTH_REF and refuses a ledger that differs from HEAD (`ledger_committed`) | `test_r2_probe_export_rejects_uncommitted_receipts` (and the own receipt), `test_r2_probe_certify_refuses_*`, `test_the_shared_reconciliation_refuses_an_uncommitted_shared_receipt` |
| 3 | `finalize_panel.list_pairs` (one or several files against `deals.files`, required when pinned; `--list` once per file), `round34_run.verify` (the stage's committed lists) | `test_r2_probe_pilot_finalizer_*`, `test_two_list_stages_finalize_with_both_committed_lists_only` |
| 4 | `round33_run.play_chunk` runs a `check` after `run_job` and raises (stop flag set) before the worker can start another chunk; `round34_run.line_failures`, `chunk_failures`, `game_check` (the dispatched deal at that line, an exact integer, then `game_failures`); `LineWatch` checks the dispatched deal too | `test_r2_probe_live_watch_*`, `test_a_recorded_invalid_game_stops_the_worker_before_its_next_game` (real chunk wrapper, one worker, no pause; 4 cases) |
| 5 | `round34_run.rss_over_segments`: covered only with a covered reading of int peak for every watchdog segment; the pre-pool marker is gone | `test_r2_probe_rss_coverage_*`, `test_coverage_needs_a_covered_typed_reading_for_every_segment` |
| 6 | `round34_run.resume_failures` (exact int deal), `cached_line_failures` (finite `seconds`) | `test_r2_probe_resume_requires_*`, `test_resume_refuses_every_value_run_job_would_read_otherwise` (6) |
| 7 | `round34_check.mean_worker_s` (exactly `games` distinct one-game chunks, each once), `per_game_e2e` (a chunk timed twice is untimed), `pilot_outcome` (the timed chunks are the pilot's games); `round34_run.TimingLog` advances its cursor once written | `test_r2_probe_timing_log_retry_*`, `test_a_duplicate_timing_never_stands_in_for_an_untimed_game` |
| 8 | `round34_check.panel_recorded`, `export_panel` (a finished export refuses; an interrupted one is written again whole from the same certified OUT); `rust_shop_panel.record` replaces each shared table through a synced temporary file | `test_r2_probe_interrupted_panel_export_*`, `test_an_interrupted_shared_csv_write_keeps_the_old_file_and_a_retry_completes` |
| 9 | `round34_run.certify` calls `check_bindings` (balance, factor, caps and price derived again from the bound committed receipts); `write_receipt` relies on it | `test_certify_derives_the_caps_again_from_the_bound_receipts` |
| 10 | `rust_scripted_shop.round34_admission`: any set value, empty included, is typed (stage name of the table, list of `{name: str, sha256: str}`) before the lookup, else an admission of nothing | `test_r2_probe_malformed_set_admission_refuses_cleanly` (7) |
| 11 | `round34_check.first_difference` (fill-only `lhf_exec` rows and nonzero LHF summaries; a stream-free failure names its rule's stream via `RULE_STREAMS`), `compare_one` (identity-only: the failing field) | `test_r2_probe_fill_activity_*`, `test_fill_summaries_and_rule_failures_*`, `test_an_identity_only_difference_names_its_field`; `test_round34.test_comparator_names_an_identity_only_difference` |

### Fix round 2: classes

Every site in the Round 34 code where each class occurs, the probed ones included.

| Class | Site | Handling |
|---|---|---|
| Count instead of identity | `mean_worker_s` (Sol 7) | distinct (agent, chunk) keys, each once, one game each, equal to `games`; `pilot_outcome` also requires the timed chunks' (agent, deal) set to be the scanned games |
| | `per_game_e2e` | a chunk timed twice yields no sample (untimed), so `complete_timed` refuses |
| | `LineWatch` and the worker check (Sol 4) | the line at position i must be the chunk's i-th dispatched deal |
| | `rss_over_segments` (Sol 5) | every watchdog segment by number, not "the readings present" |
| | `certified_ledger` (last exit row's lines = games) and `done.json` `games` | counts only; identity comes from the checkpoint-set sha256 bound by done.json and the receipt, and from `scan_output`'s exact (agent, deal) set at every receipt and export (`verify` runs `list_pairs`' Counter and the scan before done.json) |
| | `complete_timed`, `fresh_price` (`both`), `panel_keys_failures`, `scan_output`, `list_pairs` | already by (copy, deal) sets or Counters |
| Working tree instead of committed bytes | receipts bound by a manifest: `check_bindings`, `check_manifest` (Sol 2, 9) | `check_committed`: the committed blob at HEAD must hash to the bytes read; `present_receipts` keeps reading the working tree (r2 probes call it on untracked files) |
| | the stage's own receipt at export: `stage_evidence` (Sol 2) | `check_committed` |
| | shared reconciliation: `write_receipt` (Sol 2) | `check_committed` on every other shared receipt |
| | the launch ledger: `reserve`, `admit`, `certify` (Sol 1, 2) | `ledger_rows(ref)` reads the blob at HEAD or AUTH_REF through `committed`, after `ledger_committed` (working tree = HEAD) |
| | `rust_scripted_shop.round34_fresh_helps` (worker) | reads the working-tree `fresh.json` but needs its sha256 to equal the logged one, which `check_manifest` verified as committed at launch |
| | list files (`round34_list`), code pins | sha256-pinned constants and the manifest's code pins with `tree_clean` |
| Missing or empty read as "nothing happened" | `ROUND34_ADMISSION=""` (Sol 10) | a set value is typed; empty is an admission of nothing |
| | a missing `rss/<segment>.json` (Sol 5) | uncovered |
| | ledger absent at AUTH_REF | no row: a first launch refuses |
| | `all_timings` with no folder or a malformed row | no sample: the price stays unresolved |
| | `resume_failures` with no `ckpt/` | a first launch: legitimately nothing to resume |
| | receipt `outcome` fields (`cross_host`, `mean_candidate_worker_s`, `e2e`) | already refuse on absence |
| Coerced types | resume preflight deal `int("980000")`, `int(Infinity)` (Sol 6) | exact `int`; `seconds` a finite number |
| | `scan_output`, `replay_games`, `panel_keys_failures`, `summary` (blinds, won, activity) | exact integers (`r29.is_int`) |
| | `LineWatch` and the worker check | exact integer equal to the dispatched deal |
| | `all_timings` (`n > 0` on a string crashed) | each field typed; a malformed row is dropped (no sample) |
| | `frac` (`Fraction("Infinity")` raised ValueError) | SystemExit |
| | admission `"stage": []` (Sol 10) | typed before the lookup |
| | `rss_over_segments` peak | int only |
| | `finalize_panel.list_pairs` / `ckpt_pairs` `int(x["seed"])` | left as is (shared script, other callers unchanged); in Round 34 `verify` the exact-typed `scan_output` follows it |
| | `round34_admits` `int(seed)` | the seed is the worker's dispatched deal (manifest lists, checked by `check_static`), not read back |
| Interrupted multi-file publication | panel export (Sol 8) | the three shared tables are each replaced whole; an export whose rows are not in all three is written again from the same certified OUT; a finished one refuses |
| | receipts, pairs CSVs | one file each, `publish_once` (fix round 1); an uncommitted receipt left by a stop is committed, then the retry returns the same bytes |
| | launch ledger row | written through a synced temporary file and `os.replace` (was an append that could tear) |
| | `manifest`: ledger row then pin | a rerun finds its row (same sha) and writes the pin |
| | `run`: results.json then done.json | done.json last, re-verified under the next segment (unchanged) |
| | `finalize_panel` | idempotent per file with `finalized.json` written last per step (unchanged); re-run on the 9,000-file tree is a no-op |
| | timings, rss readings | a torn timing line is dropped; rss readings via `write_atomic` |

**Readings and departures in this round.**

1. **Authoritative ref (finding 1).** The identity rule differs by moment. A reservation and a first launch need the
   key's single identity (no second host or OUT) in HEAD and at AUTH_REF; a resume needs only its own row at AUTH_REF
   as this checkout last fetched or pushed it; a certificate the row of its manifest that is the last row of its own
   OUT path at AUTH_REF (no fetch). So a losing row pushed later (by a merge or a rebase) blocks every first launch of
   that key but does not strand an OUT that already played, which got past a first launch while its row was the only
   one published; a reservation whose push was rejected never reaches AUTH_REF, so it neither launches nor resumes.
   The network is needed at `manifest` and at a first `run` only. After a rejected push the coordinator drops the
   reservation commit; the row is never merged or rebased onto the published ledger.
2. **A deferred Mac segment costs the RSS override (finding 5).** A segment with no reading (deferred, refused before
   its pool, killed, or a file lost) leaves coverage incomplete, so later stages use machine.py's count. The deferral
   is the likely case; writing the manifest right before `run`, in the same window, keeps it unlikely.
3. **`price` reads working-tree receipts** (a display; the fresh `manifest` checks them as committed).
4. **Two checks of each recorded game.** The worker check stops play at the game boundary; the driver's `LineWatch`
   look stays (Sol's probe drives it); the completion scan stays independent.
5. **Net lines.** Code grew by about 185 lines (scripts only): the evidence reader and fetch (1, 2, 9), the worker
   check (4), the export recovery (8), and the typed checks. Deleted: the pre-pool RSS marker, `CHUNK_GAMES`, the
   duplicate binding check in `write_receipt`, the redundant receipt clause in `check_manifest`'s clean-tree check.

**9,000 checkpoint files (rule 3; synthetic tree, Linux, no games).** The fresh stage's 9,000 one-game chunk files,
1 KB lines (file-count costs; the byte-proportional costs equal those of 25-game chunks), measured while a test suite
used one core: `R.chunks` 0.007 s; the driver's `LineWatch` 0.37 s to start and 0.14 s per idle look (once a second,
in the driver); the watchdog's `tree_bytes` 0.06 s per tick and `ckpt_newlines` 0.35 s (at spawn and exit); certify's
checkpoint sha256s 0.30 s; `merge_chunks` of 9,000 one-game parts 0.13 s and `check_merged` 0.08 s; `list_pairs` 0.44 s;
`finalize_panel.finalize` 315 s (it rewrites and syncs `finalized.json`, 2.3 MB at the end, once per file: quadratic in
the file count, a one-off at close-out), and its rerun 0.64 s. Resume preflight on the 4,500 fresh parent chunks with
real 176 KB lines: 8.9 s (0.79 GB), so about 18 s for 9,000. Not measured: `run_job` loads the model even for a fully
cached chunk, so a late fresh resume pays up to 9,000 loads (about 0.7 s each on Linux: up to 6,300 worker-s, about
9 minutes at W = 12, against the 108,000 s cap).

**End-to-end rerun (Linux, build check, not evidence).** The 12 `smoke_parent` games ran once at commit 543acb0ba under
the real watchdog, W=8, into a scratch folder, with the receipts and the launch ledger in a scratch clone whose remote
is a scratch bare repository (`results/build_fix2_e2e_linux/`: `run.sh`, `harness.py`). `manifest` fetched and reserved,
the row was committed and pushed, the first `run` fetched origin/round34-run and admitted it, the workers checked each
game at its boundary, and exit was 0. The worker check is pickled by reference to the module `round34_run` (`game_check`), as in the
harness, also when `scripts/round34_run.py` runs as `__main__` (changed after this run, so the real command takes the
path the run took). No game failed, so the stop path did not fire here (its tests do). Certified by segment 1 (835.992 s active, cap 50,620 s); the scratch receipt
passes after its bound-receipt and ledger checks: all 12 parent replays pass the archive comparator, coverage 23 LHF
decisions, 10 RR78 swaps, 11 AO changing firings. All 12 games carry one end-to-end time (sum 4,579.2 worker-s against
4,565.0 checkpoint `seconds` and 1,565.4 archived Mac `seconds`; slower than fix round 1's 4,068.8 because a test suite
held one of the 8 cores). RSS: 84 samples, 83 with a pool worker, 8 pool PIDs, none alive at the stop, largest gap
10.07 s, covered; m = 0.351 GB. Bytes per game 302,780.

## Fix round 3 (27 Nov 2026)

Brief: `round34/fix_brief_r3.md` (Sol r3 findings 12-14, `advisor/round34_build_review_sol_r3.md`). Each fix has a test
that failed before it, in `tests/test_round34_fix3.py`; Sol's three r3 probes are mirrored there and pass unchanged in
`advisor/round34_r3_tests/`.

| # | Fix (file: function) | Tests (`test_round34_fix3.py`) |
|---|---|---|
| 12 | `round34_run.write_manifest` writes the pin first, then the ledger row (`reserve`). A stop between them leaves a pin and no row; the retry with the same inputs finds the pin and reserves. A pin alone never admits: `admit` needs the row, committed and published. Supersedes the "ledger row then pin" row of the fix round 2 classes table. | `test_r3_probe_retry_manifest_*`, `test_a_stopped_manifest_never_admits_and_the_same_retry_completes_it` (stop at either write) |
| 13 | `round34_run.run` refuses a done.json only when its segment's exit row has code 0 (was: any exit row without the `signal` note). A segment that wrote done.json and then crashed is re-verified under the next segment, which alone can certify: `certified_ledger` needs the producing segment's code 0 as the last row. Capped and invalid OUTs are refused by the file checks before it; an unbounded ledger by the watchdog and `audit`. `round33_watchdog.py` and `round33_run.py` are unchanged. | `test_r3_probe_driver_crash_*`, `test_a_done_json_whose_segment_exited_0_is_never_run_again`, `test_a_crash_after_done_certifies_only_by_the_later_segment_that_reverifies` (real watchdog, two segments) |
| 14 | `round34_check.panel_recorded`: the export is finished only when the three shared tables hold the panel rows and every cell file `rust_shop_panel.record` writes for this OUT is on disk with the content it writes, decompressed (found by recording the same results into a scratch folder; a file that is missing, torn or garbled is incomplete, and a different zlib build's compression of the same content is complete). Otherwise `export_panel` writes the export again whole from the same certified OUT. `rust_shop_panel` is unchanged. | `test_r3_probe_export_retry_*`, `test_an_incomplete_cell_file_is_repaired_and_a_complete_export_is_left_as_it_is` (missing, torn, empty, garbled; `runs.csv.gz` and `identity.json`), `test_a_complete_export_compressed_differently_is_left_as_it_is` |
| T | `test_round34_fix2.test_r2_probe_certify_refuses_a_launch_ledger_that_differs_from_head` skips off the pinned Linux host, as its sibling `finished` tests do (test only) | |

**Readings.**

1. **A pin before its row (12).** A refused `reserve` (a stale checkout, or the key on another host or OUT) can now
   leave a new pin on an OUT that never played. It admits nothing: `admit` checks the pin against the logged sha256
   and then the published row. Running `manifest` again on that OUT replaces it. A stop after both writes asks to
   commit and push the row, which is now the right next step. The coordinator's commands are unchanged.
2. **A complete export retried (14)** records the panel a second time into a temporary folder (seconds) before it
   refuses. The cell files are still written without a sync; the retry repairs them instead.
