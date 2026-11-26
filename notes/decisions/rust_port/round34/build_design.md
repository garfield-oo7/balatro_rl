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
  (`open(..., "x")`). Receipts live under `notes/`, so committing one moves no bound git tree.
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
| 13.3: one approved OUT and manifest per stage (per host for smokes) | `round34_run.write_manifest`, `admit`, `run` (registry `round34_launches.tsv` beside OUT) |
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

1. `launches(out, registry=REGISTRY)` and `register(..., registry=REGISTRY)`: Round 34 keeps its own registry file.
   The racing-registry test's stub now passes the argument through.
2. `play(out, doc, timings=None)`: returns each chunk's end-to-end worker-seconds. The price needs per-game seconds,
   and `play` only returned the sum.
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
9. **Finalize with two list files.** `finalize_panel.list_pairs` takes one committed list file. The smoke and fresh
   outputs play two, so they finalize without `--list`; `list_pairs` still checks results and checkpoints against
   the manifest's lists. Open for prereg 13 item 5.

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
