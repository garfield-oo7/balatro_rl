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
