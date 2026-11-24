# Round 32 Phase 2 roster (FROZEN 25 Nov 2026; plan section 6.5)

**Frozen against** the Phase 1 v2 result:
- result digest `6420081d775c2f56f7c48e5c6e9b20594e3a63b29984d75501527aedc974cef2`;
- file `round32/results/phase1_result_v2.json.gz`, uncompressed sha256 `464bc4fb...`;
- table `round32/results/phase1_table_v2.tsv`;
- the accepted snapshot `8aeb9e31ad147a2922b743cdec300e9070ad41a711f08040049b9419160243be`;
- capture head `cb467126a`, analysis head `5f4c3b9e3`.

**Reviews.** The fresh Sol result review r1 was NOT SOUND: the blank card set broke K13 and the readouts by set.
Fix F corrected it. Sol r2 found the result SOUND and recomputed this roster and the allocation:
`advisor/round32_phase1_sol.md`, `advisor/round32_phase1_sol_r2.md`.

**Roster: the late window only (Antes 7-8): K1, K2, K4, K5, K7, K9, K11, K12.**
- All eight pass the Phase 1 exposure gate. Their late horizons reach the Ante 8 Boss, so W_1 = 0 and the roster
  test passes.
- The same eight rules in the mid window pass exposure but are excluded by winner risk outside the horizon. They stay
  unresolved and get no Phase 2 slots.
- Early rows are exposure-only and stay unresolved.
- Failed in every window: K3, K6, K8 and K10.
- K13: unresolved in mid and early (unvalidated horizon), failed in late. No slots.

**Allocation at the full caps** (Sol r2's recomputation, before the section 6.6 timing; the Phase 2 code must
reproduce it and report any difference):

| Late rule | Loss frame | Clear frame | Loss slots | Clear slots | Winner reserve selected / frame | Ordinary clear slots |
|---|---:|---:|---:|---:|---:|---:|
| K1 | 112 | 308 | 82 | 79 | 23 / 23 | 56 |
| K2 | 493 | 1,774 | 82 | 79 | 79 / 102 | 0 |
| K4 | 435 | 1,482 | 82 | 78 | 78 / 91 | 0 |
| K5 | 479 | 1,831 | 82 | 78 | 78 / 101 | 0 |
| K7 | 496 | 1,792 | 82 | 78 | 78 / 104 | 0 |
| K9 | 136 | 400 | 82 | 78 | 41 / 41 | 37 |
| K11 | 468 | 1,948 | 82 | 78 | 78 / 104 | 0 |
| K12 | 26 | 52 | 26 | 52 | 3 / 3 | 49 |
| **Total** | | | **600** | **600** | **458** | **142** |

**What the allocation implies, per Sol r2.**
- **The five saturated winner reserves** (K2, K4, K5, K7, K11) supply clear observations only at the Ante 8 Boss.
  Their other target cells cannot validate at this allocation.
- **Unsampled winners** still count at full census weight in the winner-risk bound.
- **K12** sits near the floor, so the extension to the other 500 deals under lever item 10 is eligible for
  consideration. It would need its own written amendment and time cap.

These are consequences of the frozen allocation, not defects.
