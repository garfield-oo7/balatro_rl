# Parallel Independent Read-Only Pre-Launch Blocker Reviews: `v3_synergy_compact_300m` (`3 × 300M`) — Claude Opus 5.6 (A & B)

- **Reviewers:** Two separate fresh Claude Opus 5.6 (`claudeAgent`, `effort: "high"`) read-only reviewers running in parallel
- **Audited Commit:** `8d27a63c63893f221f70ce606662d1545551de0f` (branch `v3-synergy-compact-300m`, branched cleanly from `origin/main` `4379011b`)
- **Date:** 28 Dec 2026
- **Reconciliation Status:**
  - **Reviewer A:** `BLOCK` on 1 text-only item (H2 verdict / across-seed claim wording in `prereg.md`), plus 7 non-blocking fixes; zero code/recipe blockers.
  - **Reviewer B:** `APPROVE` (zero blockers), plus the same 7 non-blocking fixes.
  - **All findings from both reviews** (H2 two-tier deal-level vs across-seed Welch verdict rule, low-power disclosure, renamed H2b, softened `design.md` confound wording, `INVALID` / aborted-copy rules, complete H3 calibration note & pooled mean definition, heartbeat stop-rule monitor & `SIGSTOP`/`SIGCONT` pause definition, post-launch manifest diff check, and all 4 `check_panel_and_probe.py` fixes: `run/won`, auto-detect `final.zip` + consistent milestone check, duplicate result rejection, and `training_module_sha256s` + `fast_amx` verification) were reconciled before freezing `prereg.md` and staging the job copy.

---

## Independent Pre-Launch Review A (Claude Opus 5.6)

# Reviewer A: `v3_synergy_compact_300m` pre-launch review (HEAD `8d27a63c`)

**One blocker, and it only needs a change to the prereg text.** The training recipe is ready: I found nothing that would waste the ~3.5 h of compute. As written, though, H2 can announce a "duration scaling gain" that this design can't show.

I edited no files. I read `V3_DEV` raw panels only, played `V3_DEV` probe deals only, and opened no `V3_CONF_1` or `V3_CONF_2` panels.

## Blocker

**1. H2's PASS rule doesn't support the claim attached to it** (`prereg.md`, §1 H2a and H2b)

- **The test ignores seed luck.** The paired `t(999)` test treats the three trained copies as fixed. `design.md` §1 gives inconclusive across-seed evidence as a reason for running fresh seeds, yet H2 can pass without any.
- **H2b mixes two changes.** It compares 300M on seeds 4–6 with 200M on seeds 1–3, so duration and seed set change together.
- **False passes are likely.** I simulated two identical recipes with three copies each, using the real 200M panel's deal difficulties:

| Assumed seed-to-seed SD | False "PASS, Δ > 0" rate |
|---|---|
| 0 pp | 2.5% (nominal) |
| 1.0 pp | 6.0% |
| 1.5 pp | 10.4% |
| 2.4 pp (200M estimate, only 3 copies) | 16.3% |

- **No gain is a realistic outcome.** `ent100_300m` finished at 38.10%, below `ent100_200m` at 39.90%.

**Fix (no code or recipe change):**
- Define two verdicts in advance: "PASS (deal-level)" and "PASS (across-seed, Welch)".
- Let only the across-seed verdict support a recipe or duration claim.
- Rename H2b to "300M recipe on seeds 4–6 vs 200M recipe on seeds 1–3".
- State the low power: at the 200M SD of 2.87 pp in both arms, Welch needs a gain of about 6.5 pp.

## 1. Recipe integrity: pass

| Check | Result |
|---|---|
| Diff `4379011b..8d27a63c` | 3 files, all in `synergy_compact_300m/`; none in `scripts/` or `native/` |
| Prereg CLI through the real parser and `check_args` / `check_v3_args` | Accepted for seeds 4, 5 and 6 |
| Differences from the 200M manifest | Only run name, seed, `timesteps`, `schedule_steps` and `keep_ckpt_at` |
| Schedules | LR 3e-4 to 3e-5 at 300M; entropy 0.03 to 0.005 at 100M, then flat; same as `ent100_300m` |
| Deal prefixes | `TRAIN4x`, `TRAIN5x`, `TRAIN6x`; separate from seeds 1–3 and from the numeric panel seeds |
| Checkpoints kept (simulated with the trainer's own code) | 50, 100, 150, 200, 250 and 300M, plus `final.zip` |
| `runs/` disk use, scaled from the 200M run | About 0.9 GB, under the 1.5 GB limit |
| Pinned module `e1001479…` | Present at the cited path, hash matches |
| Baseline panels | 39.90%, 39.77%, 38.10% and 44.80% all reproduce from raw results |

## 2. Prereg governance: sound apart from the blocker

- **`.VALID` scope:** there is no repeat of the earlier contradiction. Behavioural metrics are printed but do not block the certificate.
- **Training truncations at strictly 0:** this is consistent with disclosing dead ends, because the trainer counts them separately. The 200M run had 0 truncations and 7 dead ends.
- **Confirmation panels:** isolation is stated clearly.

## 3. `check_panel_and_probe.py`: gate works, one probe bug

| Test | Result |
|---|---|
| Gate on the old 200M and 150M panels (`.json.gz`) | PASS, correct |
| Gate on the old 100M panel | FAIL, correctly naming deal `1100976` |
| Gate with the wrong seeds | Rejected |
| 200-deal probe on the 200M `s1` copy | Matches the logged 2.645 and 3.115 exactly |
| Same probe with the fast SiLU/Tanh flags on | Identical, so it doesn't depend on them |
| Scripted play | None found; `ao_check` shows 0 firings and 0 scripted games |

## Non-blocking fixes, best made in the same pass

1. **The probe always reports `wins: 0`** (line 283). It reads `info["won"]`, but the key is `run/won`. With that corrected in memory, it gives 95 wins, matching the panel. H1a is unaffected.
2. **Forgetting `--final` still certifies a final panel.** `panel_valid` is skipped and the gate passes. Infer "final" from the model filenames, and check that all three copies are at the intended milestone.
3. **No rule for an INVALID 300M panel or an aborted copy.** Say what happens to H2 and H2c. The 100M panels of the last three 3-way campaigns each had a forced exit.
4. **H3 behavioural bar:**
   - State that the verdict is taken at 300M only.
   - Disclose that the old `s3` copy scored 3.19 at 150M, which would fail the new 3.0 limit.
   - Define "pooled" as the mean of the copy means, which is what the script computes.
   - The "3.47–9.34" stalling range leaves out `ent100_200m` `s1` at 4.72, a standing baseline.
5. **"Zero recipe confounds" is too strong.** The LR schedule is stretched, so LR at 200M is 1.2e-4 instead of 3e-5. Intermediate panels may read low: `ent100_300m` showed 32.70% at its own 200M.
6. **Name who watches the stop rules.** I found an automatic abort only for non-finite values. Overflow, stalling and starvation need a monitor. Recovery checkpoints are 50M steps apart, so a pause can lose up to that much.
7. **The gate doesn't check `fast_amx` or the training flags.** Compare each `manifest.json` with the prereg right after launch.

## Before staging

- **Push the branch.** No remote branch contains `8d27a63c`, and job copies must come from a pushed head.
- **Copy the module from the 200M job folder before that folder is cleaned up.** The main home folder holds a different build (`f54126f2…`).

## Verdict: `BLOCK`

1. Fix the H2 verdict and claim wording in `prereg.md`. Once that text is in, I have no remaining blocker, and the training code and recipe need no further review from me.

---

## Independent Pre-Launch Review B (Claude Opus 5.6)

# Reviewer B: pre-launch review of `v3_synergy_compact_300m` at `8d27a63c`

**Verdict: APPROVE. No blockers.** The recipe, schedules, checkpoints, engine pin and gate all hold up when run. Before you freeze, please fix the wording in item 1 and the script defects in items 2–4. None of these needs another review round.

I edited no files, used at most 2 cores, and did not open any `V3_CONF_1` or `V3_CONF_2` panel.

## 1. Recipe integrity: pass

| Check | Result |
|---|---|
| Code diff `4379011b..8d27a63c` | Only the 3 note files changed. The `scripts` and `native` trees are identical to `4379011b`, and to the commit the 200M run trained on. |
| CLI flags | The exact prereg block parses and passes `check_args` and `check_v3_args`. |
| Diff against the `v3_synergy_compact_s1` manifest | Only `seed`, `run_name`, `timesteps`, `schedule_steps` and `keep_ckpt_at` differ. |
| Schedules | LR runs 3e-4 → 1.2e-4 at 200M → 3e-5 at 300M. Entropy runs 0.03 → 0.005 at 100M, then stays flat. Both horizons match `ent100_300m`. |
| Deal prefixes | `TRAIN4x`, `TRAIN5x`, `TRAIN6x`, disjoint from seeds 1–3. |
| Retention | A simulation using the real save and prune functions keeps 50M, 100M, 150M, 200M, 250M and 300M. |
| Disk | About 1.0 GB is realistic (the 200M run used 627 MB); 189 GiB is free. |
| Pinned `_native.abi3.so` | Present at the cited path; the SHA-256 matches `e1001479…`. |
| Time | About 3.6 h at last run's roughly 23k steps/s per copy. |

## 2. Statistics and governance: sound, with one wording fix

- **`.VALID` and H3 no longer contradict each other.** On the old 150M panel the gate passes integrity while reporting `h3_lbe_pass=False`, as the prereg intends.
- **Confirmation isolation is clear.** No planned step touches `V3_CONF_1` or `V3_CONF_2`.
- **The headline is fixed at 300M,** so there is no picking the best milestone.

## 3. Gate and probe: work, with small defects

- **Old panels:** the new gate reproduces the old 200M results, and rejects the 100M panel by naming deal `1100976`.
- **Tampered data, in memory:** it rejected forced exits, truncations, dead ends, masked actions, AO firings and both move-overflow counters. Missing games, a missing joker-order stream or `forced_exits=None` crash it, so no `.VALID` is written.
- **Probe:** it reproduces the archived s1 values exactly over the same 200 deals (2.645 confident moves and 3.115 greedy entries per game).
- **Scripted play:** none found. The probe plays the network's own top choice.

## Fix before freeze (non-blocking)

1. **H2b can pass on seed luck.**
   - With last run's copy SD of 2.87 pp, the across-copy standard error is about 2.34 pp, while the paired test passes at about +2.0 pp. A recipe with no real gain would pass roughly 1 time in 5.
   - Seeds and duration also change together, so "zero recipe confounds" in `design.md` overclaims. The within-run 200M checkpoint does not fix this, because its LR is still 1.2e-4.
   - Add: *"A paired-only pass is reported as 'not established across training seeds'. A claim that 300M beats 200M needs the Welch CI to exclude zero (about +6.5 pp at this SD)."*
   - I did not block on this because the prereg already requires Welch to be reported alongside.
2. **The probe always reports `wins: 0`** (`check_panel_and_probe.py:283`). It reads `info["won"]`, but the key is `run/won`. The true count for s1 is 95 of 200.
3. **Forgetting `--final` still passes.** On the 200M final panel, the gate skipped `panel_valid` and returned PASS. Detect `final.zip` from the pinned model names instead.
4. **Two integrity gaps:**
   - A duplicate copy in the results passes when `panel_valid` is skipped, as on intermediate panels.
   - The gate never compares `training_module_sha256s` with the pinned SHA, or checks `fast_amx`.
5. **Undefined outcomes.** Say what happens to H2 if the 300M panel is INVALID, and to H2 and the 3/3 gates if a copy is aborted. One forced exit in 3,000 games is enough to invalidate a panel, and it happened at 100M last time.
6. **Stop rules need a named monitor.**
   - `ref_overflow` is only logged to TensorBoard; it does not stop training. The share, cap-hit and starvation rules also need someone or something watching.
   - Define "pause" as SIGSTOP/SIGCONT. Checkpoints are 50M apart, so a killed copy loses up to about 36 minutes.
7. **Calibration note is incomplete.** Add that `s3` measured 3.19 at 150M, which would fail the new `< 3.0` per-copy bar, and 2.65 on `V3_CONF_1`. Also state that "pooled" `lost_blind_extra` is the mean of the three copy means.

## At launch

- Run the probe from the job copy. It fails in this worktree, which has no built `_native.abi3.so`.
- Right after launch, compare each new manifest with `v3_synergy_compact_s1`. Only the five fields in section 1 should differ under `args`, and `metal_na`, `metal_fast_*` and `amx_fast_*` should match. This catches a missing environment variable before it costs 3.6 hours.

**Final verdict: APPROVE**
