# Round 32 Phase 2 build stage 2a: build report (25 Nov 2026)

**Goal.** Build the modules that produce every Phase 2 score, so that the frozen acceptance tests
(`tests/test_round32_p2_stage2a.py`, 40 tests, red at `dc8f275d2`) pass with no test edited. The modules are the two
arms and their continuation, target recording, and the dispatcher with worker isolation, caps, resume and the
timing and D rule.

**Commits** (branch `round32`, not pushed): `d8c1042cf` arms and policy, `f410c390a` dispatcher, `7902bb36f`
dispatcher fixes (battery pause, charge on failure, stderr tail), and the report commits.

## Not wired yet (the coordinator needs these before the timing batch)

1. **No command writes UNITS.json from Phase 1 documents.** `build_units(allocation, docs_of, first_of, gate)` exists
   and passed a smoke test on synthetic capture documents. The two loaders it takes are not written: one reads a
   game's Phase 1 capture documents, the other reads the Phase 1 first-point key [step, order, kind] per (rule, copy,
   deal). Writing them means opening Phase 1 files, which the firewall forbids.
2. **No command writes DLOG.json.** `choose_D(receipt, remaining_cap, workers, frames)` returns the D log. Nothing yet
   reads the receipt and the ledger, computes the remaining cap and writes the file. Without `frames`, `choose_D` calls
   `alloc.load_frames()`, which opens the Phase 1 result. No test or probe called it that way.
3. **Output size may pass plan 9's 1 GB cap.** See "Output size" below. The unit file format was left unchanged,
   because stage 2b's needs are not known here.

## Modules

### `scripts/round32_p2_policy.py` (P32 and the arm record)
- `Arm` holds one arm of one draw: the live bare `Game`, the trace, the hand-decision counter, the exit cash, the
  refusal and face-down flags, the blinds entered, cleared and saved, and K4's held card.
- `step(arm, action)` is the only way an arm moves. It steps the engine and appends `{action, fields, hash}`. It stops
  the arm with "private history" when the board then holds Fortune Teller or Satellite.
- `hand_decision(game, draw_seed, t)` applies A4 item 2's face-down rule (the shortest tuple `Game.check` accepts,
  then the lexicographically smallest positions). Otherwise it runs `round24_clear.policy_step` on A4 item 6's preview
  copy: the deck comes from `round32_p2_map.preview_deck` and the seed is `<draw>/P<t>`. The chosen action must be
  legal on the live arm.
- `s32_next`, `s32_buys` and `run_s32` implement S32: while a joker slot is free, buy the first joker in displayed
  order whose cost is at most the displayed cash.
- `horizon(public)` returns plan 6.4's cells.
- `play_horizon(arm, public, seed, first_hand)` plays P32 to game over or the `round_eval` of the last horizon cell.
  Each blind's cell is bound at entry (A6 item 21). The Ox is checked after SelectBlind (A6 item 11). A Mr. Bones save
  is chips below the blind's target at `round_eval` (A6 item 8). A tag-opened pack is skipped (A6 item 1). Later shops
  run S32, AO v1 and NextRound, with no RR78.

### `scripts/round32_p2_arms.py` (deliverable 1)
- `play_pair(public, descriptor, bank, draw)` returns the B1 pair. It makes one `rebuild` per draw and clones it for
  each arm. Map refusals come back as an unsupported pair carrying the map's message.
- The control takes the recorded first decision.
  - At an in-scope exit or a kind (b) point, the recorded RR78 decision runs through `round32_rr_bare.fire` with its
    hard guards. A refusal gives "control refusal: <guard>".
  - Another kind (a) action is checked for engine legality. A refusal gives "control refusal: first action". After
    it come SkipPack for a pack the baseline opened, S32, and the exit sequence (RR78 adapter, AO v1, NextRound).
  - At kind (c), the arm applies AO v1 and NextRound only.
- A roster rule's treatment runs `_candidate` and then the same route, with these differences:
  - A refused recorded RR78 decision runs the adapter from the same count (A6 item 6).
  - Another recorded action also needs its debit to be at most the displayed cash (A6 item 19). A refusal skips it and
    sets `refused_first_action` (A4 item 1, and the coordinator ruling on a card that is gone).
  - K12's treatment enters the exit sequence directly.
- The null rule (rule and candidate None) follows the control route (A6 item 16).
- The candidate sequences:
  - K1: BuyAndUse, else BuyCard then UseConsumable.
  - K4: buy, then one U_T try at the first hand decision of the next blind.
  - K11: redeem.
  - K2, K5, K7, K9: open the pack, then `pack_pick` until it closes.
- `u_t` and `pack_pick` read the bare game through `round32_rules.resolve`, `t_star`, `context` and `fits_brief`.
- `isolation_state` is the `random` state, numpy's global state and the canonical bytes of both inputs. It is checked
  around each arm, on the caller's own objects.
- Each ARM also reports `adapter_rr78`, whether an adapter-run RR78 decision ran.

### `scripts/round32_p2_dispatch.py` (deliverable 3)
- `work_units(allocation)` follows A4 item 8.
- `prepare(rule, docs, first, gate)` does the join, then `round32_p2_check.scorable`, then the gate branch.
- `control_lacks_rr78(gate, descriptor, public)` is the one named function for plan 6.2's gate-failed branch.
- `build_units(allocation, docs_of, first_of, gate)` writes the UNITS.json rows. It takes its loaders as arguments.
- `choose_D` and `check_receipt` follow A4 item 8 and A6 items 2-4, 17 and 18.
- `deny(roots)` is one audit hook on `open`, `os.listdir` and `os.scandir`. It resolves each path with `realpath`
  when it is called.
- `worker_argv` and the `worker` mode implement the worker. A worker installs `deny` before it reads stdin.
- The CLI has `timing` and `run` modes. One loop owns each launch: spawning, reaping, the hard cap less every ledger
  charge, 1.5 x the forecast less the run-mode charges, SIGTERM, and kill on stop. The loop drains each worker's pipes
  in a thread.
- **Battery pause** (A6 item 17, plan 10). Every 30 s (Round 31's `POWER_EVERY`) the loop samples `power()`. On macOS
  that is `pmset -g batt`, which must say AC Power; an error reads as battery. On battery the loop freezes every
  worker (SIGSTOP), dispatches nothing, and resumes (SIGCONT) when AC returns. Paused time is left out of the ledger
  charge, out of both limits and out of worker active seconds. Each pause and resume goes to `OUT/power.jsonl`.
  Other hosts always run. A synthetic check (the probe patched to report battery for 5 s of a 13 s run, output under
  `jobs/`) charged 7.3 s and logged one pause and one resume.
- The ledger row is written in the loop's `finally`, so a launch is charged even when the dispatcher fails. A
  dispatcher error while keeping a result counts as a failed worker, with its message. A failed worker's row keeps
  the last 2000 characters of its stderr, so an isolation AssertionError can be told apart from other failures.
- OUT holds `binding.json`, `power.jsonl`, `units/<unit>.json` (written to a temporary file, then renamed), `workers.jsonl`,
  `timing_receipt.json` and `exit.json`. The ledger gets one row per launch that spawned a worker.

## Test results

| Suite | Result |
|---|---|
| `tests/test_round32_p2_stage2a.py` | 40 passed, 0 failed. Final run at `7902bb36f` with `--basetemp` under `jobs/round32_p2_stage2a/` (off `/tmp`), clean, 292.4 s. |
| stage 1 (`test_round32_p2_stage1.py`, `_r1`, `_r2`, `_r3`), `test_round32_p2_alloc.py`, `test_round32_p2_map_vectors.py`, `test_ao_rule.py` | 117 passed. Final run at `7902bb36f` with `--basetemp` under `jobs/`, clean, 321.9 s. |

**Reruns after a write error.** One test was rerun after a write error:
`test_round32_p2_stage1_r3.py::test_G5_programmatic_entry_refuses_code_it_cannot_trace_to_source`. In the first
combined run (at `f410c390a`) it failed with `OSError: [Errno 122] Disk quota exceeded`. `/tmp` is a tmpfs with a
per-user quota (`usrquota`), and other projects' scratch folders were using it. Rerun alone, it passed. Both final runs
above put pytest's temporary folders under `jobs/` and had no write error. No other test was rerun after an error.

No test was edited, skipped or weakened. Nothing failed to pass. No test exercises the "control lacks RR78" path
beyond `test_q8_prepare_gates_every_anchor_and_holds_the_m2_ruling` (gate fail and incomplete), which passes.

## Judgment calls where the frozen texts are silent (for the reviewer)

**Arms and P32**
1. **Each arm plays to its own stop.** A6 item 7 says to stop the pair at an unsupported condition. Q1 compares the
   null rule's two traces on unsupported pairs too, so both arms always play, each to its own stop. Every cell of an
   unsupported pair is "unsupported" and carries the pair reason. The control's reason comes first when both arms
   stopped. The cost is extra play on pairs that score nothing.
2. **The acquisition check is wider than the reference.** "Private history" fires after any step that leaves Fortune
   Teller or Satellite on the board. That covers S32, RR78 trades, a recorded BuyCard of either joker, and engine
   effects such as Riff-Raff. The test reference checks only S32 buys and RR78 trades. The wider check follows A3
   item 2 ("either arm acquires either joker"). No test case reaches the difference.
3. **A candidate the engine refuses stops the arm.** An unresolvable or refused candidate, or K1's fallback use,
   stops the arm with "candidate refusal: <what>". The qualifying walk requires the candidate to be legal, so this
   should not happen.
4. **A policy action the engine refuses stops the arm.** This covers S32's buy, SelectBlind, CashOut, NextRound,
   SkipPack and K4's use. The reason is "unreconstructable action: <type>", per plan 6.3's "an unreconstructable
   action". Without the check, such a state would raise and crash the worker.
5. **Reason strings follow the reference where it names them.** These are "no legal play" (face-down, no legal
   tuple), "unreconstructable preview", "blind progression", "unknown targeting" and "phase <name>".
6. **Malformed input raises.** `play_pair` raises a map `Malformed`, which is an input error, and does not return it
   as a pair result. A rule outside the roster, a bank other than A or B, or a negative draw raises ValueError.
   `prepare` runs the checker first, which turns `Malformed` into "reconstruction gap".
7. **K1 checks BuyCard first.** The treatment checks BuyCard's legality before it tries BuyAndUse. K1's trigger needs
   a free consumable slot, so BuyCard is legal whenever BuyAndUse is.

**Dispatcher**

8. **Shrink path.** A6 item 3 searches equal integer caps 599 down to 1 with `allocate(frames, c, c)`.
   `alloc.shrink(fraction)` would give `floor(600 x c / 600)`, which differs from c at 97, 110 and 233. A6 takes
   precedence over the brief's "through `round32_p2_alloc.shrink`".
9. **Own join, not the gate's.** `prepare` does not import `round32_replay_gate.bound_decision`. The gate's docstring
   says scoring modules never import it, and another child is editing it. The join is written in the dispatcher:
   - the anchor row is unique by [step, order, kind] and belongs to the records' copy and deal;
   - both artifact keys and the public digest match the row;
   - the firing's key is the row's `rr_firing` and is unique;
   - exactly one evaluation names the row, and its k equals its position;
   - k = 0 is the NextRound exit proposal and k >= 1 is the kind (b) point with `rr_k` = k;
   - the firing's visit and step are consistent with the row;
   - trade legs come from helpers k and k+1;
   - the facts pass `rb.count_failure` and `rb.decision_failure`.

   Any miss gives "reconstruction gap". The join is lighter than the gate's `archived_firing`: it does not re-hash
   blobs or check r_pairs.
10. **Reason precedence in `prepare`.** A join gap comes first, then the checker's reason, then "control lacks RR78".
11. **The gate-failed branch (`control_lacks_rr78`).** The coordinator's interim ruling says a state is unscorable if
    any draw of either arm runs an adapter-run RR78 decision. `prepare` must decide before play, so the route decides:
    - Never: at kind (c) or outside Antes 4-8.
    - Certain: after a kind (a) non-exit action, in K12's treatment, after a recorded reroll, or with no recorded
      decision.
    - Possible, and counted: a recorded trade under a non-null rule. A refused replay in the treatment runs the
      adapter, depending on the draw.
    - Never: a recorded stop. Both arms replay it.

    The test covers only recorded rerolls. A later amendment changes this one function. Each ARM's `adapter_rr78`
    flag records what each draw actually ran.

    The route classes beyond recorded rerolls, and the ARM's `adapter_rr78` flag, were written before the
    coordinator's gate message and go beyond the frozen test. They are left as they are, because any trimmed form
    would build in a reading of its own.

    **Moot since the gate passed.** The coordinator reported the binding replay gate verdict as "pass" (`2a529f631`),
    so production `prepare` calls use gate "pass" and this branch never fires. Deferred reading (2) is moot. The
    function stays only because the frozen Q8 test requires the fail and incomplete refusals. Nothing was built or
    tested on this path beyond that test.
12. **A rule that does not select at the anchor.** If `rules.evaluate(rule, row, public)` is not "select" at the
    anchor, the result is "reconstruction gap", because the frozen candidate cannot be built.
13. **The recorded first action at kind (a).** If the row's proposal is NextRound, the first action is NextRound,
    with the RR78 facts when the anchor is in scope. Otherwise it is the row's `resolved` action, mapped from the
    capture's type code. Kind (b) and kind (c) use NextRound.
14. **The routing token.** The token is `u-` plus 24 random hex characters (`secrets`). It is fixed once in UNITS.json
    and bound with it.
15. **The resume binding.** It holds:
    - the SHA-256 of every `scripts/` module in the static import closure of the dispatcher and the arms (72 files;
      broad, so any edit there refuses a resume);
    - the canonical UNITS.json content;
    - the banks;
    - the whole D log (D, forecast, caps, host, workers);
    - `--cap-seconds`.

    A run is also refused when its host or `--workers` differs from the D log, when the D log is a shortfall, or when
    D is not 256, 128, 64 or 32.
16. **Timing mode details.**
    - It refuses an OUT that already holds a receipt (A6 item 18 keeps the receipt fixed).
    - A cut launch writes a receipt with `complete: false` instead of no receipt.
    - Workers compute every pair, and the dispatcher checks the token and the pair counts, then discards the output.
17. **More denied roots.** Workers are also denied the ledger, beyond A6 item 15's roots.
18. **Worker log rows.** `workers.jsonl` also gets a row for each killed worker, with status "killed".
19. **Production wiring is not exercised.** `build_units` takes its loaders as arguments. It was smoke-tested on the
    synthetic capture documents only: gate "pass" gives an ok unit with RR78 facts, candidate and cells; gate "fail"
    gives "control lacks RR78". The loaders that read Phase 1 capture documents and first-point keys are not written,
    because the firewall forbids opening those files. `choose_D(frames=None)` falls through to
    `alloc.load_frames()`, which opens the Phase 1 result. No test or probe called it without `frames`.

## Cost per work unit at D = 32 (forecast input)

**Method.** Timing mode ran through the real path: `round32_p2_dispatch.py timing`, 4 workers, both banks, D = 32, so
64 pairs per unit, with worker start-up included. It ran on 8 Round 24 development units (`_rule_case` anchors 0 of
K2, K4, K5 and K11). Each anchor was used as captured (Antes 4-6) and again moved to the shop before the Ante 7 Big
blind. Host: the Linux box, 8 physical cores. Load average was 4.5 before the run, because another child was running.
A follow-up in-process run of 8 draws per unit recorded what each unit plays.

| Units | Active s per unit (D = 32) | Seconds per pair | Blinds per arm | Hand decisions per arm | Pair status |
|---|---:|---:|---:|---:|---|
| Antes 4-6, as captured (4 units) | 54.8, 57.9, 60.5, 61.0 (mean 58.6) | 0.63-0.77 | 4.9-6.0 | 18-25 | 8 of 8 ok |
| moved to the Ante 7 Big (4 units) | 24.3, 24.7, 25.2, 25.6 (mean 25.0) | 0.28-0.31 | 1.0 | 8 | 8 of 8 ok |

- **Measured.** The batch took 104.4 s of wall time and 333.9 summed active seconds. The elapsed factor is 104.4 x 4 /
  333.9 = 1.25. Peak RSS was 65 MB per process.
- **Inferred.** The moved anchors lose their first blind, because an Ante 4-6 board cannot clear Ante 7. So 25 s per
  unit is a floor: a fixed cost of the qualifying visit (RR78 with R's estimator, AO) plus one blind. A production
  Ante 7-8 anchor plays up to 6 blinds (A7 Small through A8 Boss). The 6-blind development units, at about 59 active
  seconds per unit on this box at W = 4 under load, are the better guide to a unit that survives the horizon.
- **Guess.** Allow 25-60 Linux active seconds per work unit at D = 32 for the forecast, scaled by D/32. The
  production timing receipt replaces this number.

**Benchmark checklist** (a ballpark: one run of each unit).
- **n and load.** Each unit ran once (n = 1), at load average 4.5 with another child on the box. Treat the numbers as
  a ballpark, not a forecast.
- **Limiter.** Simulation inside the worker: P32's preview-best-play previews every 1-5 card combination at each hand
  decision, and RR78 runs R's estimator in the qualifying visit. Worker start-up is 0.61-0.68 s (3 runs: a worker
  given 64 instant map refusals), about 1-3% of a unit.
- **Errors (question 4).** The receipt is complete with 8 of 8 units. No worker failed. In the follow-up, 64 of 64
  pairs were ok.
- **Work happened (question 7).** The follow-up counted blinds selected and hand decisions from the traces (table
  above).

## Output size (plan 9: 1 GB cumulative per machine)

- **Measured.** One run-mode unit at D = 32 (64 pairs, full traces) wrote 693,168 bytes for the 6-blind development
  anchor (201,385 gzip) and 292,543 bytes for the 1-blind moved anchor (68,122 gzip). Output went under `jobs/`.
- **Inferred.** A6 item 8's work units number at most 1,200, one per selected unit; anchors shared across clear targets
  make it fewer. The exact count needs the Phase 1 frames, which were not read.

| D | Raw MB per 6-blind unit | Raw GB at 1,200 units | Gzip GB at 1,200 units |
|---:|---:|---:|---:|
| 32 | 0.69 | 0.83 | 0.24 |
| 64 | 1.39 | 1.66 | 0.48 |
| 128 | 2.77 | 3.33 | 0.97 |

- **What this means.** At D = 64 or more, the raw unit files can pass the 1 GB cap. The pre-registered estimate was
  under 50 MB. Options for the coordinator:
  - gzip the unit files (fits up to about D = 64-128);
  - drop the per-step `hash` and `fields` from stored traces and keep the action names, outcomes and flags (a
    stage 2b question);
  - keep full traces for a fixed sample of draws only.

  None of these was applied.

## Firewall

The work used Round 24 development states, states derived from them by public edits, and synthetic documents only. No
Phase 1 state, saved smoke state, fixture or result file was opened, and `runs/round32_phase1` was not touched. It ran
on Linux only, with at most 4 workers. It produced no Phase 2 score and no rule effect.

## r1 fixes (25 Nov 2026)

**Goal.** Close Sol's stage 2a review r1 (`notes/decisions/advisor/round32_p2s2a_code_review_sol_r1.md`) under the fix
brief `p2_stage2a_r1_fix_brief.md` and its 12 coordinator rulings. Commits on `round32` (not pushed): `0b272e9cd` (code,
writers, extra tests, stage 2a test edits under rulings 1 and 2), `bb2e04060` (one stage 2a setup line beyond the
rulings, judgment call 1), `bd6e6f5b1` (after the advisor's final check: an open battery pause no longer spends the
deadline, firing fields required, size evidence copied under `facts/`), and the report commits.

### Per finding, what changed

**Arms and policy** (`round32_p2_arms.py`, `round32_p2_policy.py`)
- **A1.** The control plays first. Once it stops, the treatment does not act. A rule's treatment is reported unplayed:
  no trace, the shared start hash, every cell unsupported. The null rule's treatment carries the control's identical
  record, so Q1's trace equality holds without extra play.
- **A2.** `_debit` returns None when a fact it needs is missing. A free action (debit 0) replays on legality alone,
  also at negative cash. A known positive debit above cash is skipped and flagged (A4 item 1). An unknown price or
  free-reroll count stops the arm with "unknown price", before any step.
- **A3.** `_k4_try` keeps the Tarot (returns None) when the engine refuses U_T's use. Unknown targeting still stops.
- **A4.** After SelectBlind the settled ante and `blind_on_deck` (marked Current) must be the entered cell, else
  "blind progression". At `round_eval` the state must belong to that entry before a clear is credited: same slot,
  Current or Defeated, at the entry's ante, or ante + 1 after a Boss. A development run showed the engine has already
  advanced the ante at a Boss's `round_eval` (A5 Boss reads ante 6).
- **A5.** `route_failure(descriptor)` checks rule, candidate and point kind: rule and candidate both None, or a roster
  rule with its plan 4.3 action type (K1, K4 BuyCard; K2, K5, K7, K9 OpenBooster; K11 RedeemVoucher; K12 NextRound), an
  integer entity (none for K12) and no targets; K12 only at kind (a) after the network's own Reroll or BuyCard
  (`round32_rules.evaluate`). `play_pair` raises ValueError before any step. `prepare` refuses with
  "reconstruction gap", and `_candidate` refuses an entity action with no public entity (ruling 7).

**Dispatcher** (`round32_p2_dispatch.py`)
- **D1.** The join now matches the gate's `bound_decision` evidence, without importing it. The full point names
  exactly one decision row and exactly one record in each artifact. The row id is unique. Both artifacts are the
  game's. Every blob the record names (public parts, hidden tree, permutation) hashes to its name. The firing key is
  `copy:deal:visit:step` of this game, the row's visit and the start step, with row step = start + k. The evaluations
  run k = 0..n-1, with "reroll" exactly before the last, and the firing's count and stop fields agree with them. Helper
  types are exactly n-1 Rerolls with no entity, then a sale and a buy for a trade, each at start + i, with no card
  selection. The trade legs are the chosen pair. r_pairs population stays replay-gate work, as Sol ruled.
- **D2.** `build_units` never raises on a missing loader result. A missing first key, missing documents or part,
  documents of another copy-deal, a repeated unit key, or a failed join is one refused row with the work unit's
  identity. Precedence: join gap, then the checker's normalized reason, then the candidate gap and A5, then the gate
  branch. So a pack anchor reaches "unsupported" even where the shop rule cannot select. Each prepared result and
  UNITS row has a new "detail" key that keeps the map's message (for example "an owned voucher...") on the dispatcher
  side.
- **D3.** `input_failure` checks the map's descriptor schema (exact keys at every level), cells and token, A5, and the
  map's full public schema. `_launch` runs it on every unit before the first spawn (ValueError, nothing spawned), `_run`
  and `_timing` refuse before launch, and the worker checks again. Deny roots follow ruling 4 (judgment call 12).
- **D4.** `check_receipt` refuses more than 20 timed units. `choose_D` refuses a frame that allocates no work unit.
  `_run` scores only under a D log that `verify_dlog` accepts (the DLOG spec in the writers header). It checks host
  and workers, D and no shortfall, the hard cap, the receipt (check, digest, host, implementation), the units (digest,
  order, count), the embedded allocation (digest, caps, zero strata) and the ledger (path, recorded bytes are a
  prefix). Anything else exits "refused" with nothing spawned. The binding also holds the full D log, so a change
  refuses a resume.
- **D5.** The forecast is the cancelled formula, wall x D/32 x allocated / timed, computed and compared with exact
  fractions. A forecast equal to 0.8 x the remaining cap fits, and one ulp less cap drops to the next D.
- **D6.** Units are inherited only under a matching prior `binding.json`, and only when `unit_problems` finds nothing
  wrong: identity, token, D, both banks with D records at their bank and draw, a status and both arms, one cell set
  among the unit's cells, and traces exactly on draws 0-3. Anything else is rerun. A unit file in an OUT with no prior
  binding is rerun. `_publish` writes a temporary file, syncs it, renames it and syncs the folder.
- **D7.** The deadline and SIGTERM are rechecked before every spawn, after result processing and after a power
  probe. Each worker's end is recorded when its pipes close (`_Proc.t_end`). Active seconds and the ledger charge end
  there, not after result processing. In cleanup the ledger charge is written first and diagnostics after it. Any
  exception marks the launch "failed" in the ledger. The deadline leaves out battery-paused time, an open pause
  included (the advisor's final check found that the first version of the recheck counted an open pause; fixed in
  `bd6e6f5b1`, with a test). Ruling 5: `ledger_lock` takes an exclusive `flock` on the host
  ledger for the whole launch. `main` takes it before reading the charges, and `_launch` takes it again (re-entrant
  in one process). A second launch raises LedgerBusy at once; `main` returns 2 and writes no exit marker.

**Storage** (coordinator ruling under "Stored output and disk")
- `OUT/units/<unit>.json.gz` holds gzipped JSON (`mtime` 0, so the bytes are reproducible). Every draw keeps its
  full pair record: bank, draw, status, reason, cash difference, and every arm key (per-cell outcome, reason and save,
  exit cash, five flags, hand decisions, adapter use). "trace" and "start_hash" are kept for draws 0-3 of each bank
  only. The file also carries "cells" and "D".
- `read_unit(path)` (ruling 9) reads it, and resume validation uses it.
- `--disk-cap-bytes` (default 10^9, plan 9) is checked twice. A run does not launch when OUT already holds at least
  the cap. A publish that would take OUT past the cap is not written; the worker row is "failed" and the run exits
  "failed" with the reason in `exit.json` "error".

**Ruling 12.** `binding.json` holds `runtime()`: `balatro_wrappers.engine_provenance()`, `sys.version` and
`sys.executable`. A change refuses a resume.

**Writers.**
- `round32_p2_units.write_units` recomputes the full-cap allocation and runs the roster check. It resolves each work
  unit's first key from the one game in the rule's roster window; none, or a game listed twice, gives no key. It
  prepares every unit through `build_units` and writes the list atomically.
- `round32_p2_dlog.write_dlog` checks the allocation, the units and the receipt as the header says. It computes the
  remaining cap from every ledger charge, calls `choose_D`, calls `units_of` only on a shrink, and writes the units
  and the D log atomically. `assemble` builds the binding fields, and `_cli` uses it.

### New judgment calls

1. **A stage 2a setup line beyond rulings 1 and 2.** `test_q8_resume_reuses_finished_units_only_under_the_same_binding`
   writes its own plain D log (`dl.write_text(json.dumps(dlog))`, test line about 2690) for a subprocess run outside
   `_cli`. D4 requires `_run` to refuse that D log, so the test cannot pass under the two rulings. The line now writes
   `_bound_dlog(dlog, units, led, 3600.0)`, the helper `_cli` uses. No assertion changed. It is its own commit
   (`bb2e04060`) so it can be reverted on its own.
2. **Two stage 2a checks left vacuous.** `test_q8_an_isolation_failure_stops_phase_2` (`glob("*.json")`) and
   `test_q8_dispatch_stops_at_one_and_a_half_times_the_forecast` (`slow-only.json`) are not among the three tests
   ruling 2 names. They were not edited, so their existence checks no longer see a published file. The extra file
   tests both properties on the gzipped files.
3. **The `_cli` helper.** Ruling 1 is met with a small helper beside `_cli`, `_bound_dlog`. It caches the bound D log
   by (ledger, core, units, cap), so a rerun on one OUT gets the identical D log, ledger snapshot included. Without
   the cache, a second call on the same OUT would bind a longer ledger and be refused, where stage 2a expects
   "capped" or a resume. It uses a synthetic one-unit allocation and a receipt of the first passing units.
4. **Cell structure on resume and publish.** Every arm of every record must name the same cells, all among the
   descriptor's cells. Exact equality with the cells would refuse the writers test's synthetic output (empty results).
5. **A1's null rule** carries the control's record into the treatment rather than an empty record, so Q1's equality
   holds.
6. **A2's reason string** is "unknown price".
7. **A4 at `round_eval`** accepts ante or ante + 1 after a Boss, from the engine measurement above.
8. **A5's table** holds only what plan 4.3 and `round32_rules.evaluate` state. The K12 kind and first-action
   constraint comes from `evaluate`'s docstring and `_k12`, and every existing K12 case meets it.
9. **Checker before the candidate gap.** When the rule cannot select, the checker runs with candidate None, so a
   normalized refusal wins (call 10).
10. **The "detail" key** in prepared results and UNITS rows holds the map's message, the join's reason, or the
    mismatched exact-field names. It never holds a value and never reaches a worker.
11. **Duplicate targets** (a game listed twice) give a refused row, not a ValueError.
12. **Deny roots.** The dispatcher always adds them; it does not refuse a missing `--deny`. The r1 disk-cap test runs
    `main` with no `--deny`. The roots come from the owning modules, imported lazily, once per dispatcher process
    (about 2.6 s):
    - `round32_dispatch.HOST_LEDGER`'s folder, `~/personal_projects/balatro_rl/runs/round32_phase1` (the Phase 1
      capture store and its fixture folders), and the same name under this checkout's `runs/`;
    - `round32_p2_alloc.SAMPLE`'s folder (`notes/decisions/rust_port/round32/lists/`);
    - `round32_p2_alloc.RESULT`'s folder (`.../round32/results/`, the Phase 1 result files);
    - `round32_check.ARCHIVE`'s parent (`~/personal_projects/balatro_rl/archive/round29`), and the same under this
      checkout;
    - plus OUT and the ledger (`_launch`), and the units file and the D log (`main`).
    The `implementation()` closure now includes those modules too. The replay gate reads fixtures from the capture
    folder it is given (`--capture`, each game's `capture_dir`), not from a constant. That folder is covered only
    while the Phase 1 output lives under `runs/round32_phase1`. If it lives elsewhere, the coordinator passes it with
    `--deny`.
13. **`verify_dlog` extras.** It also requires the D log's `cap_seconds` to equal `--cap-seconds`, and its zero strata
    to match the allocation. It does not require the receipt's units to be among the scoring units (a shrink can drop
    them). `choose_D` does not compare timed and allocated counts (the D4 guard times 20 units against one).
14. **The disk cap** counts every file under OUT. It is not in the binding, so it may change on a resume.
15. **The ledger lock** is on the ledger file itself. A held ledger gives `main` exit code 2 and no exit marker, so it
    cannot overwrite another launch's marker in a shared OUT.
16. **Ruling 6 needed no code change.** `pack_pick` already skips a card whose preferred tuple the engine refuses, and
    stops on an unknown fact ahead of the chosen card. The extra file pins it.
17. **Trade-leg steps.** The sale is at start + n - 1 and the buy at start + n (`Capture.helper_step` records each
    helper at the step before it).
18. **Firing fields are required.** The firing's `evaluations`, `rerolls`, `stop` and `swap_k`, each evaluation's
    `rerolls_before`, `outcome` and R row (with the same outcome), and a trade's chosen pair are required; a missing
    one is a gap. Every frozen fixture has them, so no default was kept.
19. **Stage 2b.** Its tests read {"unit", "token", "pairs"} in memory. The stored records now carry bank and draw,
    drop the per-pair token, and have no traces after draw 3. Stage 2b's reader of the gzipped files is outside this
    fix (ruling 9).

### Output size per unit (gzipped, draws 0-3 traced)

Measured in process on Round 24 development anchors, D = 32, both banks (64 pairs), with the same `_unit_doc` the
dispatcher stores (`round32/facts/p2s2a_r1_fix/size_probe.py`, output `size_probe.json`). One run each.

| Unit | Blinds per arm | Full traces, gzip | Stored (draws 0-3 traced), raw | Stored, gzip |
|---|---:|---:|---:|---:|
| K2 anchor 0 as captured | 6 | 195,452 | 149,085 | 26,810 |
| K2 anchor 0 moved to the Ante 7 Big | 1 | 66,102 | 95,612 | 9,664 |
| K4 anchor 0 as captured | 4 | 174,161 | 144,301 | 24,490 |
| K4 anchor 0 moved to the Ante 7 Big | 1 | 60,875 | 93,386 | 8,938 |

- **Measured.** About 27 KB per 6-blind unit at D = 32, 7.3 times smaller than full traces gzipped.
- **Inferred.** The traced share is fixed (8 draws), and the records grow with D. So D = 256 is at most 8 x 27 KB,
  about 0.21 MB per unit, and at most 0.26 GB at the 1,200-unit bound. That is under the 1 GB cap before other
  outputs. The disk-cap check enforces the real limit either way.

### Still not wired (for the coordinator)

- The writers have no command line and no real loaders. The coordinator supplies the accepted Phase 1 result, the
  sample rows, `docs_of` (accepted capture documents by copy and deal) and `units_of` (`build_units` with those
  loaders) after review.
- Stage 2b's reader of the gzipped unit files (ruling 9).

### Test results

Final runs at `bd6e6f5b1`, Linux, 2 cores each (`taskset`), `--basetemp` and `TMPDIR` under `jobs/`:

| Suite | Result |
|---|---|
| `tests/test_round32_p2_stage2a.py` | 40 passed |
| `tests/test_round32_p2_stage2a_r1.py` | 26 passed (no edit) |
| `tests/test_round32_p2_writers.py` | 9 passed (no edit) |
| `tests/test_round32_p2_stage2a_r1_extra.py` (new) | 9 passed |
| The four files above together | 84 passed, 607.0 s |
| stage 1 (`test_round32_p2_stage1.py`, `_r1`, `_r2`, `_r3`), `test_round32_p2_alloc.py`, `test_round32_p2_map_vectors.py`, `test_ao_rule.py` | 117 passed, 548.8 s |

No final test was rerun after an environment error. While building, five stage 2a Q2/Q8 tests failed on a real bug:
`_unit_doc` required a "units" key that stage 2a's synthetic units lack. After the fix those five passed, and the
final runs above include them. The extra file's own first run had one failure in the test itself (an uncaught
ValueError from its spawn stub); the test was fixed. A first full run at `bb2e04060` also passed (83 and 117); the
advisor's final check then led to `bd6e6f5b1`, and both suites were rerun once at that head. Nothing was skipped or
weakened.

### Firewall

Synthetic inputs, the writer-shaped capture documents of the stage 2a tests and Round 24 development states only.
Nothing under `runs/round32_phase1/` or `runs/round32_phase2/` was opened. No arm, rebuild, writer or dispatcher ran on
a Phase 1 state, and the writers were not run on real Phase 1 data. Linux, at most 4 cores (`taskset`). pytest
`--basetemp` and `TMPDIR` were under `jobs/round32_p2_stage2a_r1_fix/`.
