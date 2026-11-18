VERDICT: DISAGREE

Opus 5.5 (claude-opus-5-5), result council round 2, fresh reviewer. Reviewed results.md at 300956b7d (line numbers below
are from that commit). Read-only; one core; my script reuses `round24_analyze.py`'s `auc`, `entry_ok`, `gain_status` and
`opportunity` on the three raw `analysis_*` and `replay_*` folders (scratchpad, not committed). The section 7 reading
(2, little to act on) stands. One write-up claim is wrong (finding 1). It is a one-line fix.

## Round-1 findings
| Finding | Status | Where in results.md |
|---|---|---|
| Sol 1: ranking denominator | resolved | :55-57 (551 / 2,875, 19%, 4,478 reproduced) |
| Sol 2: selected-move endpoints, not a cap; next pass unranked | resolved | :45-49, :67-68 |
| Sol 3: face-down caveat, retrospective M1, "simpler than LH, no lookahead" | resolved | :37-42, :59-60 |
| Sol 4: conditional interval; join assertions in code | write-up part resolved (:63); code part n/a, carry to a rerun | |
| Sol 5: state the Negative exclusion; $0 floor in code | write-up part resolved (:61-62); code part n/a | |
| Sol 6, 7: fallback gap, provenance hardening | n/a for the write-up; carry to a future rerun | |
| Sol 8: feasible stratum, full denominator kept | resolved | :49-50 |
| Opus 0: why the 25 full-slot Negative exits are excluded | **not resolved** (non-blocking, finding 3) | :61-62 |
| Opus 1: contested-board AUC 0.83 | resolved | :42-44 |
| Opus 2: contested / lost strata | **partly**: added, but the "point counts" caveat was dropped (finding 1) | :50-51 |
| Opus 3: boss scored only from the pre-boss exit | resolved | :63-65 |
| Opus 4: next pass as unranked hypotheses | resolved | :67-68 |
| Opus 5a, 5d | resolved | :51-53 |
| Opus 5b: M2 footnote (unknown pick counts "different"; one-hand ties by list order) | not resolved (non-blocking) | :55-57 |
| Opus 5c: unreported plan section 6 items | partly: strata coverage and the 57 worse-than-observed picks not listed | :65-66 |

## Verified (all match)
Cohort 367 (0 unknown); AUC 0.975, 0.974 on the 346 exits without an R swap (`r_outcome != swap`; 21 swaps); 233 decided
/ 134 contested, contested AUC 0.832; all 66 p=0 lost, all 107 p=1 cleared; feasible stratum 23/286 = 8.0%, bootstrap
upper 0.1649; contested 17 yes / 8 unresolved of 134; lost 13 yes / 8 unresolved of 160; 4,478 exits with 2+ feasible R
moves; 2,875 / 551; Negative adjustment (both 952305 Needle fights in copies 1-2 set to unknown) 0.060 [0.033, 0.135];
copy-1 column (:24-29) against `copy1_summary.txt`; per-copy exits 2,953 / 2,902 / 2,909; F3 78% / 53% against
`facts/facts.md:62`; replay identity and 1.2 h copy-2 replay against campaign log rows 784, 791-792.

## New findings
1. **BLOCKING (claim wrong; does not change the reading): two "upper" figures are not bootstrap endpoints.**
   results.md:49-51 uses "upper" three times in one sentence. "Upper 16.5%" is the bootstrap 97.5% endpoint (I get
   0.1649). "Upper 18.7%" (contested) and "upper 13.1%" (lost) are point counts with unresolved counted as gains:
   (17+8)/134 and (13+8)/160. By the same bootstrap as the 16.5%, the endpoints are **25.9%** (contested) and **19.0%**
   (lost). Read as written, the lost-boss stratum is bounded below 0.15. By the governing procedure it is not, and those
   are the fights a reader looks at for an opportunity. Opus r1 said "point counts, not bootstrap endpoints"; the write-up
   dropped it. Fix: write "12.7% (bootstrap upper 25.9%) of the 134 contested fights and 8.1% (upper 19.0%) of the 160
   lost resource bosses; neither stratum's interval excludes 0.15; descriptive, the full cohort governs".
2. NON-BLOCKING, results.md:15: "Linux cores about 2.6x slower". Per-copy means are 56.4 s (Linux) against 21.9 s and
   19.1 s (Mac), so 2.6-3.0x; the smoke gave 35.1/12.9 = 2.7x (log row 787). The 32.6 s pooled mean mixes the two
   machines. Fix: "about 2.6-3.0x"; give the per-machine means.
3. NON-BLOCKING, results.md:61-62: the Negative note names only the 3 free-slot pairs. Add why the other 25 cohort exits
   that held a sellable Negative are unaffected: they had full slots, the sale frees no slot, and the buy is a legal
   refusal (Opus r1 finding 0, preflight on 4 snapshots).
4. NON-BLOCKING, results.md:32 and :49-50: "no feasible move" means none at the $25 reserve. 28 of the 81 have a move at
   $0 (wide0 empty = 53, `pooled_summary.txt:26`). Fix: "81 with no feasible move at $25 (53 with none at all)".
5. NON-BLOCKING, results.md:33: the reading-1 paraphrase omits AUC >= 0.70 (plan section 7). Add it.
6. NON-BLOCKING, results.md:57: name the set of the 0.5% / 1.3% / 2.8% (wide $25, M3 table, 300 draws).

Pass condition for round 3: finding 1 fixed. Findings 2-6 and the open round-1 rows are wording I would accept either way.
