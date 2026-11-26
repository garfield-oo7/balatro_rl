# Round 34 build units 2-4: brief for the builder (27 Nov 2026)

Written by the Round 34 build-and-runs coordinator. The spec is the frozen pre-registration
`notes/decisions/rust_port/round34/prereg.md` (v4); where this brief and the prereg differ, the prereg wins and the
builder says so in its report. Facts: `round34/facts/prereg_facts.md`.

## Goal

Finish the Round 34 route so the coordinator can launch, on the MacBook, the smoke (24 games), the pilot (900), the
fresh stage (9,000) and, after a certified HELPS, the panel (900), each under `scripts/round33_watchdog.py`, and turn
each certified output into a receipt that admits the next stage. Build unit 1 is done (commits 41b74ccd8, 87fd4b845):
admission and refusals in `rust_scripted_shop.py`, `route_records`, the pinned lists in `round34/lists/`, and
`scripts/round34_check.py` (list builder, smoke reference table, smoke comparator, `dev-replay`). The 12 parent replays
matched the Round 29 archive on Linux.

## Data shape first: one stage table

Model the stages as one table (a registry), never as branches spread through the code:

| Stage | Lists played | Hosts | Chunking | Time cap (watchdog s) | Disk cap (bytes) | Requires (receipts bound in the manifest) |
|---|---|---|---|---|---|---|
| smoke | smoke_parent + smoke_candidate (24 games) | mac, linux (one OUT per host) | 1 game per chunk | from the shared smoke+pilot allocation (prereg 10) | shared 500,000,000 minus earlier smoke/pilot peaks | earlier smoke/pilot receipts that charge the balance |
| pilot | pilot (900) | mac, linux | pinned chunk size, >= W chunks | from the shared allocation | shared 500,000,000 minus earlier peaks | the same-host smoke receipt (passed) |
| fresh | fresh_candidate + fresh_parent (9,000) | mac only | pinned, >= W chunks | 108,000 (30 active Mac h) | 4,000,000,000 | pilot pass receipt; Mac smoke receipt; after a Linux pilot also the Linux smoke and the cross-host candidate comparison; price P <= 27 h at the launch W |
| panel | panel (900) | mac | pinned, >= W chunks | 14,400 (4 active Mac h) | 500,000,000 | the certified fresh HELPS receipt, its sha256 given as a launch input and checked against the committed file |

A **receipt** is a committed JSON file per certified stage output (one schema, `round34-receipt-v1`): stage, host,
OUT basename, manifest sha256, the certification's bound hashes (checkpoint set, results bytes, watchdog ledger),
audited watchdog seconds and peak bytes, and the stage's outcome block (smoke: comparator result, candidate validity,
coverage, cross-host agreement if any, per-arm worker-s per game, bytes per game, available memory, m and its
coverage flag, swap, W; pilot: S, N, B, spreads, pass/kill, mean candidate worker-s, bytes per game; fresh: the V-B
verdict block; panel: validity and export keys). The next stage's manifest binds each receipt it depends on by sha256.

## What to build

1. **`scripts/round34_run.py`** (new): `manifest` and `run` commands on one OUT per stage, Round 33 pattern. **Import
   `round33_run`'s generic helpers** (host id, git trees, clean tree, refuse optimized, model sha, manifest sha,
   type checks, chunking, `play_chunk`/`play`/pool stop, ckpt line counting, atomic write, watchdog env and parent
   checks, ckpt set hashes, the watchdog ledger audit in `certify`) rather than rewriting them. Every reimplemented line
   reopens review: Round 33's driver took five review rounds. Where a helper is Round 33-specific, wrap or parametrize
   the smallest piece and say why. `round33_watchdog.py` stays unchanged.
   - Manifest (prereg 13 item 3): stage, list names and hashes, six model pins (`final.zip`) plus the six training
     `manifest.json` sha256, code pins, git trees of scripts/ native/ tests/, host id (pins in `round33_run.HOST_PINS`),
     the host wheel (`shop22_check.PLATFORM_ENGINES`), W, chunking, caps, bound receipts and balances. Exact agreement
     between the committed list, the checkpoint keys and the result keys.
   - Admission before any game: model files and manifests by sha256 (a missing manifest blocks launch), code and trees,
     host, clean tree, watchdog present with the manifest's caps, the Round 34 admission env set for exactly this
     stage's lists, and the stage's required receipts.
   - One approved OUT and manifest sha256 per stage (per host for smokes), in a launch registry beside OUT (Round 33
     `round33_launches.tsv` pattern). Resume only the same OUT, manifest, host and caps. Before resuming refuse torn,
     duplicate, extra or mismatched checkpoint lines.
   - Certification: only the producing watchdog segment whose successful exit is the ledger's last row; within both
     caps; audited checkpoint line count equals the complete certified game count; binds the approved manifest,
     checkpoint set and results bytes. A capped OUT never resumes and is unresolved.
   - **Peak worker RSS (m)** during the smoke (prereg 13 item 3, word for word): sample `ps -o rss=` over the worker
     PIDs every 10 s from pool start through worker exit, and `resource.getrusage(RUSAGE_CHILDREN).ru_maxrss` after the
     pool joins (bytes on macOS, KB on Linux); m = the larger, in GB of 2^30 bytes. Record both readings, swap in use,
     available memory, and per-segment coverage; a resumed smoke takes the largest peak across segments, and its m may
     authorize a worker override only if every segment was covered through worker exit.
   - **Pure functions with worked-example tests** for prereg 10: the shared smoke+pilot time balance (14,400
     Mac-equivalent s; Mac stages at face value; Linux by the pinned conversion factor; the 900 s Mac smoke reserve;
     floors), the Linux conversion factors (smoke: `(12/103.449)/(W_Linux/258.6)`; pilot: `R_Mac/R_Linux`), the shared
     disk balance, the Mac worker rule (largest W <= 12 with available >= 1.5 + W x 1.25 x m, used only if it beats
     `machine.py`'s count; m = 0.37 for sizing the smoke itself; unrounded values), the fresh price
     `P = 1.10 x 4500 x (c + p) / (3600 x W)` with `p = 103.449 x sum(Mac smoke parent worker-s) / sum(archived worker-s
     of the same 12 games)` and `c` per prereg 10 (transfer after a Linux pilot), the 27 h launch margin and the "close
     unresolved if P > 27 h even at W = 15" rule. The archived worker-s of the 12 smoke games come from the pinned smoke
     reference table's archive files (`seconds` in each line). A command prints the price inputs and result for the
     launch row.
2. **`scripts/rust_scripted_shop.py`**: replace unit 1's panel-stage stub with the real check: the panel admission
   carries the fresh HELPS receipt's sha256; the worker verifies the committed receipt file hashes to it, says HELPS,
   and binds the pinned fresh lists (Round 29 `verdict_sha256` pattern).
3. **`scripts/round34_check.py`** additions:
   - Validity of a stage output: every listed game exactly once, no masked action, no dead end, no truncation, identity
     as pinned (reuse unit 1's identity check).
   - Smoke receipt logic: parent comparator (unit 1), candidate validity and identity, the coverage rule over the 24
     games (>= 1 LHF decision, >= 1 RR78 swap, >= 1 AO changing firing), the cross-host candidate comparison when both
     hosts smoked (same stream and outcome checks), the measurements above. On failure the report names, per
     differing replay, the first differing stream, key and step and whether play or identity differs.
   - Pilot gate (prereg 6): `b(k,d)`, `w(k,d)` against `pairs.csv` `world_*`; S, N over 900 copy-deals; spreads over the
     300 deals; pass iff S >= 90 and N >= 0; blinds spread stop 3.46; missing/invalid game = unresolved. Integer sums.
   - Fresh verdict V-B (prereg 7): per deal copy-mean differences, `round28_check.interval`, HELPS / HURTS / UNRESOLVED,
     win interval always reported; only on a complete certified stage.
   - Secondary readouts (prereg 9) as a report dict: per-lineage differences, wins gained/lost, mean blinds and win
     rate per arm, end ante and blind, Boss losses Antes 4-8, scripted-rule activity, cost, bytes.
   - Pairs export to `data/round34_p_lhf/` (pilot and fresh), and the certified panel exporter: validate the exact
     3 x 300 panel keys, then call the existing `record_results`. The generic CLI gates in `rust_shop_panel.py` stay
     unchanged. The same evidence checks run before every export.
   - `receipt` command writing the stage receipt from a certified OUT.
4. **Tests** (`tests/test_round34.py` or a second file): admission and refusals incl. the panel receipt; resume refusals
   (torn, duplicate, extra, mismatched lines); certification (last segment, caps, line count); receipt binding and
   refusal of a stage whose receipt is missing, failed or tampered; the exporter's key check; gate and verdict
   arithmetic on fixtures with hand-computed answers; the prereg 10 functions on worked examples (include the prereg's
   own figures: 23.71 h at W=12, 25.86 h at W=11, 28.45 h at W=10 at c = p = 103.449; the per-worker limits 0.47 GB
   for W=12 and 0.51 GB for W=11 at 8.5 GB available). Behaviour, not implementation.
5. **A short design note** `notes/decisions/rust_port/round34/build_design.md` for the reviewers: where each prereg
   rule lives (file:function), what is imported from Round 33 unchanged, and any place the code departs from the
   prereg text and why.

## Rules

- Do not edit `prereg.md`, the facts, or the campaign log. No `native/` or observation code. Remove no files you did not
  create. Do not push.
- Play no game except fixtures you need for tests; never a candidate game on pilot ranks 0-299, nothing on
  927000-928499, nothing on 100000-100299. A tiny end-to-end check of `run` under the watchdog may use the 12
  `smoke_parent` games on Linux into a scratch folder (never `jobs/`), at most once, under `nice`.
- Commit in small units, each after its tests pass. Linux Python: `.venvs/py-rust023/bin/python`.
- Keep it small. Round 33's driver is 1,152 lines; this one should be much less because it imports.
