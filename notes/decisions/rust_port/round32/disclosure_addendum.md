# Round 32 disclosure addendum (after amendment A2 v4 froze)

A2's disclosure asks for later Phase 1 reads to be added "here", but A2 is frozen by its hash, so they are listed in
this file. Each entry gives the copy-deals and what was read.

1. **Fix C smoke** (24 Nov 2026, 16:57-17:05 SGT, run ID `20261124T085732-74c9ed9b`).
   - Played copy 1 of deal 980607, capture off and capture on, a deal already listed in A2.
   - Read: archive replay, on/off identity and the 11 coverage fields (all pass), timing and size. No rule count was
     reported.
2. **Fix D** (24 Nov 2026).
   - Read the saved captures of copy 1 of 980607, 980052 and 980254, all already listed, and played no game.
   - Reported only match counts: 30 of 30 exits reconcile, 0 of 224 rows unchecked, and 156 of 156 estimate cells
     equal their table cells. No rule count, exposure value or gate outcome was reported.
3. **Sol code review r3** (24 Nov 2026).
   - Reopened fix C's saved pair (copy 1 of 980607) and a copy of fix A's pair, and played no game.
   - Ran archive, on/off, coverage, snapshot, adapter and readout reconciliation checks, and mutation probes.
   - Printed no rule count, exposure value or gate outcome.
4. **Phase 2 stage 1 tests child and coordinator** (25 Nov 2026, after A3 v3 and A4 v3 froze).
   - The tests-only child read the saved fix C smoke of copy 1 of 980607 (already disclosed) to build P7's fixture
     tests and reported that firing `1:980607:16:111` (a `rr78_replay20.tsv` anchor) has Fortune Teller on the shelf
     with a full board, so R's k = 0 evaluation trial-scores pairs that buy it. Under A3 item 2 such an evaluation is
     unscorable, which makes Check 2 incomplete.
   - The coordinator confirmed it on the same smoke record: that firing's evaluations (k = 0, 1, 2; outcomes, next
     steps, pair counts) and the five k = 0 `r_pairs` that buy Fortune Teller, with their statistics (status, means,
     r, lb). No production capture, fixture or other Check 2 evaluation was opened. No rebuild or checker was run on
     any Phase 1 state.
