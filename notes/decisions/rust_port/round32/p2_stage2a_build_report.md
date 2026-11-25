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
