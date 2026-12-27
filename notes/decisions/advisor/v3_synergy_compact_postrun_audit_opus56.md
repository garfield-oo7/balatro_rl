# Post-Run Raw-Artifact Audit: `v3_synergy_compact` (`3 × 200M`) — Claude Opus 5.6

- **Reviewer:** Claude Opus 5.6 (`claudeAgent`, `effort: "high"`), strictly read-only
- **Audited Commit:** `c8f88de953e2a1fb45c39ef33eb3a836d9a33a73` (branch `v3-synergy-compact`)
- **Date:** 27 Dec 2026
- **Reconciliation Status:** All 16 findings below were reconciled in `notes/decisions/v3/synergy_compact/readout.md` (commit after `c8f88de9`); the `.VALID` disposition for `150M` and `200M` was escalated to the owner under `### Decision needed`.

---

# Post-run audit: `v3_synergy_compact` (3 × 200M), HEAD `c8f88de9`

**The headline result is real.** The 44.80% win rate, all five baseline deltas and the full 200-deal probe reproduce from raw files. The readout still needs fixes: two `.VALID` files break the pre-registered rule, and one claim supporting the 300M recommendation is false.

## 1. What reproduces

### Panels, recomputed from `results.json.gz`

| Panel | s1 / s2 / s3 win % | Pooled (Wilson 95%) | Copy SD | `lost_blind_extra` s1 / s2 / s3 | Forced exits |
|---|---|---|---|---|---|
| 100M | 38.6 / 37.6 / 34.0 | 36.73% [35.03, 38.47] | 2.42 | 0.7020 / 0.9615 / **2.0167** | 1 |
| 150M | 44.9 / 38.0 / 37.9 | 40.27% [38.53, 42.03] | 4.01 | 0.3557 / 0.7145 / **3.1916** | 0 |
| 200M | 48.1 / 42.9 / 43.4 | 44.80% [43.03, 46.59] | 2.87 | 0.4027 / 1.1524 / **2.4134** | 0 |

- **200M tables:** every value in §2 and §6 matches, covering blinds, boss survival, moves, Tarot uses, best-order share, rescued losses, shop cash and skips.
- **s3 breakdown:** 566 lost blinds, 330 with zero extra steps, and 223 of the other 236 are multiples of 3 (max 18).
- **100M forced exit:** s2, deal `1100976`. The game was won and shop cash peaked at $191.
- **Other counters:** cap hits, truncations, dead ends, masked actions, AO firings, overflows and self-check mismatches are 0 in all 9,000 games.

### Deltas at 200M

| Baseline | Δ pp | Paired 95% CI | Paired p, t(999) | Readout p | Welch 95% CI | df | Welch p |
|---|---|---|---|---|---|---|---|
| `ent100_200m` | +4.90 | [2.94, 6.86] | 1.03e-6 | same | [-1.33, 11.13] | 3.96 | 0.0941 |
| `arm_t_200m` | +5.03 | [3.05, 7.02] | 7.46e-7 | same | [-1.46, 11.52] | 2.33 | 0.0834 |
| `v3_synergy_prior` | +10.73 | [8.67, 12.80] | **2.47e-23** | 1.86e-24 | [4.18, 17.29] | 4.00 | 0.0105 |
| `v3_synergy_stack` | +12.77 | [10.65, 14.88] | **2.19e-30** | 2.26e-32 | [3.53, 22.01] | 3.38 | 0.0204 |
| `ent100_300m` | +6.70 | [4.67, 8.73] | 1.36e-10 | same | [0.52, 12.88] | 2.60 | 0.0417 |

The baselines ran on other native builds, so I checked that the deals match. I compared the compact panel with `ent100_200m`, `arm_t_200m` and `v3_synergy_stack`. There were 0 mismatches in Ante 1 boss (999 deals) and 0 in Ante 1 skip tags (580–635 deals).

### Probe, telemetry and provenance

| Check | Result |
|---|---|
| 10-deal probe, s1, run twice | Clean, identical output |
| Full 200-deal probe, all 3 copies | Every bin matches the log and readout (2.645 / 2.505 / 2.460) |
| Last-10M telemetry | Matches, except the `p_held_tarot_hand` row (fix 9) |
| Max 5M sub-step share | 10.42 / 11.54 / 15.70%; a true rolling window gives 11.02 / 12.83 / 15.73% |
| Max 5M cap hits per game | 0.00142 / 0.00117 / 0.00063 |
| Overflows, truncations | 0 over the full run |
| Dead ends | 4 / 0 / 3 |
| Forced-exit windows (max rate) | 30 / 33 / 37 (0.005 / 0.005 / 0.010) |
| Manifests | Match prereg §2; copies differ only in seed and name; commit `56ba957d`, `scripts_dirty` false |
| Hashes | `.so`, 3 `final.zip`, and the 100M and 150M checkpoints match disk, ledger and pins |
| `ao_check` | Passes on all three panels |
| `.VALID` files | Present for 150M and 200M, absent for 100M; my gate rerun gives the same text |
| Disk, `runs/` | 628 MiB, under the 1.5 GB budget |
| Power | AC throughout training |

**Confirmation sets:** there are no `V3_CONF` panels or references in this job's `eval/`, `logs/` or `screen/`. While checking the "record" claim, my search opened committed `V3_CONF_1` summary files from older recipes in `data/`. I played no confirmation deals, opened no raw confirmation panels and used none of those numbers.

**Not verifiable from the artifacts:** the 192 GiB free at finish, and exact FP32 during the panels (`v3_eval.json` does not record it).

## 2. Hypothesis verdicts

| Hypothesis | Readout | Audit |
|---|---|---|
| H1a, H1b, H1c | PASS | Agree |
| H2a | PASS | Agree; the p-values need fixing |
| H2b | PASS | Agree on the paired test; both Welch intervals include 0 |
| H3-Eval, integrity counters | PASS at 150M/200M, FAIL at 100M | Agree on the counts |
| H3-Eval, `lost_blind_extra` | FAIL (2/3) | Agree; it fails at **all three** milestones |
| H3-Train | PASS | Agree |

## 3. Main problems

1. **The 150M and 200M `.VALID` files break the frozen rule.**
   - Prereg §1 makes `lost_blind_extra < 2.0` on 3/3 copies part of H3. §3 lists it in the gate and says `.VALID` is never written if any gate fails.
   - `check_panel_and_probe.py` prints the value but never fails on it, nor on cap hits. Both files say `GATE_RESULT=PASS` beside s3 at 3.1916 and 2.4134.
   - The pre-launch version had the same gap, so the threshold was not loosened after the results.
2. **"`ent100_300m` regressed from 39.90% to 38.10%" is false.**
   - Those are two separate training runs. The 300M run's own panels rise: 32.70% at 200M, 37.07% at 250M, 38.10% at 300M.
   - It ended 1.80 pp below the separate 200M run (paired p = 0.058, Welch p = 0.36).
   - §9.1 uses this claim to support the 300M recommendation.
3. **The gate script changed after the freeze, and the readout does not say so.** The frozen version could not parse `results.json`. The change touches parsing only.

**Verdict: `RECONCILE NEEDED`**

## 4. Fixes required in `readout.md`

1. **`.VALID` status:** stop calling 150M and 200M simply "VALID". The owner should choose between withdrawing the two files and recording a dated amendment that they cover integrity counters only. State that H3 fails at all three milestones.
2. **`ent100_300m`:** remove "regressed" from the Takeaway and §9.1, give that run's own trajectory, and re-argue the 300M recommendation.
3. **Gate script:** disclose the post-freeze parser fix.
4. **p-values:** use 2.47e-23 (prior) and 2.19e-30 (stack) in the Takeaway, §1 and §3. The current values use a normal approximation; the other rows use t.
5. **"Already beat the old record at 150M":** the gap is +0.37 pp (paired p = 0.71), so say "matched".
6. **"Climbing steeply, zero sign of plateau":** add that +4.53 pp is smaller than `ent100_200m` (+6.03) and `arm_t` (+6.83) over the same interval, with Welch p = 0.19.
7. **"254×":**
   - The 0.01 baseline came from different deals. On the same 200 deals the prior scores 0.0117/g (7 events in 600 games), about 217×. Write "from about 0.01 to 2.54".
   - Remove "switching only the upper half of the prior". Compact actor, sub-step gamma and fast-tanh also changed.
8. **s3 stalling comparison:** 4.7231 is the worst baseline copy. The other 11 copies of the four 200M baselines are all at or below 0.92, so s3 is high. "Not stalling" is an interpretation, not a proven result.
9. **`p_held_tarot_hand` row:**
   - On the window used for the other rows, mean / median are 0.0915 / 6.3e-19, 0.0375 / 3.3e-16 and 0.0478 / 6.9e-11.
   - I could not reproduce s3's 8.7e-11.
   - §9.3's "median ~1e-18" does not hold for s3.
10. **H2b wording:** say plainly that the gain over the two records is not established across training seeds.
11. **"11,520 parameters":** these are input features. Total parameters fall from 2,204,206 to 727,006.
12. **§3 note:** t₀.₉₇₅ at df 2.33 is 3.76, not 3.74.
13. **§4 table:**
    - Gains should read +6.83 (`arm_t`), +3.23 (prior) and +5.37 (stack).
    - Flag that the prior and stack 100M panels also had one forced exit each (deals `1100887` and `1100583`).
14. **§8 disk:** `runs/` is 628 MiB, not 670 MB. The panels are about 76 MiB (26 / 25 / 25), not 85 MB.
15. **§8 power:** the battery fell from 90% to 82% on AC, and the launch log says "not charging". Mark the 192 GiB figure as unlogged.
16. **Minor:**
    - Best-order share is not the highest (`arm_t` has 76.6%), and neither is mean blinds (`arm_t` 14.644, stack 14.678).
    - Dead-end steps are TensorBoard log steps, about 0.03–0.06M after the events.
    - "Training games" counts deals started.
    - The recipe was also chosen using `V3_DEV` screens, so the 44.80% may be slightly optimistic until it is confirmed on fresh deals.
