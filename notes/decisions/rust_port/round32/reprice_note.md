# Round 32 Phase 1 reprice note (plan section 9; bound by sha256 in the production receipt)

**Head:** `cb467126a80e8b218f2ce74a86009c667aa24d3e`. Both hosts passed the identity certification at this head:
30 of 30 pairs, identical on and off, and 11 of 11 coverage fields on all 30.

**Method.** `facts/reprice_identity.py` reads two timings for the 30 identity games:
- each game's worker seconds with the capture on, from the identity manifest;
- the same game's Round 29 archive seconds (3,125 worker-s in all), sha256-checked against `lists/identity30.tsv`.

**Formula.** The ratio is the summed seconds with the capture on, divided by the summed archive seconds. The elapsed
factor is the host's active wall time (stop and settle rows) times W, divided by the summed game seconds. The forecast
is

> 172,118 archive worker-s (`phase0_joins.out` D7) x ratio x factor / W / 3600.

| Host | Run | W | Ratio (on / archive) | On/off | Elapsed factor | Forecast, 1,655 games | Of which, 341 arrivals | Cap |
|---|---|---|---|---|---|---|---|---|
| Mac | `20261124T133054-802efed1` | 10 | 0.966 | 1.087 | 1.265 | **5.85 h** | 1.41 h | 6 h |
| Linux | `20261124T133057-3d66ebd3` | 8 | 5.047 | 0.959 | 1.208 | 36.43 h | 8.79 h | 22 h |

The outputs are `facts/reprice_identity_mac.out` and `facts/reprice_identity_linux2.out`. The earlier Linux run at
`dc1805e2a` gave 37.06 h (`facts/reprice_identity_linux.out`).

**Decision.** The Linux forecast is past the 22 h cap, so Phase 1 runs on the Mac (plan section 9). Linux is loaded
by other projects; it ran at a ratio of 5.0, against the 2.7 x 1.09 the plan inherited.

**The frozen Mac forecast is 5.85 h.** It is at most the 6 h cap.
- **Elapsed factor.** The factor (1.265) comes from a 60-game batch, where 10 workers wait on a long tail, so it
  probably overstates a 1,655-game run. The Round 31 pilot's 1.08 would give about 5.0 h.
- **Deadline.** The measured number is frozen, and it does not move the deadline: 1.5 x 5.85 h is above the cap. The
  deadline is therefore the cap less the Mac's charged time, about 5.75 h of active time.
- **If the cap is reached,** the 341-game census is kept, and so is the longest complete-deal prefix after it (plan
  3.1, A2 items 1 and 3).

**Disk.**
- Identity output: about 12 MB per host for 60 games, of which 30 are captured.
- Phase 1, by the Mac identity manifest's byte counts: 216 KB per captured game (line, public, hidden, records and
  fixtures) gives about 0.37 GB for 1,655 games. That is under the dispatch cut-off (about 0.6 GB at 8-10 workers),
  with the 1 GB cap above it. The cut-off check stops dispatch before the cap.
